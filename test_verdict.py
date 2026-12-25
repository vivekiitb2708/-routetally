import unittest
from dataclasses import replace
from decimal import Decimal
from math import exp, lgamma, log
from pathlib import Path
from statistics import NormalDist

from engine import Attempt, Route, TaskRun
from formats import Task, load_setup
from verdict import (EXAMPLES, NOT_ENOUGH, NOT_SAFE, SAFE, critical, decide, difference, explain,
                     fewest_tasks, judge, tasks_needed, wilson)

FILE = load_setup(Path(__file__).parent / "examples" / "setup.json")
Z = critical()


def result(name, value, usd="0.001", group=None):
    """`value` is True, False or None for an outage."""
    down = value is None
    attempt = Attempt("m", "unavailable" if down else "accepted", "", usd and Decimal(usd))
    outcome = "unavailable" if down else "right_accepted" if value else "wrong_accepted"
    return TaskRun(name, group, Route((attempt,), not down, None if down else "x"), (outcome,), bool(value))


def compare(pairs, file=FILE, inputs=None, groups=None, costs=("0.002", "0.001")):
    tasks = [Task(str(i), inputs[i] if inputs else f"input {i}", {}, groups and groups[i], 1)
             for i in range(len(pairs))]
    runs = [[result(str(i), p[side], costs[side]) for i, p in enumerate(pairs)] for side in (0, 1)]
    return decide(file, tasks, *runs)


def pairs(both, won, lost, neither=0):
    return ([(True, True)] * both + [(False, True)] * won + [(True, False)] * lost
            + [(False, False)] * neither)


class StatisticsTests(unittest.TestCase):
    def test_tango_published_examples(self):
        # Tango 1998, tables VII and V. The paper gives three decimals.
        low, high = difference(9, 3, 32, Z)
        self.assertEqual((round(low, 3), round(high, 3)), (-0.027, 0.390))
        self.assertEqual(round(difference(0, 1, 44, NormalDist().inv_cdf(0.95))[0], 3), -0.096)

    def test_intervals_are_symmetric_and_bounded(self):
        for right, n in ((0, 20), (5, 20), (20, 20), (0, 1), (1, 1)):
            low, high = wilson(right, n, Z)
            other = wilson(n - right, n, Z)
            self.assertAlmostEqual(low, 1 - other[1])
            self.assertTrue(0 <= low <= right / n <= high <= 1)
        for won, lost, n in ((0, 0, 9), (3, 1, 9), (9, 0, 9), (0, 9, 9), (0, 1, 1)):
            low, high = difference(won, lost, n, Z)
            back = difference(lost, won, n, Z)
            self.assertAlmostEqual(low, -back[1])
            self.assertTrue(-1 <= low <= (won - lost) / n <= high <= 1)

    def test_false_safe_rate_at_the_margin(self):
        """Exact chance of passing the margin when the truth is exactly at the margin."""
        n, won, lost = 200, 0.02, 0.05
        total = 0
        for a in range(31):
            for b in range(41):
                if difference(a, b, n, Z)[0] > -0.03:
                    total += exp(lgamma(n + 1) - lgamma(a + 1) - lgamma(b + 1) - lgamma(n - a - b + 1)
                                 + a * log(won) + b * log(lost) + (n - a - b) * log(1 - won - lost))
        self.assertTrue(0.01 < total < 0.027, total)


