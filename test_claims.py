"""Published figures must match what the code produces."""
import unittest
from pathlib import Path

from scoring import demo

ROOT = Path(__file__).parent


class ClaimTests(unittest.TestCase):
    def test_readme_table(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8").replace("*", "")
        for weak in (False, True):
            r = demo(weak)
            cost = r["micro_usd"] / r["correct"] / 1000
            self.assertIn(f"| {r['reported_passes']} | {r['correct']} | "
                          f"{r['wrong_accepted']} | ${cost:.2f} |", readme)

    def test_page_headline(self):
        page = (ROOT / "docs/index.html").read_text(encoding="utf8")
        r = demo(True)
        for text in (f"{r['reported_passes']} reported", f"{r['correct']} correct",
                     f"{r['wrong_accepted']} wrong answers", "SYNTHETIC"):
            self.assertIn(text, page)

    def test_withdrawn_claim_stays_out(self):
        for name in ("README.md", "docs/index.html", "docs/lab.html"):
            self.assertNotIn("cascade wins", (ROOT / name).read_text(encoding="utf8").lower())


if __name__ == "__main__":
    unittest.main()
