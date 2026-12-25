"""Load and validate task, setup and reply files. EXPERIMENTAL: the formats may change.

Reading a file never makes a network call. Every problem is reported with its line.
"""
import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from json.decoder import scanstring
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = 1
MAX_STEPS = 4
LOOPBACK = ("127.0.0.1", "localhost", "::1")

# type: (required fields, optional fields). A grade knows the right answer.
GRADES = {"exact": (("expected",), ()), "text": (("expected",), ()),
          "label": (("expected",), ()), "number": (("expected",), ("tolerance",)),
          "regex": (("pattern",), ()), "json_fields": (("expected",), ())}
# A check sees only what production would see, so it has no "expected" field.
CHECKS = {"label_set": (("values",), ()), "number": ((), ("min", "max")),
          "regex": (("pattern",), ()), "json_fields": (("required",), ())}

# Common key shapes only. This is a safety net, not proof that a file is clean.
SECRET = re.compile(
    r"\bsk-(?=[\w-]*\d)[\w-]{20,}|\bgsk_\w{20,}|\bAIza[\w-]{30,}|\bgh[pousr]_\w{20,}"
    r"|\bgithub_pat_\w{20,}|\bxox[abeprs]-[\w-]{10,}|\bAKIA[0-9A-Z]{16}\b"
    r"|\b[Bb]earer\s+[\w.~+/-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY")
SECRET_FIELD = re.compile(r"key|secret|token(?!s)|password|authorization", re.I)


class FormatError(ValueError):
    """Every problem found in one file, as (line, message) pairs."""

    def __init__(self, path, problems):
        self.path, self.problems = str(path), sorted(problems)
        lines = [f"{path}:{line}: {message}" for line, message in self.problems[:20]]
        if len(self.problems) > 20:
            lines.append(f"... and {len(self.problems) - 20} more problems")
        super().__init__("\n".join(lines))


@dataclass(frozen=True)
class Task:
    id: str
    input: str
    grade: dict
    group: str | None
    line: int


@dataclass(frozen=True)
class ModelConfig:
    base_url: str
    model: str
    api_key_env: str | None
    input_price: Decimal | None  # USD per million tokens. None means unknown, not free.
    output_price: Decimal | None
    max_output_tokens: int


@dataclass(frozen=True)
class Step:
    model: str
    check: dict | None  # None accepts any reply that is not empty.
    on_reject: str
    on_error: str


@dataclass(frozen=True)
class Setup:
    steps: tuple[Step, ...]
    on_exhausted: str


@dataclass(frozen=True)
class SetupFile:
    bar: float
    margin: float
    looks: int
    monthly_tasks: int | None
    current: str
    candidate: str
    models: dict[str, ModelConfig]
    setups: dict[str, Setup]


def _positions(text):
    """Map each path in valid JSON to its line, and list repeated fields."""
    lines, repeated = {}, []
    decoder, space = json.JSONDecoder(), re.compile(r"\s*")

    def skip(i):
        return space.match(text, i).end()

    def value(i, path):
        i = skip(i)
        lines.setdefault(path, text.count("\n", 0, i) + 1)
        if text[i] not in "{[":
            return decoder.raw_decode(text, i)[1]
        closing, index, seen = "}]"[text[i] == "["], 0, set()
        i = skip(i + 1)
        while text[i] != closing:
            name = index
            if closing == "}":
                line = text.count("\n", 0, i) + 1
                name, i = scanstring(text, i + 1)
                if name in seen:
                    repeated.append((line, path + (name,)))
                seen.add(name)
                lines[path + (name,)] = line
                i = skip(i) + 1
            i = skip(value(i, path + (name,)))
            index += 1
            if text[i] == ",":
                i = skip(i + 1)
        return i + 1

    value(0, ())
    return lines, repeated


def _show(value):
    text = json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= 40 else text[:37] + "..."


