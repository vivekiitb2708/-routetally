import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

import make_demo
from check import main
from formats import FormatError, load_replies, load_setup, load_tasks

ROOT = Path(__file__).parent


class CheckTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "samples"
        make_demo.write(self.folder)
        self.good = self.folder / "good"

    def command(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def rows(self, path):
        return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()[1:]]

    def save(self, path, rows):
        path.write_text("".join(json.dumps(r) + "\n" for r in ({"schema": 1}, *rows)), encoding="utf8")
        return path

    def reply_problem(self, rows, text, name="r.jsonl"):
        path = self.folder / name
        path.write_text(rows, encoding="utf8") if isinstance(rows, str) else self.save(path, rows)
        with self.assertRaises(FormatError) as caught:
            load_replies(path, load_tasks(self.good / "tasks.jsonl"),
                         load_setup(self.good / "setup.json").models)
        self.assertIn(text, str(caught.exception))

    def test_three_samples(self):
        for case, code, word, right in (("good", 0, "SAFE", "286 of 300, against 285"),
                                        ("bad", 1, "NOT SAFE", "255 of 300, against 285"),
                                        ("undersized", 3, "NOT ENOUGH EVIDENCE", "47 of 50, against 48")):
            found, out, _ = self.command(self.folder / case)
            self.assertEqual(found, code)
            self.assertTrue(out.startswith(f"VERDICT: {word}\n"), out)
            self.assertIn(right, out)
            self.assertIn("SYNTHETIC", out)

    def test_check_is_judged_apart_from_the_last_model(self):
        _, out, _ = self.command(self.good)
        self.assertIn("accepted 204, of which 4 were wrong. Rejected 96, of which 0 were right", out)
        ids = re.search("Wrong but accepted: (.*)", out)[1].split(", ")
        self.assertEqual(len(ids), 4)

    def test_weak_check_is_caught(self):
        """The same replies with no check at all: unsure answers reach the user."""
        path = self.good / "setup.json"
        data = json.loads(path.read_text(encoding="utf8"))
        del data["setups"][data["candidate"]]["steps"][0]["check"]
        path.write_text(json.dumps(data), encoding="utf8")
        code, out, _ = self.command(self.good)
        self.assertEqual(code, 1)
        self.assertIn("200 of 300", out)
        self.assertIn("has no check", out)

    def test_check_on_a_later_step(self):
        path = self.good / "setup.json"
        data = json.loads(path.read_text(encoding="utf8"))
        steps = data["setups"][data["candidate"]]["steps"]
        steps[1]["check"] = steps[0]["check"]
        path.write_text(json.dumps(data), encoding="utf8")
        code, out, _ = self.command(self.good)
        self.assertEqual(code, 0)
        self.assertIn("Step 1, cheap, label_set: accepted 204, of which 4 were wrong", out)
        self.assertIn("Step 2, strong, label_set: accepted 96, of which 10 were wrong", out)

    def test_live_fallback_logs_give_no_verdict(self):
        path = self.good / "replies.jsonl"
        rows = self.rows(path)
        unsure = {r["id"] for r in rows if "not sure" in r["text"]}
        self.save(path, [r for r in rows if r["model"] == "cheap" or r["id"] in unsure])
        need = self.folder / "need.jsonl"
        code, out, err = self.command(self.good, "--missing", need)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("at least 204 more replies from strong", err)
        self.assertIn("live fallback", err)
        saved = [json.loads(line) for line in need.read_text(encoding="utf8").splitlines()]
        self.assertEqual({r["id"] for r in saved}, {r["id"] for r in rows} - unsure)

    def test_replies_not_needed_may_be_absent(self):
        path = self.good / "setup.json"
        data = json.loads(path.read_text(encoding="utf8"))
        data["setups"]["cheap only"] = {"steps": [{"model": "cheap"}]}
        data["current"] = "cheap only"
        path.write_text(json.dumps(data), encoding="utf8")
        rows = self.rows(self.good / "replies.jsonl")
        unsure = {r["id"] for r in rows if "not sure" in r["text"]}
        self.save(self.good / "replies.jsonl", [r for r in rows if r["model"] == "cheap" or r["id"] in unsure])
        self.assertEqual(self.command(self.good)[0], 0)

    def test_json_report_has_no_text(self):
        report = self.folder / "report.json"
        self.command(self.good, "--json", report)
        text = report.read_text(encoding="utf8")
        data = json.loads(text)
        self.assertEqual((data["verdict"]["verdict"], data["checks"][0]["wrong_accepted"]), ("safe", 4))
        for private in ("Classify", "not sure", "order"):
            self.assertNotIn(private, text)

    def test_output_is_never_overwritten(self):
        for option in ("--json", "--missing"):
            for path in (self.good / "tasks.jsonl", self.folder / "no" / "x.json"):
                with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                    main([str(self.good), option, str(path)])

    def test_every_bad_file_is_reported_together(self):
        (self.good / "tasks.jsonl").write_text("oops", encoding="utf8")
        (self.good / "setup.json").write_text("{}", encoding="utf8")
        code, out, err = self.command(self.good)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("tasks.jsonl:1:", err)
        self.assertIn("setup.json:1:", err)

    def test_reply_rules(self):
        ok = {"id": "t-001", "model": "cheap", "text": "billing"}
        for change, text in (({"id": "t-999"}, "not in the task file"), ({"model": "gpt"}, "not in the setup file"),
                             ({"text": None}, "text must be text"), ({"failed": True}, "when there is a reply"),
                             ({"failed": "no"}, "true or false"), ({"input_tokens": -1}, "at least 0"),
                             ({"attempt": 0}, "at least 1"), ({"answer": "x"}, "not a known field")):
            self.reply_problem([{**ok, **change}], text)
        self.reply_problem([ok, ok], "repeats the reply on line 2")
        self.reply_problem([{"id": "t-001", "model": "cheap"}], 'write "failed": true')
        self.reply_problem([], "no replies")
        self.reply_problem("schema,id,model,text,input_tokens\n1,t-001,cheap,billing,6.5\n",
                           "whole number", "r.csv")

    def test_csv_replies(self):
        path = self.folder / "r.csv"
        path.write_text("schema,id,model,text,input_tokens,output_tokens\n"
                        '1,t-001,cheap,"a, b",60,\n1,t-002,cheap,,,\n', encoding="utf8")
        found = load_replies(path, load_tasks(self.good / "tasks.jsonl"),
                             load_setup(self.good / "setup.json").models)
        first, second = found.values()
        self.assertEqual((first.text, first.input_tokens, first.output_tokens), ("a, b", 60, None))
        self.assertEqual((second.text, second.failed), ("", False))

    def test_unknown_tokens_do_not_change_quality(self):
        path = self.good / "replies.jsonl"
        self.save(path, [{k: r[k] for k in ("id", "model", "text")} for r in self.rows(path)])
        code, out, _ = self.command(self.good)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("VERDICT: SAFE, saving unknown"))

    def test_readme_output_is_real(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        shown = re.search(r"```text\n(.*?)```", readme, re.S)[1]
        _, out, _ = self.command(self.good)
        for line in filter(None, shown.splitlines()):
            self.assertIn(line, out.splitlines())


if __name__ == "__main__":
    unittest.main()
