import re
import unittest
from decimal import Decimal
from pathlib import Path

from benchmark import replay
from engine import OUTCOMES, Reply, demo, route, run, summarize
from formats import CHECKS, GRADES, ModelConfig, Setup, SetupFile, Step, Task
from rules import accept, is_right
from service import CASES

ROOT = Path(__file__).parent


def model(price="1"):
    price = None if price is None else Decimal(price)
    return ModelConfig("http://127.0.0.1/v1", "m", None, price, price, 64)


def setup(*steps, exhausted="no_answer", price="1"):
    """Each step is (model, check) or (model, check, on_reject, on_error)."""
    built = []
    for i, (name, check, *actions) in enumerate(steps):
        default = "stop" if i == len(steps) - 1 else "next"
        built.append(Step(name, check, *(actions or (default, default))))
    return SetupFile(0.9, 0.03, 1, None, "s", "s", {s.model: model(price) for s in built},
                     {"s": Setup(tuple(built), exhausted)})


def label(*values):
    return {"type": "label_set", "values": list(values)}


def task(expected="good", name="t"):
    return Task(name, "question", {"type": "exact", "expected": expected}, None, 1)


def say(**replies):
    def call(request):
        value = replies[request.model]
        return value if isinstance(value, Reply) else Reply(value, 1, 1)
    return call


class RuleTests(unittest.TestCase):
    def check_table(self, function, table):
        for rule, yes, no in table:
            for text in yes:
                self.assertTrue(function(rule, text), (rule, text))
            for text in no:
                self.assertFalse(function(rule, text), (rule, text))

    def test_every_check(self):
        table = ((label("Billing", "other"), ("billing", " OTHER\n"), ("billing.", "bill", "")),
                 ({"type": "number", "min": 0, "max": "10"}, ("0", "10.0", " 5 "),
                  ("-1", "10.01", "NaN", "Infinity", "five", "1_0", "5 kg", "9" * 200)),
                 ({"type": "number", "min": 3}, ("3", "1e5"), ("2.99",)),
                 ({"type": "regex", "pattern": r"[A-Z]{3}"}, ("INR", " INR\n"), ("INRX", "x INR")),
                 ({"type": "json_fields", "required": ["a"]}, ('{"a": null}',),
                  ("{}", '["a"]', '"a"', "a", '```json\n{"a": 1}\n```', '{"a": NaN}', "[" * 100000)))
        self.assertEqual({r["type"] for r, _, _ in table}, set(CHECKS))
        self.check_table(accept, table)
        self.assertTrue(accept(None, "anything"))

    def test_every_grade(self):
        table = (({"type": "exact", "expected": "INR"}, ("INR", " INR\n"), ("inr", "INR.")),
                 ({"type": "text", "expected": "New  Delhi"}, ("new delhi", "NEW\nDELHI"), ("newdelhi",)),
                 ({"type": "label", "expected": "Billing"}, ("billing ",), ("shipping",)),
                 ({"type": "number", "expected": "0.3", "tolerance": "0.1"}, ("0.2", "0.4", ".30"),
                  ("0.41", "0.19", "about 0.3")),
                 ({"type": "regex", "pattern": "a|ab"}, ("a", "ab"), ("abc",)),
                 ({"type": "json_fields", "expected": {"n": 1, "l": [True, {"x": "y"}]}},
                  ('{"n": 1.0, "l": [true, {"x": "y"}], "extra": 0}',),
                  ('{"n": true, "l": [true, {"x": "y"}]}', '{"n": 1, "l": [1, {"x": "y"}]}',
                   '{"n": "1", "l": [true, {"x": "y"}]}', '{"n": 1}', "[]")))
        self.assertEqual({r["type"] for r, _, _ in table}, set(GRADES))
        self.check_table(is_right, table)