class _Checker:
    """Collects problems so that a user can fix a file in one pass."""

    def __init__(self, first_line=1):
        self.problems, self.lines, self.offset = [], {}, first_line - 1

    def parse(self, text):
        def constant(name):
            raise ValueError(f"{name} is not valid JSON")
        try:
            data = json.loads(text, parse_constant=constant)
            self.lines, repeated = _positions(text)
        except json.JSONDecodeError as exc:
            self.problems.append((exc.lineno + self.offset,
                                  f"Invalid JSON at column {exc.colno}: {exc.msg}"))
        except RecursionError:
            self.problems.append((1 + self.offset, "JSON is nested too deeply"))
        except ValueError as exc:
            self.problems.append((1 + self.offset, f"Invalid JSON: {str(exc)[:80]}"))
        else:
            for line, path in repeated:
                self.problems.append((line + self.offset, f"{self.name(path)} appears twice"))
            return data
        return None

    @staticmethod
    def name(path):
        text = ""
        for part in path:
            text += f"[{part + 1}]" if isinstance(part, int) else ("." if text else "") + part
        return text or "The file"

    def fail(self, path, message):
        known = path
        while known not in self.lines and known:
            known = known[:-1]
        self.problems.append((self.lines.get(known, 1) + self.offset,
                              f"{self.name(path)} {message}"))

    def fields(self, data, path, required, optional=()):
        if not isinstance(data, dict):
            self.fail(path, "must be a JSON object")
            return False
        for name in required:
            if name not in data:
                self.fail(path, f'is missing "{name}"')
        for name in data:
            if name in required or name in optional:
                continue
            if SECRET_FIELD.search(name):
                self.fail(path + (name,), "is not allowed. Never put a key in this file. Use "
                          '"api_key_env" with the name of an environment variable')
            else:
                self.fail(path + (name,), "is not a known field. Allowed: "
                          + ", ".join((*required, *optional)))
        return all(name in data for name in required)

    def text(self, value, path):
        if isinstance(value, str) and value.strip():
            return True
        self.fail(path, "must be text and not empty")
        return False

    def choice(self, value, path, allowed):
        if isinstance(value, str) and value in allowed:
            return True
        self.fail(path, f"must be one of {', '.join(allowed)}, not {_show(value)}")
        return False

    def whole(self, value, path, low, high=None):
        if type(value) is int and value >= low and (high is None or value <= high):
            return
        self.fail(path, f"must be a whole number from {low} to {high}" if high
                  else f"must be a whole number of at least {low}")

    def share(self, value, path):
        if type(value) in (int, float) and 0 < value < 1:
            return
        hint = f". For {value}%, write {value / 100:g}" if (
            type(value) in (int, float) and 1 < value < 100) else ""
        self.fail(path, "must be between 0 and 1" + hint)

    def decimal(self, value, path, low=None):
        """Numbers in a grade or check. Text is accepted to avoid rounding."""
        try:
            number = Decimal(str(value)) if type(value) in (int, float, str) else None
        except InvalidOperation:
            number = None
        if number is None or not number.is_finite():
            self.fail(path, "must be a number")
        elif low is not None and number < low:
            self.fail(path, f"must be at least {low}")
        else:
            return number
        return None

    def price(self, value, path):
        if not isinstance(value, str):
            self.fail(path, 'must be text in quotes, such as "0.10", to avoid rounding')
            return None
        return self.decimal(value, path, 0)

    def rule(self, data, path, kinds):
        """Validate a grade or a check against its table."""
        if not isinstance(data, dict) or "type" not in data:
            self.fail(path, 'must be an object with a "type"')
            return
        kind = data["type"]
        if not self.choice(kind, path + ("type",), kinds):
            return
        required, optional = kinds[kind]
        if kinds is CHECKS and "expected" in data:
            self.fail(path + ("expected",), "is not allowed. A routing check cannot see the "
                      "right answer. Put it in the task's grade")
            return
        if not self.fields(data, path, ("type", *required), optional):
            return
        if kind in ("exact", "text", "label"):
            self.text(data["expected"], path + ("expected",))
        elif kind == "regex":
            if self.text(data["pattern"], path + ("pattern",)):
                try:
                    re.compile(data["pattern"])
                except (re.error, RecursionError, OverflowError) as exc:
                    self.fail(path + ("pattern",), f"is not a valid pattern: {exc}")
        elif kind == "number":
            found = {n: self.decimal(data[n], path + (n,), 0 if n == "tolerance" else None)
                     for n in (*required, *optional) if n in data}
            if kinds is CHECKS and not found:
                self.fail(path, 'needs "min", "max" or both')
            low, high = found.get("min"), found.get("max")
            if low is not None and high is not None and low > high:
                self.fail(path, 'has "min" above "max"')
        elif kinds is GRADES:  # json_fields
            if not isinstance(data["expected"], dict) or not data["expected"]:
                self.fail(path + ("expected",), "must be an object with at least one field")
        else:  # label_set or json_fields
            name = required[0]
            items = data[name]
            if not isinstance(items, list) or not items or not all(
                    isinstance(v, str) and v.strip() for v in items):
                self.fail(path + (name,), "must be a list of text with at least one item")
            elif len(set(items)) != len(items):
                self.fail(path + (name,), "contains a repeated item")

    def schema(self, value, path=("schema",)):
        if type(value) is not int:
            self.fail(path, f"must be the whole number {SCHEMA}")
        elif value != SCHEMA:
            self.fail(path, f"is {_show(value)}, but this version reads schema {SCHEMA} only")


