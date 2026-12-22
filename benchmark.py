"""Offline replay of hand-authored responses, no network or inference."""
import csv
import json
from pathlib import Path
from routetally import Model, Router, POLICIES, complexity

ROOT = Path(__file__).parent


def replay():
    with (ROOT / "cases.csv").open(encoding="utf8", newline="") as source:
        rows = list(csv.DictReader(source))
    lookup = {r["prompt"]: r for r in rows}
    if not rows or len(lookup) != len(rows):
        raise ValueError("Expected unique prompts")

    def provider(name):
        def generate(prompt):
            response = lookup[prompt][name]
            if response == "!timeout":
                raise TimeoutError
            return response
        return generate

    router = Router(Model(500, provider("economy")), Model(3000, provider("premium")))
    data = {}
    for policy in POLICIES:
        tasks = []
        for row in rows:
            prompt = row["prompt"]
            result = router.route(prompt, row["expected"].__eq__, policy=policy)
            tasks.append(dict(prompt=prompt, expected=row["expected"], score=complexity(prompt), cost=result.cost,
                              passed=result.answer is not None, trace=result.trace))
        total = sum(t["cost"] for t in tasks)
        passed = sum(t["passed"] for t in tasks)
        data[policy] = dict(total=total, passed=passed, tasks=tasks,
                            per_pass=round(total / passed, 2) if passed else None)
    return data


if __name__ == "__main__":
    data = replay()
    for policy, stats in data.items():
        print(policy, stats["passed"], "/", len(stats["tasks"]), "passed |",
              stats["total"], "µUSD |", stats["per_pass"], "µUSD/pass")
    (ROOT / "docs/results.js").write_text(
        "const results = " + json.dumps(data, indent=2) + ";\n", encoding="utf8")
