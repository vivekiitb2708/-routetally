"""Exercise the public static replay against the Python service contract."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from service import CASES, POLICIES, evaluate

script = (root / "docs/results.js").read_text() + "\n" + (root / "docs/app.js").read_text()
cases = [(i, p, b) for i in range(len(CASES)) for p in POLICIES for b in [500, 3000, 3500]]
script += "\nconsole.log(JSON.stringify(" + json.dumps(cases) + ".map(c => replay(...c))))"
actual = json.loads(subprocess.check_output(["node"], input=script.encode()))
for (index, policy, budget), result in zip(cases, actual, strict=True):
    reference = evaluate(dict(mode="demo", prompt=list(CASES)[index], policy=policy, budget=budget))
    for key in ("passed", "answer", "nominal_micro_usd", "trace"):
        assert result[key] == json.loads(json.dumps(reference[key])), (index, policy, budget, key)
print(len(cases), "static and Python routing decisions agree")