def _read(path):
    try:
        text = Path(path).read_bytes().decode("utf-8-sig")
    except OSError as exc:
        raise FormatError(path, [(1, f"Cannot read the file: {exc.strerror}")]) from exc
    except UnicodeDecodeError as exc:
        raise FormatError(path, [(exc.object.count(b"\n", 0, exc.start) + 1,
                                  "The file is not UTF-8 text")]) from exc
    # Stop here if a key is found, so that no later message can repeat it.
    leaks = [(n, "This looks like an API key. Remove it, and replace the key if the file "
                 "was ever shared") for n, line in enumerate(text.split("\n"), 1)
             if SECRET.search(line)]
    if leaks:
        raise FormatError(path, leaks)
    if not text.strip():
        raise FormatError(path, [(1, "The file is empty")])
    return text


def load_tasks(path):
    """Read a .jsonl or .csv task file. Raises FormatError listing every problem."""
    kind = Path(path).suffix.lower()
    if kind not in (".jsonl", ".csv"):
        raise FormatError(path, [(1, "Use a .jsonl or .csv file")])
    text = _read(path)
    tasks, problems = _json_rows(text, _task) if kind == ".jsonl" else _csv_rows(
        text, ("id", "input", "expected"), ("group",), _csv_task)
    first = {}
    for task in tasks:
        if first.setdefault(task.id, task.line) != task.line:
            problems.append((task.line, f"id {_show(task.id)} is already used on line "
                                        f"{first[task.id]}"))
    if not tasks and not problems:
        problems.append((1, "The file has no tasks"))
    if problems:
        raise FormatError(path, problems)
    return tasks


def _task(check, data, line):
    if not check.fields(data, (), ("id", "input", "grade"), ("group",)):
        return None
    check.text(data["id"], ("id",))
    check.text(data["input"], ("input",))
    check.rule(data["grade"], ("grade",), GRADES)
    if data.get("group") is not None:
        check.text(data["group"], ("group",))
    if check.problems:
        return None
    return Task(data["id"].strip(), data["input"], data["grade"], data.get("group"), line)