class RuleTests(unittest.TestCase):
    def test_agreed_examples(self):
        found = {name: judge(right, won, lost, n, 0.9, 0.03) for name, n, right, won, lost in EXAMPLES}
        self.assertEqual(found, {"Good": SAFE, "Bad": NOT_SAFE, "Borderline": NOT_ENOUGH,
                                 "Undersized": NOT_ENOUGH, "18-task demo": NOT_ENOUGH})

    def test_limits_apply_to_the_range_not_the_average(self):
        self.assertEqual(judge(280, 4, 9, 300, 0.9, 0.03), NOT_ENOUGH)  # 93.3%, 1.7 points worse
        self.assertEqual(judge(280, 4, 9, 300, 0.8, 0.10), SAFE)
        self.assertEqual(judge(280, 0, 0, 300, 0.99, 0.03), NOT_SAFE)  # Bar alone
        self.assertEqual(judge(285, 0, 15, 300, 0.8, 0.01), NOT_SAFE)  # Margin alone

    def test_too_few_tasks_are_never_safe(self):
        fewest = fewest_tasks(0.9, 0.03)
        self.assertEqual(fewest, 125)
        for n in range(1, fewest):
            for won in {0, min(3, n), n // 2, n}:
                self.assertNotEqual(judge(n, won, 0, n, 0.9, 0.03), SAFE)
        self.assertEqual(judge(fewest, 0, 0, fewest, 0.9, 0.03), SAFE)
        self.assertEqual(judge(0, 0, 0, 0, 0.9, 0.03), NOT_ENOUGH)

    def test_two_looks_are_stricter(self):
        self.assertGreater(critical(2), critical(1))
        self.assertGreater(fewest_tasks(0.9, 0.03, 2), fewest_tasks(0.9, 0.03, 1))
        self.assertEqual((judge(130, 0, 0, 130, 0.9, 0.03, 1), judge(130, 0, 0, 130, 0.9, 0.03, 2)),
                         (SAFE, NOT_ENOUGH))

    def test_tasks_needed(self):
        need = tasks_needed(280, 4, 9, 300, 0.9, 0.03)
        self.assertTrue(2000 < need < 2500, need)
        self.assertGreater(tasks_needed(280, 4, 9, 300, 0.9, 0.03, 2), need)
        self.assertIsNone(tasks_needed(85, 0, 0, 100, 0.9, 0.03))  # Below the bar
        self.assertIsNone(tasks_needed(95, 0, 4, 100, 0.9, 0.03))  # Beyond the margin
        self.assertIsNone(tasks_needed(90001, 0, 0, 100000, 0.9, 0.03))  # Out of reach


class DecideTests(unittest.TestCase):
    def test_counts(self):
        v = compare(pairs(281, 5, 4, 10))
        self.assertEqual((v.verdict, v.tasks, v.current_right, v.right, v.won, v.lost),
                         (SAFE, 300, 285, 286, 5, 4))
        self.assertEqual((v.cost, v.cost_change), ("cheaper", -0.5))

    def test_cost_never_changes_the_verdict(self):
        for costs, word in ((("1", "2"), "not cheaper"), (("1", "1"), "not cheaper"),
                            (("1", None), "unknown"), (("0", "0"), "not cheaper")):
            v = compare(pairs(300, 0, 0), costs=costs)
            self.assertEqual((v.verdict, v.cost), (SAFE, word))
        self.assertIn("SAFE, no saving", explain(compare(pairs(300, 0, 0), costs=("1", "2")), FILE))
        self.assertIn("SAFE, saving unknown", explain(compare(pairs(300, 0, 0), costs=("1", None)), FILE))

    def test_repeats_do_not_add_evidence(self):
        v = compare(pairs(300, 0, 0), inputs=[f"input  {i % 20} " for i in range(300)])
        self.assertEqual((v.verdict, v.tasks, v.repeats), (NOT_ENOUGH, 20, 280))

    def test_outages_never_decide(self):
        good, bad = pairs(300, 0, 0), pairs(255, 3, 33, 9)
        self.assertEqual(compare(good + [(True, None)]).verdict, SAFE)
        v = compare(good + [(True, None)] * 40)
        self.assertEqual((v.verdict, v.tasks, v.outages), (NOT_ENOUGH, 300, 40))
        self.assertIn("Run those tasks again", explain(v, FILE))
        self.assertEqual(compare(good + [(None, True)] * 40).verdict, SAFE)
        self.assertEqual(compare(bad + [(None, False)] * 5).verdict, NOT_SAFE)
        self.assertEqual(compare(bad + [(None, None)] * 100).verdict, NOT_ENOUGH)
        v = compare([(None, None)] * 200)
        self.assertEqual((v.verdict, v.tasks), (NOT_ENOUGH, 0))
        explain(v, FILE)

    def test_fallback_after_an_outage_still_counts(self):
        run = replace(result("0", True), route=Route(
            (Attempt("a", "unavailable", "", Decimal(0)), Attempt("b", "accepted", "x", Decimal(0))),
            True, "x"))
        v = decide(FILE, [Task("0", "q", {}, None, 1)], [run], [run])
        self.assertEqual((v.outages, v.right), (0, 1))

    def test_both_setups_must_run_the_same_tasks(self):
        tasks = [Task(str(i), str(i), {}, None, 1) for i in range(2)]
        a, b = result("0", True), result("1", True)
        for current, candidate in (([a, b], [a]), ([a, b], [b, a]), ([a, b], [a, a]), ([], [])):
            with self.assertRaises(ValueError):
                decide(FILE, tasks, current, candidate)
        with self.assertRaises(ValueError):
            decide(FILE, [], [], [])

    def test_weak_group_is_shown_even_when_safe(self):
        rows = pairs(300, 0, 0) + [(True, False)] * 2
        v = compare(rows, groups=["main"] * 300 + ["refunds"] * 2)
        self.assertEqual(v.verdict, SAFE)
        self.assertIn("refunds 0 of 2, against 2", explain(v, FILE))

    def test_advice(self):
        rows = pairs(276, 4, 9, 11)
        text = explain(compare(rows), FILE)
        self.assertIn("NOT ENOUGH EVIDENCE", text)
        self.assertIn("more tasks would have been needed", text)
        self.assertIn("Run a new test with fresh tasks", text)
        self.assertIn("add fresh tasks once", explain(compare(rows, replace(FILE, looks=2)),
                                                      replace(FILE, looks=2)))
        self.assertIn("need at least 125 different tasks", explain(compare(pairs(20, 0, 0)), FILE))
        self.assertIn("unlikely to make this safe", explain(compare(pairs(95, 0, 4, 1)), FILE))
        self.assertNotIn("SAFE", explain(compare(rows), FILE).replace("NOT SAFE", ""))


if __name__ == "__main__":
    unittest.main()
