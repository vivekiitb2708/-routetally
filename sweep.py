"""Generate a budget sensitivity report for all bundled prompts."""
import csv
from pathlib import Path
from service import CASES, POLICIES, evaluate


def sweep():
    for budget in (500, 3000, 3500):
        for policy in POLICIES:
            tasks = [evaluate(dict(mode="demo", policy=policy, prompt=p, budget=budget))
                     for p in CASES]
            passed = sum(r["passed"] for r in tasks)
            spent = sum(r["nominal_micro_usd"] for r in tasks)
            calls = sum(len(r["attempts"]) for r in tasks)
            blocked = sum(any(t.endswith(":budget") for t in r["trace"]) for r in tasks)
            yield [budget, policy, len(tasks), passed, calls, blocked, spent,
                   f"{spent / (1000 * passed):.4f}" if passed else ""]


if __name__ == "__main__":
    with Path(__file__).with_name("sweep.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["budget_micro_usd", "policy", "tasks", "passes", "calls",
                         "tasks_with_skips", "total_micro_usd", "usd_per_1000_passes"])
        writer.writerows(sweep())