def _json_rows(text, build):
    """Read JSON Lines. `build` turns one checked line into an item or None."""
    items, problems, header = [], [], False
    # Split on \n only: other Unicode line breaks are allowed inside JSON text.
    for line, raw in enumerate(text.split("\n"), 1):
        if not raw.strip():
            continue
        check = _Checker(line)
        data = check.parse(raw)
        if not header:
            header = True
            if isinstance(data, dict) and "schema" in data:
                check.schema(data["schema"])
                check.fields(data, (), ("schema",))
                problems += check.problems
                if data["schema"] != SCHEMA:
                    break
                continue
            problems.append((line, f'The first line must be {{"schema": {SCHEMA}}}'))
        item = build(check, data, line) if not check.problems else None
        problems += check.problems
        if item:
            items.append(item)
    return items, problems


def _csv_rows(text, required, optional, build):
    """Read CSV. `build` receives each row as a dict of text."""
    items, problems, columns, line = [], [], None, 1
    rows = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        for row in rows:
            start, line = line, rows.line_num + 1
            if not any(cell.strip() for cell in row):
                continue
            if columns is None:
                columns = [cell.strip() for cell in row]
                missing = [c for c in ("schema", *required) if c not in columns]
                unknown = [c for c in columns if c not in ("schema", *required, *optional)]
                if missing:
                    problems.append((start, "Missing columns: " + ", ".join(missing)))
                if unknown:
                    problems.append((start, "Unknown columns: " + ", ".join(map(_show, unknown))))
                if len(set(columns)) != len(columns):
                    problems.append((start, "A column name appears twice"))
                if problems:
                    break
                continue
            if len(row) != len(columns):
                problems.append((start, f"Expected {len(columns)} columns but found {len(row)}. "
                                        "Put quotes around text that contains a comma"))
                continue
            data, check = dict(zip(columns, row)), _Checker(start)
            if data.pop("schema").strip() != str(SCHEMA):
                check.problems.append((start, f"schema must be {SCHEMA} on every row"))
            item = build(check, data, start)
            problems += check.problems
            if item:
                items.append(item)
    except csv.Error as exc:
        problems.append((line, f"Invalid CSV: {exc}"))
    return items, problems


def _csv_task(check, row, line):
    return _task(check, dict(id=row["id"], input=row["input"],
                             grade=dict(type="exact", expected=row["expected"]),
                             group=row.get("group", "").strip() or None), line)


@dataclass(frozen=True)
class SavedReply:
    id: str
    model: str
    attempt: int
    text: str
    input_tokens: int | None
    output_tokens: int | None
    truncated: bool
    failed: bool
    line: int


def _reply(check, data, line):
    if not check.fields(data, (), ("id", "model"), ("text", "attempt", "input_tokens",
                                                    "output_tokens", "truncated", "failed")):
        return None
    for name in ("id", "model"):
        check.text(data[name], (name,))
    for name in ("truncated", "failed"):
        if not isinstance(data.get(name, False), bool):
            check.fail((name,), "must be true or false")
    if "text" not in data and data.get("failed") is not True:
        check.fail((), 'is missing "text". If the provider gave no reply, write "failed": true')
    if not isinstance(data.get("text", ""), str):
        check.fail(("text",), "must be text")
    if data.get("failed") is True and data.get("text"):
        check.fail(("failed",), "cannot be true when there is a reply")
    check.whole(data.get("attempt", 1), ("attempt",), 1)
    for name in ("input_tokens", "output_tokens"):
        if data.get(name) is not None:
            check.whole(data[name], (name,), 0)
    if check.problems:
        return None
    return SavedReply(data["id"].strip(), data["model"].strip(), data.get("attempt", 1),
                      data.get("text", ""), data.get("input_tokens"), data.get("output_tokens"),
                      data.get("truncated", False), data.get("failed", False), line)


def _csv_reply(check, row, line):
    data = {k: row[k] for k in ("id", "model", "text")}
    for name in ("input_tokens", "output_tokens"):
        cell = row.get(name, "").strip()
        if cell:
            data[name] = int(cell) if re.fullmatch(r"[0-9]{1,12}", cell) else cell
    return _reply(check, data, line)


