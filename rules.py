"""Built-in routing checks and graders. EXPERIMENTAL, like the file formats.

accept() decides whether to retry and never receives the right answer.
is_right() knows the right answer and is used only after routing has ended.
"""
import json
import re
from decimal import Decimal, InvalidOperation


def _number(text):
    """Read a plain number. Extra words, units and thousands separators are refused."""
    text = text.strip()
    if len(text) > 100 or "_" in text:
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _object(text):
    """Read a JSON object. Text around it, including a code fence, is refused."""
    def refuse(name):
        raise ValueError(name)
    try:
        value = json.loads(text, parse_constant=refuse)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def _same(a, b):
    """JSON equality. Python treats true as 1, so compare the kinds first."""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_same, a, b))
    return a == b


def _label(text):
    return text.strip().casefold()


def accept(check, text):
    """Routing check. `check` is None or a validated rule from a setup file."""
    if check is None:
        return True
    kind = check["type"]
    if kind == "label_set":
        return _label(text) in map(_label, check["values"])
    if kind == "regex":
        return re.fullmatch(check["pattern"], text.strip()) is not None
    if kind == "json_fields":
        value = _object(text)
        return value is not None and all(name in value for name in check["required"])
    if kind == "number":
        value = _number(text)
        return (value is not None
                and ("min" not in check or value >= Decimal(str(check["min"])))
                and ("max" not in check or value <= Decimal(str(check["max"]))))
    raise ValueError(f"Unknown check: {kind}")


def is_right(grade, text):
    """Grader. `grade` is a validated rule from a task file."""
    kind = grade["type"]
    if kind == "exact":
        return text.strip() == grade["expected"].strip()
    if kind == "text":
        return " ".join(text.casefold().split()) == " ".join(grade["expected"].casefold().split())
    if kind == "label":
        return _label(text) == _label(grade["expected"])
    if kind == "regex":
        return re.fullmatch(grade["pattern"], text.strip()) is not None
    if kind == "json_fields":
        value = _object(text)
        return value is not None and all(
            name in value and _same(value[name], wanted)
            for name, wanted in grade["expected"].items())
    if kind == "number":
        value, wanted = _number(text), Decimal(str(grade["expected"]))
        slack = Decimal(str(grade.get("tolerance", 0)))
        return value is not None and wanted - slack <= value <= wanted + slack
    raise ValueError(f"Unknown grade: {kind}")
