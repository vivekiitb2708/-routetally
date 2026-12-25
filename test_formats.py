import contextlib
import copy
import io
import json
import random
import re
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from formats import CHECKS, GRADES, FormatError, load_setup, load_tasks, main

EXAMPLES = Path(__file__).parent / "examples"
SETUP = json.loads((EXAMPLES / "setup.json").read_text(encoding="utf8"))
TASK = {"id": "a", "input": "x", "grade": {"type": "exact", "expected": "y"}}
FAKE_KEY = "sk-" + "test1234" * 4  # Built here so that no key-like text is in the repository.


class FormatTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, name, content):
        path = self.folder / name
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf8"))
        return path

    def problems(self, load, name, content):
        with self.assertRaises(FormatError) as caught:
            load(self.write(name, content))
        return caught.exception.problems

    def tasks(self, *items):
        return "\n".join(json.dumps(i) for i in ({"schema": 1}, *items))

    def assertProblem(self, problems, line, text):
        self.assertTrue(any(n == line and text in m for n, m in problems), problems)

    def setup_problem(self, change, text):
        data = copy.deepcopy(SETUP)
        change(data)
        problems = self.problems(load_setup, "s.json", json.dumps(data, indent=2))
        self.assertTrue(any(text in m for _, m in problems), problems)

    def test_examples_load(self):
        self.assertEqual(len(load_tasks(EXAMPLES / "tasks.jsonl")), 3)
        self.assertEqual(load_tasks(EXAMPLES / "tasks.csv")[1].grade,
                         {"type": "exact", "expected": "shipping"})
        file = load_setup(EXAMPLES / "setup.json")
        self.assertEqual(file.models["cheap"].input_price, Decimal("0.10"))
        first, last = file.setups["cheap-then-strong"].steps
        self.assertEqual((first.on_reject, last.on_reject, last.check), ("next", "stop", None))

    def test_defaults(self):
        data = copy.deepcopy(SETUP)
        for name in ("bar", "margin", "looks", "monthly_tasks"):
            del data[name]
        del data["models"]["cheap"]["usd_per_million"]
        file = load_setup(self.write("s.json", json.dumps(data)))
        self.assertEqual((file.bar, file.margin, file.looks), (0.9, 0.03, 1))
        self.assertIsNone(file.models["cheap"].input_price)

    def test_every_problem_has_its_line(self):
        found = self.problems(load_tasks, "t.jsonl", self.tasks(
            TASK, {"id": "b", "input": "x"}, TASK, {**TASK, "id": "c", "grp": "z"}) + "\n{oops")
        self.assertProblem(found, 3, 'missing "grade"')
        self.assertProblem(found, 4, "already used on line 2")
        self.assertProblem(found, 5, "grp is not a known field")
        self.assertProblem(found, 6, "Invalid JSON")
        text = (EXAMPLES / "setup.json").read_text(encoding="utf8")
        line = text[:text.index('"0.10"')].count("\n") + 1
        found = self.problems(load_setup, "s.json", text.replace('"0.10"', "0.10"))
        self.assertProblem(found, line, "must be text in quotes")

    def test_schema_version(self):
        for first, message in (({"schema": 2}, "schema 1 only"), (TASK, "first line must be"),
                               ({"schema": True}, "whole number")):
            found = self.problems(load_tasks, "t.jsonl", json.dumps(first))
            self.assertProblem(found, 1, message)
        self.setup_problem(lambda d: d.update(schema=2), "schema 1 only")
        self.setup_problem(lambda d: d.pop("schema"), 'missing "schema"')

    def test_keys_are_refused_and_never_repeated(self):
        leaky = copy.deepcopy(SETUP)
        leaky["models"]["strong"]["api_key_env"] = FAKE_KEY
        for load, name, content in (
                (load_setup, "s.json", json.dumps(leaky)),
                (load_tasks, "t.jsonl", self.tasks({**TASK, "input": FAKE_KEY})),
                (load_tasks, "t.csv", f"schema,id,input,expected\n1,a,{FAKE_KEY},y")):
            with self.assertRaises(FormatError) as caught:
                load(self.write(name, content))
            self.assertIn("looks like an API key", str(caught.exception))
            self.assertNotIn(FAKE_KEY, str(caught.exception))
        strong = lambda d: d["models"]["strong"]
        self.setup_problem(lambda d: strong(d).update(api_key="hunter2"), "Never put a key")
        self.setup_problem(lambda d: strong(d).update(api_key_env="hunter2"), "the NAME of")
        self.setup_problem(lambda d: strong(d).update(max_tokens=5), "not a known field")
        for url in ("https://user:pw@example.com", "https://example.com/v1?key=1"):
            self.setup_problem(lambda d: strong(d).update(base_url=url), "can hold keys")
        self.setup_problem(lambda d: strong(d).update(base_url="http://example.com"), "https://")

    def test_check_cannot_see_the_answer(self):
        step = lambda d: d["setups"]["cheap-then-strong"]["steps"][0]
        for kind in CHECKS:
            self.setup_problem(lambda d: step(d).update(check={"type": kind, "expected": "billing"}),
                               "cannot see the right answer")

    def test_setup_rules(self):
        cases = ((lambda d: d.update(bar=90), "write 0.9"),
                 (lambda d: d.update(margin=0), "between 0 and 1"),
                 (lambda d: d.update(looks=3), "from 1 to 2"),
                 (lambda d: d.update(looks=True), "from 1 to 2"),
                 (lambda d: d.update(candidate="strong-only"), "different setup"),
                 (lambda d: d.update(current="missing"), "must be one of"),
                 (lambda d: d["setups"]["strong-only"].update(steps=[]), "1 to 4"),
                 (lambda d: d["setups"]["strong-only"].update(steps=[{"model": "strong"}] * 5), "1 to 4"),
                 (lambda d: d["setups"]["strong-only"]["steps"][0].update(on_error="next"), "last step"),
                 (lambda d: d["models"]["strong"]["usd_per_million"].update(input="-1"), "at least 0"),
                 (lambda d: d["models"]["strong"]["usd_per_million"].update(input="NaN"), "a number"))
        for change, text in cases:
            self.setup_problem(change, text)

    def test_rule_types(self):
        good = {"exact": {"expected": "y"}, "text": {"expected": "y"}, "label": {"expected": "y"},
                "number": {"expected": "1.5", "tolerance": 0.1}, "regex": {"pattern": "a+"},
                "json_fields": {"expected": {"a": 1}}}
        self.assertEqual(set(good), set(GRADES))
        rows = [{**TASK, "id": k, "grade": {"type": k, **v}} for k, v in good.items()]
        self.assertEqual(len(load_tasks(self.write("t.jsonl", self.tasks(*rows)))), 6)
        for grade, text in (({"type": "regex", "pattern": "("}, "not a valid pattern"),
                            ({"type": "number", "expected": "ten"}, "must be a number"),
                            ({"type": "number", "expected": 1, "tolerance": -1}, "at least 0"),
                            ({"type": "json_fields", "expected": {}}, "at least one field"),
                            ({"type": ["exact"]}, "must be one of"), ("exact", "must be an object")):
            found = self.problems(load_tasks, "t.jsonl", self.tasks({**TASK, "grade": grade}))
            self.assertProblem(found, 2, text)

    def test_repeated_field_is_refused(self):
        found = self.problems(load_setup, "s.json", '{"schema": 1,\n"bar": 0.9,\n"bar": 0.5}')
        self.assertProblem(found, 3, "bar appears twice")

    def test_csv(self):
        head = "schema,id,input,expected,group\n"
        rows = load_tasks(self.write("t.csv", "\ufeff" + head.replace("\n", "\r\n")
                                     + '1,a,"two\r\nlines",y,\r\n1,b,"x, y",z,g\r\n'))
        self.assertEqual([(t.line, t.group) for t in rows], [(2, None), (4, "g")])
        found = self.problems(load_tasks, "t.csv", head + "1,a,x, y,z,g\n2,b,x,y,\n1,c,x,,\n")
        self.assertProblem(found, 2, "Put quotes around")
        self.assertProblem(found, 3, "schema must be 1")
        self.assertProblem(found, 4, "grade.expected must be text")
        self.assertProblem(self.problems(load_tasks, "t.csv", "id,answer\n"), 1, "Missing columns")

    def test_line_numbers_with_any_line_ending(self):
        rows = ["schema,id,input,expected", "1,a,x,y", "1,b,x", "1,c,x,y"]
        for ending in ("\n", "\r\n", "\r"):
            found = self.problems(load_tasks, "t.csv", ending.join(rows))
            self.assertEqual([n for n, _ in found], [3])
        found = self.problems(load_tasks, "t.jsonl", self.tasks(TASK, {"id": "b"}).replace("\n", "\r\n"))
        self.assertEqual({n for n, _ in found}, {3})

    def test_unreadable_files(self):
        for name, content, text in (("t.jsonl", b"", "empty"), ("t.jsonl", b"\n\xff", "UTF-8"),
                                    ("t.txt", b"x", ".jsonl or .csv"),
                                    ("t.jsonl", b'{"schema": 1}', "no tasks")):
            self.assertIn(text, self.problems(load_tasks, name, content)[0][1])
        with self.assertRaises(FormatError):
            load_tasks(self.folder / "missing.jsonl")

    def test_line_separator_inside_text(self):
        task = json.dumps({**TASK, "input": "a\u2028b"}, ensure_ascii=False)
        self.assertEqual(load_tasks(self.write("t.jsonl", '{"schema": 1}\n' + task))[0].input,
                         "a\u2028b")

    def test_command(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            repeated = self.write("t.jsonl", self.tasks(TASK, {**TASK, "id": "b"}))
            self.assertEqual(main(["--tasks", str(repeated)]), 0)
            self.assertEqual(main(["--setup", str(self.write("s.json", "{}"))]), 2)
        self.assertIn("repeated from earlier tasks: 1", out.getvalue())
        self.assertIn("s.json:1:", err.getvalue())

    def test_damaged_files_never_crash(self):
        rng = random.Random(7)
        junk = ["", "{", "}", "[", "]", ",", ":", '"', "null", "true", "-1", "1e999", "NaN",
                "{}", "[]", "\n", "\\", "\ud800".encode("utf8", "surrogatepass")]
        for name, load in (("tasks.jsonl", load_tasks), ("tasks.csv", load_tasks),
                           ("setup.json", load_setup)):
            text = (EXAMPLES / name).read_text(encoding="utf8")
            for i in range(400):
                # Windows and Linux end lines differently, so try both everywhere.
                data = bytearray(text.replace("\n", "\r\n" if i % 2 else "\n").encode("utf8"))
                for _ in range(rng.randint(1, 3)):
                    i = rng.randrange(len(data))
                    piece = rng.choice(junk)
                    data[i:i + rng.randint(0, 12)] = piece if isinstance(piece, bytes) else piece.encode()
                try:
                    load(self.write(name, bytes(data)))
                except FormatError as exc:
                    self.assertTrue(exc.problems)
                    lines = len(re.split(rb"\r\n|\r|\n", data))
                    self.assertLessEqual(max(n for n, _ in exc.problems), lines)


if __name__ == "__main__":
    unittest.main()
