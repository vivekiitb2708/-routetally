import unittest

from benchmark import replay
from routetally import POLICIES, Model
from scoring import demo, score, summarize


def fixed(answer, cost=1):
    return Model(cost, lambda prompt: answer)


def failing(prompt):
    raise TimeoutError


class ScoringTests(unittest.TestCase):
    def outcomes(self, economy, premium, check, **options):
        options.setdefault("policy", "cascade")
        return score(economy, premium, "x", check, "good".__eq__, **options)

    def test_weak_check_is_exposed(self):
        report = demo(accept_everything=True)
        self.assertEqual(report["reported_passes"], 18)
        self.assertEqual(report["correct"], 11)
        self.assertEqual(report["wrong_accepted"], 7)
        self.assertEqual(report["micro_usd"], 12000)

    def test_perfect_check_matches_published_results(self):
        published = replay()
        for policy in POLICIES:
            report = demo(accept_everything=False, policy=policy)
            self.assertEqual(report["reported_passes"], published[policy]["passed"])
            self.assertEqual(report["correct"], published[policy]["passed"])
            self.assertEqual(report["micro_usd"], published[policy]["total"])
            self.assertEqual(report["wrong_accepted"] + report["right_rejected"], 0)

    def test_four_counts(self):
        r = self.outcomes(fixed("good"), fixed("bad"), "good".__eq__)
        self.assertEqual(r.outcomes, (("economy", "right_accepted"),))
        self.assertTrue(r.correct)
        r = self.outcomes(fixed("good"), fixed("bad"), "bad".__eq__)
        self.assertEqual(r.outcomes, (("economy", "right_rejected"),
                                      ("premium", "wrong_accepted")))
        self.assertFalse(r.correct)
        self.assertEqual(r.result.answer, "bad")
        r = self.outcomes(fixed("bad"), fixed("good"), lambda a: False)
        self.assertEqual(r.outcomes, (("economy", "wrong_rejected"),
                                      ("premium", "right_rejected")))
        self.assertFalse(r.correct)

    def test_outage_and_empty_output_are_not_wrong_answers(self):
        r = self.outcomes(Model(1, failing), fixed(" "), lambda a: True)
        self.assertEqual(r.outcomes, (("economy", "unavailable"), ("premium", "unusable")))
        self.assertEqual(r.result.cost, 2)
        report = summarize([r])
        self.assertEqual((report["wrong_accepted"], report["wrong_rejected"]), (0, 0))

    def test_blocked_call_is_not_an_attempt(self):
        r = self.outcomes(fixed("bad", 2), fixed("good", 5), "good".__eq__, budget=6)
        self.assertEqual(r.outcomes, (("economy", "wrong_rejected"),))
        r = self.outcomes(fixed("bad", 2), fixed("good", 5), bool, budget=0)
        self.assertEqual((r.outcomes, r.correct), ((), False))

    def test_grader_runs_only_after_routing(self):
        events = []

        def check(answer):
            events.append("check")
            return False

        def grade(answer):
            events.append("grade")
            return True

        score(fixed("a"), fixed("b"), "x", check, grade, policy="cascade")
        self.assertEqual(events, ["check", "check", "grade", "grade"])

    def test_cache_is_refused(self):
        with self.assertRaises(ValueError):
            self.outcomes(fixed("good"), fixed("good"), bool, cache=True)


if __name__ == "__main__":
    unittest.main()
