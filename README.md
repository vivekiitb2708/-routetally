# RouteTally

[![Verify](https://github.com/vivekiitb2708/-routetally/actions/workflows/check.yml/badge.svg)](https://github.com/vivekiitb2708/-routetally/actions/workflows/check.yml)
**Python 3.10+ · Apache 2.0 · v0.3**

Which routing policy costs the least **per successful task** at your required pass rate?

RouteTally compares two model tiers under a fixed spending limit. Inspect the cost of failed answers, timeouts and retries alongside successful calls. The included replay runs offline with scripted responses and illustrative fees.

[API guide](API.md) · [Budget report](sweep.csv) · [Routing engine](routetally.py) · [Replay cases](cases.csv) · [Dashboard source](docs/index.html) · [Test runs](../../actions)

## Paired model experiments

Run `python experiment.py --out runs/demo` and open `runs/demo/report.html`. The default simulation needs no credentials. [Experiment guide](EXPERIMENTS.md) · [Sample CSV](example.csv) · [HTML report source](docs/sample.html)

One capture records both tiers for each task. Replay all four policies against the same outcomes and change token prices offline. The report distinguishes capture spend from projected policy spend. Missing usage suppresses the affected cost-per-pass estimate.

The token experiment uses a separate accounting method from the fixed-fee playground below.


## Run the lab

From a checkout of this repository, run the following commands. The router and replay use only the Python standard library.

```sh
python -m unittest -v
python benchmark.py
python sweep.py
python service.py
```

Open [the playground](http://127.0.0.1:8000) or open `docs/index.html` directly. Try the banana example at two budgets, then open **Benchmark**. Set the minimum pass rate to 90%, select Cascade and filter for retries. Raise the requirement to 95% to see what happens when every policy falls short.

## How much room does a retry need?

| Per-task cap | Economy | Premium | Adaptive | Cascade |
|---|---:|---:|---:|---:|
| $0.0005 | 10 | 0 | 8 | 10 |
| $0.0030 | 10 | 17 | 14 | 10 |
| $0.0035 | 10 | 17 | 17 | 17 |

Each cell counts passes out of 18 scripted tasks. At $0.0030, spending $0.0005 on Economy leaves too little for Premium. At $0.0035 the retry fits. Compare policies at your actual per-request limit before choosing one.

Run `python checks/parity.py` with Node.js installed to compare all 216 static decisions with the Python implementation. This reuses the same 18 tasks across 12 settings.

## How the service works

```mermaid
flowchart TD
    A[Labelled task] --> B{Routing policy}
    B --> C[Economy]
    B --> D[Premium]
    C --> E{Accepted?}
    E -->|Yes| F[Result and trace]
    E -->|No| G{Retry allowed and affordable?}
    G -->|Yes| D
    G -->|No| F
    D --> H[Check answer]
    H --> F
```

The server checks the nominal budget before every call. Demo mode uses the CSV fixtures. Live mode requires an explicit flag, model names and credentials.

## Cost comparison at the highest cap

| Policy | Passed | Spend | USD per 1,000 passes |
|:--|--:|--:|--:|
| Economy only | 10/18 | $0.009 | $0.90 |
| Premium only | 17/18 | $0.054 | $3.18 |
| Adaptive | 17/18 | $0.036 | $2.12 |
| Cascade | 17/18 | $0.033 | $1.94 |

**Cascade wins at a 90% target in this simulation.** Adaptive sends six prompts directly to Premium. Economy could solve two of those, so the extra Premium calls outweigh the six Economy fees avoided. Both tiers miss the same letter-counting question.

The final column scales total spend divided by accepted answers to 1,000 passes. Failed tasks still contribute to spend. These 18 hand-written examples test accounting and control flow. They cannot establish real model performance or customer savings.

### Method

- Economy costs 500 microdollars per attempt and Premium costs 3,000. Even simulated timeouts incur the full fee. Validation is free here. Caching is disabled during comparisons.
- Cascade starts with Economy and tries Premium once on rejection, timeout or connection failure.
- Adaptive counts whitespace-separated words and adds ten for each exact case-insensitive occurrence of `compare`, `then`, `unless` or `infer`. At 20 or above it uses Premium alone. Otherwise it runs Cascade.
- The evaluator checks exact equality against the answer key. A live application needs an independent validator. An imperfect validator may accept mistakes or trigger unnecessary retries.

## Integrate your own callables

```python
from routetally import Model, Router

router = Router(
    economy=Model(500, lambda prompt: "unknown"),
    premium=Model(3000, lambda prompt: "INR"),
)
result = router.route("Currency code for India", lambda s: s == "INR",
                      policy="adaptive", budget=3500)
assert result.answer == "INR"
assert result.trace == ("economy:reject", "premium:pass")
assert result.cost == 3500
```

Replace each lambda with a function taking one prompt and returning text. The budget covers configured fixed fees only. The [local service](service.py) adds optional Groq and OpenAI clients. Live usage is measured in tokens when available. Dollar amounts are illustrative. A blocked or exhausted route returns `answer=None`. Unexpected exceptions propagate.

Use `cache=True` for exact prompt reuse within one router and policy. Hits are revalidated. The in-memory cache has no expiry or size bound. Keep instances separate by user and model configuration, and leave caching off for sensitive prompts.

## Next experiment

Replay a consented, de-identified workload using measured token charges, latency and independent labels. Compare policies on held-out tasks and include validator fees before quoting savings to customers.

[Apache License 2.0](LICENSE)
