import json
import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from experiment import capture, charge, compare, export, parse_rates


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.rates = parse_rates(["0.1", "0.5", "2", "6"])

    def test_arithmetic(self):
        usage = dict(prompt_tokens=10, completion_tokens=2)
        self.assertEqual(charge(usage, self.rates["economy"]), Decimal("0.000002"))
        self.assertIsNone(charge({}, self.rates["premium"]))
        self.assertIsNone(charge(usage | dict(prompt_tokens=-1), self.rates["premium"]))

    def test_bad_prices(self):
        for value in ("NaN", "Infinity", "-1"):
            with self.assertRaises(ValueError):
                parse_rates([value, "1", "2", "3"])

    def test_timeout(self):
        reports = {r["policy"]: r for r in compare(capture(18, False), self.rates)}
        self.assertEqual(reports["cascade"]["unknown_calls"], 1)
        self.assertIsNone(reports["cascade"]["usd_per_pass"])
        self.assertEqual(reports["cascade"]["passes"], 17)
        self.assertEqual(reports["adaptive"]["calls"], 22)

    @patch("service.completion")
    def test_paired_capture(self, mock):
        def fake(tier, prompt, record):
            record.update(prompt_tokens=10, completion_tokens=2)
            return "INR" if tier == "premium" else "wrong"

        mock.side_effect = fake
        with patch.dict("os.environ", {f"{p}_{s}": "test" for p in ("GROQ", "OPENAI")
                                       for s in ("MODEL", "API_KEY")}):
            run = capture(1, True)
        rows = list(compare(run, self.rates))
        self.assertEqual(rows[-1]["usd_per_pass"], "0.0000340000")
        self.assertIsNone(rows[1]["usd_per_pass"])
        self.assertIsNotNone(rows[-1]["mean_ms"])
        list(compare(run, parse_rates(["1", "1", "1", "1"])))
        self.assertEqual(mock.call_count, 2)
        self.assertNotIn("INR", json.dumps(run))

    def test_exports(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            export(folder, capture(2, False), self.rates)
            self.assertIn("SYNTHETIC", (folder / "report.html").read_text(encoding="utf8"))
            self.assertEqual(len((folder / "summary.csv").read_text().splitlines()), 5)