class EngineTests(unittest.TestCase):
    def one(self, file, call, expected="good"):
        return run(file, "s", [task(expected)], call)[0]

    def test_four_counts(self):
        two = (("a", label("good")), ("b", None))
        self.assertEqual(self.one(setup(*two), say(a="good", b="x")).outcomes, ("right_accepted",))
        self.assertEqual(self.one(setup(*two), say(a="bad", b="x")).outcomes,
                         ("wrong_rejected", "wrong_accepted"))
        self.assertEqual(self.one(setup(*two), say(a="good", b="x"), "x").outcomes, ("wrong_accepted",))
        two = (("a", label("bad")), ("b", None))
        self.assertEqual(self.one(setup(*two), say(a="good", b="good")).outcomes,
                         ("right_rejected", "right_accepted"))

    def test_one_to_four_steps(self):
        for size in range(1, 5):
            steps = [(f"m{i}", label("good")) for i in range(size)]
            replies = {f"m{i}": "bad" for i in range(size - 1)} | {f"m{size - 1}": "good"}
            r = self.one(setup(*steps), say(**replies))
            self.assertEqual([a.model for a in r.route.attempts], [f"m{i}" for i in range(size)])
            self.assertTrue(r.correct)

    def test_stop_and_next(self):
        for reply, action in (("bad", ("stop", "next")), (Reply(failed=True), ("next", "stop")),
                              ("", ("stop", "next"))):
            r = self.one(setup(("a", label("good"), *action), ("b", None)), say(a=reply, b="good"))
            self.assertEqual((len(r.route.attempts), r.route.answer), (1, None))

    def test_exhausted(self):
        steps = (("a", label("x")), ("b", label("x")), ("c", label("x")))
        call = say(a="first", b="second", c=Reply(failed=True))
        self.assertIsNone(self.one(setup(*steps), call).route.answer)
        r = self.one(setup(*steps, exhausted="last_answer"), call, "second")
        self.assertEqual((r.route.answer, r.route.accepted, r.correct), ("second", False, True))
        report = summarize([self.one(setup(*steps, exhausted="last_answer"), call, "z")])
        self.assertEqual((report["accepted"], report["wrong_delivered"]), (0, 1))

    def test_outages_and_unusable_replies_are_not_wrong_answers(self):
        def times_out(request):
            raise TimeoutError
        self.assertEqual(self.one(setup(("a", None)), times_out).outcomes, ("unavailable",))
        for reply in (Reply("  ", 1, 1), Reply("good", 1, 1, truncated=True)):
            report = summarize([self.one(setup(("a", None)), say(a=reply))])
            self.assertEqual((report["unusable"], report["wrong_accepted"], report["no_answer"]), (1, 0, 1))

    def test_programming_errors_are_not_hidden(self):
        def broken(request):
            raise KeyError("bug")
        with self.assertRaises(KeyError):
            self.one(setup(("a", None)), broken)
        with self.assertRaises(TypeError):
            self.one(setup(("a", None)), lambda request: "text")

    def test_unknown_cost_is_never_zero(self):
        for file, reply in ((setup(("a", None)), Reply("good")),
                            (setup(("a", None)), Reply("good", 1, -1)),
                            (setup(("a", None), price=None), Reply("good", 1, 1))):
            report = summarize([self.one(file, say(a=reply))])
            self.assertEqual((report["calls_with_unknown_cost"], report["usd_per_correct"]), (1, None))
        report = summarize([self.one(setup(("a", None), price="0"), say(a=Reply("good")))])
        self.assertEqual((report["calls_with_unknown_cost"], report["usd_per_correct"]), (0, 0))
        report = summarize([self.one(setup(("a", None)), say(a="bad"))])
        self.assertEqual((report["known_usd"], report["usd_per_correct"]), (Decimal("0.000002"), None))

    def test_repeat_calls_are_numbered(self):
        seen = []

        def call(request):
            seen.append((request.model, request.attempt))
            return Reply("bad", 1, 1)
        self.one(setup(("a", label("x")), ("b", label("x")), ("a", label("x"))), call)
        self.assertEqual(seen, [("a", 1), ("b", 1), ("a", 2)])

    def test_routing_never_sees_the_grade(self):
        """Changing every right answer must not change a single routing decision."""
        requests = []

        def call(request):
            requests.append(request)
            return Reply("SECRET-1" if request.model == "b" else "bad", 1, 1)
        file = setup(("a", label("x")), ("b", None))
        first = run(file, "s", [task("SECRET-1", "1"), task("SECRET-1", "2")], call)
        self.assertNotIn("SECRET-1", repr(requests))
        second = run(file, "s", [task("other", "1"), task("other", "2")], call)
        self.assertEqual([r.route for r in first], [r.route for r in second])
        self.assertEqual([r.correct for r in first + second], [True, True, False, False])
        self.assertEqual(first[0].route, route(file, "s", "1", "question", call))

    def published(self, checks, steps):
        """The 18 scripted tasks. One million tokens turns the fixed fees into prices."""
        runs = []
        for prompt, case in CASES.items():
            check = label(case["expected"]) if checks else None
            file = setup(*((s, check) for s in steps))
            for name, fee in (("economy", "0.0005"), ("premium", "0.003")):
                file.models[name] = ModelConfig("http://127.0.0.1", "m", None, Decimal(fee), Decimal(0), 64)

            def call(request):
                text = case[request.model]
                return Reply(text, 1_000_000, 0, failed=text == "!timeout")
            runs += run(file, "s", [Task(prompt, prompt, {"type": "exact", "expected": case["expected"]}, None, 1)], call)
        return summarize(runs)

    def test_matches_published_results(self):
        old = replay()
        for policy, steps in (("economy", ("economy",)), ("premium", ("premium",)),
                              ("cascade", ("economy", "premium"))):
            new = self.published(True, steps)
            self.assertEqual((new["accepted"], new["correct"]), (old[policy]["passed"],) * 2)
            self.assertEqual(new["known_usd"] * 1_000_000, old[policy]["total"])
        weak = self.published(False, ("economy", "premium"))
        self.assertEqual((weak["accepted"], weak["correct"], weak["wrong_accepted"]), (18, 11, 7))
        self.assertEqual(weak["known_usd"], Decimal("0.012"))

    def test_demo(self):
        results = demo()
        self.assertEqual([r["correct"] for r in results.values()], [3, 2])
        self.assertEqual(results["cheap-then-strong"]["wrong_accepted"], 1)
        for r in results.values():
            self.assertEqual(sum(r[o] for o in OUTCOMES), r["calls"])

    def test_guide_example_runs(self):
        guide = (ROOT / "FORMATS.md").read_text(encoding="utf8")
        code = re.search(r"```python\n(.*?)```", guide, re.S)[1]
        code = code.replace("examples/", (ROOT / "examples").as_posix() + "/")
        space = {"ask_my_model": lambda model, text: ("billing", 10, 1), "print": lambda *a: None}
        exec(code, space)
        self.assertEqual(space["report"]["tasks"], 3)


if __name__ == "__main__":
    unittest.main()
