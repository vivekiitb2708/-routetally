"""Write three SYNTHETIC sample projects: good, bad and undersized.

    python make_demo.py runs/samples
    python check.py runs/samples/good

The tickets, replies, token counts and prices are invented.
"""
import json
import random
import sys
from pathlib import Path

LABELS = ("billing", "shipping", "other")
TEXT = {"billing": "I was charged the wrong amount on order", "shipping": "I am still waiting for order",
        "other": "I have a general question about order"}
# tasks, cheap right, of which strong wrong, cheap wrong, sent on to strong, of which strong wrong
CASES = {"good": (300, 200, 5, 4, 96, 10), "bad": (300, 200, 3, 33, 67, 12),
         "undersized": (50, 30, 1, 2, 18, 1)}


def build(case):
    """Return tasks, replies and setup as plain data."""
    total, right, won, lost, passed_on, both_wrong = CASES[case]
    if right + lost + passed_on != total:
        raise ValueError("The counts must add up")
    kinds = ([("right", i >= won) for i in range(right)] + [("wrong", True)] * lost
             + [("unsure", i >= both_wrong) for i in range(passed_on)])
    random.Random(1).shuffle(kinds)
    tasks, replies = [], []
    for i, (cheap, strong_right) in enumerate(kinds):
        name, label = f"t-{i + 1:03}", LABELS[i % 3]
        wrong = LABELS[(i + 1) % 3]
        tasks.append({"id": name, "input": f"Classify as billing, shipping or other: {TEXT[label]} {1000 + i}",
                      "grade": {"type": "label", "expected": label}, "group": label})
        for model, text in (("cheap", {"right": label, "wrong": wrong, "unsure": "I am not sure"}[cheap]),
                            ("strong", label if strong_right else wrong)):
            replies.append({"id": name, "model": model, "text": text, "input_tokens": 60, "output_tokens": 3})
    setup = {"schema": 1, "bar": 0.9, "margin": 0.03, "looks": 1,
             "current": "strong only (SYNTHETIC)", "candidate": "cheap then strong (SYNTHETIC)",
             "models": {name: {"base_url": "http://127.0.0.1/v1", "model": f"INVENTED-{name.upper()}",
                               "usd_per_million": {"input": a, "output": b}}
                        for name, a, b in (("cheap", "0.10", "0.40"), ("strong", "2.00", "8.00"))},
             "setups": {"strong only (SYNTHETIC)": {"steps": [{"model": "strong"}]},
                        "cheap then strong (SYNTHETIC)": {"steps": [
                            {"model": "cheap", "check": {"type": "label_set", "values": list(LABELS)}},
                            {"model": "strong"}]}}}
    return tasks, replies, setup


def write(folder):
    for case in CASES:
        tasks, replies, setup = build(case)
        target = Path(folder) / case
        target.mkdir(parents=True, exist_ok=False)
        for name, rows in (("tasks", tasks), ("replies", replies)):
            (target / f"{name}.jsonl").write_text(
                "".join(json.dumps(row) + "\n" for row in ({"schema": 1}, *rows)), encoding="utf8")
        (target / "setup.json").write_text(json.dumps(setup, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        sys.exit("Usage: python make_demo.py NEW_FOLDER")
    try:
        write(sys.argv[1])
    except FileExistsError as exc:
        sys.exit(f"{exc.filename} already exists. Choose a new folder.")
    print(f"Wrote SYNTHETIC samples to {sys.argv[1]}. Next: python check.py {sys.argv[1]}/good")