def load_replies(path, tasks, models):
    """Read saved model replies. Every one must belong to a known task and model."""
    kind = Path(path).suffix.lower()
    if kind not in (".jsonl", ".csv"):
        raise FormatError(path, [(1, "Use a .jsonl or .csv file")])
    text = _read(path)
    replies, problems = _json_rows(text, _reply) if kind == ".jsonl" else _csv_rows(
        text, ("id", "model", "text"), ("input_tokens", "output_tokens"), _csv_reply)
    ids, first = {t.id for t in tasks}, {}
    for r in replies:
        if r.id not in ids:
            problems.append((r.line, f"id {_show(r.id)} is not in the task file"))
        if r.model not in models:
            problems.append((r.line, f"model {_show(r.model)} is not in the setup file. "
                                     f"Known: {', '.join(models)}"))
        key = (r.id, r.model, r.attempt)
        if first.setdefault(key, r.line) != r.line:
            problems.append((r.line, f"repeats the reply on line {first[key]}. Use \"attempt\" if "
                                     "the model was asked more than once in one setup"))
    if not replies and not problems:
        problems.append((1, "The file has no replies"))
    if problems:
        raise FormatError(path, problems)
    return {(r.id, r.model, r.attempt): r for r in replies}


def load_setup(path):
    """Read a setup .json file. Raises FormatError listing every problem."""
    text, check = _read(path), _Checker()
    data = check.parse(text)
    if not check.problems:
        _setup_file(check, data)
    if check.problems:
        raise FormatError(path, check.problems)
    models = {}
    for name, m in data["models"].items():
        prices = m.get("usd_per_million") or {}
        models[name] = ModelConfig(
            m["base_url"].rstrip("/"), m["model"], m.get("api_key_env"),
            *(Decimal(prices[k]) if prices else None for k in ("input", "output")),
            m.get("max_output_tokens", 1024))
    setups = {}
    for name, s in data["setups"].items():
        last = len(s["steps"]) - 1
        setups[name] = Setup(tuple(
            Step(step["model"], step.get("check"),
                 *(step.get(k, "stop" if i == last else "next") for k in ("on_reject", "on_error")))
            for i, step in enumerate(s["steps"])), s.get("on_exhausted", "no_answer"))
    return SetupFile(data.get("bar", 0.9), data.get("margin", 0.03), data.get("looks", 1),
                     data.get("monthly_tasks"), data["current"], data["candidate"], models, setups)


def _setup_file(check, data):
    if isinstance(data, dict) and "schema" in data and data["schema"] != SCHEMA:
        return check.schema(data["schema"])
    complete = check.fields(data, (), ("schema", "current", "candidate", "models", "setups"),
                            ("bar", "margin", "looks", "monthly_tasks"))
    if not isinstance(data, dict):
        return
    if "schema" in data:
        check.schema(data["schema"])
    for name in ("bar", "margin"):
        if name in data:
            check.share(data[name], (name,))
    if "looks" in data:
        check.whole(data["looks"], ("looks",), 1, 2)
    if "monthly_tasks" in data:
        check.whole(data["monthly_tasks"], ("monthly_tasks",), 1)
    if not complete:
        return
    for section, validate in (("models", _model), ("setups", _setup)):
        items = data[section]
        if not isinstance(items, dict) or not items:
            check.fail((section,), "must be an object with at least one entry")
            continue
        for name, item in items.items():
            if not name.strip():
                check.fail((section,), "contains an empty name")
            validate(check, item, (section, name), data["models"])
    names = data["setups"] if isinstance(data["setups"], dict) else {}
    for role in ("current", "candidate"):
        check.choice(data[role], (role,), names)
    if data["current"] == data["candidate"]:
        check.fail(("candidate",), "must be a different setup from current")


