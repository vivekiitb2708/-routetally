import unittest
from benchmark import replay
from routetally import Model, Router, complexity


class Tests(unittest.TestCase):
    def setUp(self):
        self.router = Router(Model(2, lambda p: "a"), Model(5, lambda p: "b"))
        self.route = self.router.route

    def test_threshold(self):
        self.assertEqual(complexity("compare x then y"), 24)
        self.assertEqual(self.route("compare x then y", bool).cost, 5)
        self.assertEqual(self.route("x", bool).cost, 2)

    def test_fallback(self):
        self.assertEqual(self.route("x", "b".__eq__).cost, 7)

    def test_budget(self):
        r = self.route("x", "b".__eq__, budget=6)
        self.assertIsNone(r.answer)
        self.assertEqual(r.trace, ("economy:reject", "premium:budget"))
        self.assertEqual(r.cost, 2)

    def test_cache_rechecks(self):
        self.route("x", bool, cache=True)
        self.assertEqual(self.route("x", bool, cache=True).cost, 0)
        self.assertEqual(self.route("x", "b".__eq__, cache=True).answer, "b")
        self.assertEqual(self.route("x", bool).cost, 2)

    def test_invalid(self):
        for args in [dict(policy="other"), dict(budget=-1), dict(budget=1.5)]:
            with self.assertRaises(ValueError):
                self.route("x", bool, **args)

    def test_replay(self):
        data = replay()
        self.assertEqual(data["adaptive"]["total"], 36000)
        self.assertEqual(data["adaptive"]["passed"], 17)
        self.assertEqual(data["cascade"]["total"], 33000)
        self.assertIn("economy:unavailable", data["adaptive"]["tasks"][10]["trace"])
        self.assertFalse(data["premium"]["tasks"][11]["passed"])