def _model(check, data, path, _):
    if not check.fields(data, path, ("base_url", "model"),
                        ("api_key_env", "usd_per_million", "max_output_tokens")):
        return
    check.text(data["model"], path + ("model",))
    env = data.get("api_key_env")
    if "api_key_env" in data and not (
            isinstance(env, str) and re.fullmatch(r"[A-Z_][A-Z0-9_]*", env)):
        # Do not show the value: someone may have pasted the key itself.
        check.fail(path + ("api_key_env",), "must be the NAME of an environment variable, "
                   "such as OPENAI_API_KEY, never the key itself")
    _url(check, data["base_url"], path + ("base_url",), "api_key_env" in data)
    if "usd_per_million" in data:
        where = path + ("usd_per_million",)
        if check.fields(data["usd_per_million"], where, ("input", "output")):
            for name in ("input", "output"):
                check.price(data["usd_per_million"][name], where + (name,))
    if "max_output_tokens" in data:
        check.whole(data["max_output_tokens"], path + ("max_output_tokens",), 1)


def _url(check, value, path, sends_key):
    try:
        url = urlsplit(value) if isinstance(value, str) else None
        good = url and url.scheme in ("http", "https") and url.hostname and (url.port or 1)
    except ValueError:
        good = False
    if not good or re.search(r"\s", value):
        check.fail(path, "must be a web address starting with https:// or http://")
    elif url.username is not None or url.password is not None or url.query or url.fragment:
        check.fail(path, "must not contain a login, a ? or a #, because they can hold keys")
    elif url.scheme == "http" and sends_key and url.hostname not in LOOPBACK:
        check.fail(path, "must use https://, because an API key would be sent unprotected")


def _setup(check, data, path, models):
    if not check.fields(data, path, ("steps",), ("on_exhausted",)):
        return
    if "on_exhausted" in data:
        check.choice(data["on_exhausted"], path + ("on_exhausted",), ("no_answer", "last_answer"))
    steps = data["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        check.fail(path + ("steps",), f"must be a list of 1 to {MAX_STEPS} steps")
        return
    for i, step in enumerate(steps):
        where = path + ("steps", i)
        if not check.fields(step, where, ("model",), ("check", "on_reject", "on_error")):
            continue
        if isinstance(models, dict):
            check.choice(step["model"], where + ("model",), models)
        if "check" in step:
            check.rule(step["check"], where + ("check",), CHECKS)
        for name in ("on_reject", "on_error"):
            if name in step and check.choice(step[name], where + (name,), ("next", "stop")):
                if step[name] == "next" and i == len(steps) - 1:
                    check.fail(where + (name,), 'cannot be "next" because this is the last step')


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check task and setup files. Reads files only and calls no model.")
    parser.add_argument("--tasks", type=Path)
    parser.add_argument("--setup", type=Path)
    args = parser.parse_args(argv)
    if not (args.tasks or args.setup):
        parser.error("Give --tasks, --setup or both")
    for stream in (sys.stdout, sys.stderr):  # Some consoles cannot print every character.
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    failed = False
    for path, load, describe in ((args.tasks, load_tasks, _describe_tasks),
                                 (args.setup, load_setup, _describe_setup)):
        if path:
            try:
                print(f"{path}: valid. {describe(load(path))}")
            except FormatError as exc:
                failed = True
                print(exc, file=sys.stderr)
    return 2 if failed else 0


def _describe_tasks(tasks):
    groups = Counter(t.group or "(no group)" for t in tasks)
    text = f"{len(tasks)} tasks. Groups: " + ", ".join(f"{g} {n}" for g, n in groups.items())
    repeats = len(tasks) - len({t.input for t in tasks})
    if repeats:
        text += (f"\n  Warning: inputs repeated from earlier tasks: {repeats}. Repeats add little "
                 "evidence and can make a result look more certain than it is.")
    return text


def _describe_setup(file):
    text = (f"Compares {file.current} with {file.candidate}. Pass bar {file.bar:.1%}, "
            f"margin {file.margin * 100:g} points, looks {file.looks}.")
    unpriced = [name for name, m in file.models.items() if m.input_price is None]
    if unpriced:
        text += "\n  Warning: no price for " + ", ".join(unpriced) + ". Its cost is unknown, not zero."
    return text


if __name__ == "__main__":
    sys.exit(main())
