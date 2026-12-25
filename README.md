# RouteTally

[![Verify](https://github.com/vivekiitb2708/-routetally/actions/workflows/check.yml/badge.svg)](https://github.com/vivekiitb2708/-routetally/actions/workflows/check.yml)
**Python 3.10+ · Apache 2.0 · v0.3**

Your fallback setup says every task passed. How many answers were actually right?

Many teams send work to a cheap model first and retry on a stronger one when a check rejects the answer. The result is only as good as that check. RouteTally replays tasks through the setup and counts reported passes and correct answers separately.

| Same 18 tasks, same fallback | Reported passes | Actually correct | Wrong but accepted | USD per 1,000 correct |
|:--|--:|--:|--:|--:|
| Perfect check (sees the answer key) | 17 | 17 | 0 | $1.94 |
| Weak check (accepts everything) | **18** | **11** | **7** | $1.09 |

The weak check looks better on passes and cheaper per correct answer, yet it lets seven wrong answers through. No single number shows that.

**Synthetic example:** scripted answers and illustrative fees, not measurements of real models. Reproduce it with `python scoring.py`.

## Try it on answers you already have

```sh
python make_demo.py runs/samples
python check.py runs/samples/good
```

The first command writes three synthetic sample projects. The second gives this verdict, shortened here:

```text
VERDICT: SAFE
  Right answers: 286 of 300, against 285 now.
  Difference is plausibly -1.9 to +2.7 points. The limit is -3.
  Cost: cheaper (-63.0%).

Checks in cheap then strong (SYNTHETIC):
  Step 1, cheap, label_set: accepted 204, of which 4 were wrong. Rejected 96, of which 0 were right.
```

Try `runs/samples/bad` and `runs/samples/undersized` too. To use your own data, put `tasks.jsonl`, `setup.json` and `replies.jsonl` in a folder ([format guide](FORMATS.md)). Nothing is sent anywhere and no model is called. **Experimental:** the file formats may still change.

**Status:** an early prototype. It does not call your models for you, so you bring the replies. The older replay and experiments below run 18 bundled tasks only.

[API guide](API.md) · [Budget report](sweep.csv) · [Routing engine](routetally.py) · [Replay cases](cases.csv) · [Dashboard source](docs/index.html) · [Test runs](../../actions) · [File formats](FORMATS.md) · [Changelog](CHANGELOG.md)

## Paired model experiments

Run `python experiment.py --out runs/demo` and open `runs/demo/report.html`. The default simulation needs no credentials. [Experiment guide](EXPERIMENTS.md) · [Sample CSV](example.csv) · [HTML report source](docs/sample.html)

One capture records both tiers for each task. Replay all four policies against the same outcomes and change token prices offline. The report distinguishes capture spend from projected policy spend. Missing usage suppresses the affected cost-per-pass estimate.

The token experiment uses a separate accounting method from the fixed-fee playground below.


## Run the lab

The router and replay use only the Python standard library. The repository name starts with a hyphen, so the `./` below is needed.

```sh
git clone https://github.com/vivekiitb2708/-routetally
cd ./-routetally
python -m unittest -v
python scoring.py
python benchmark.py
python sweep.py
python service.py
```

Open [the playground](http://127.0.0.1:8000) or open `docs/index.html` directly. Try the banana example at two budgets, then open **Benchmark**. Set the minimum pass rate to 90%, select Cascade and filter for retries. Raise the requirement to 95% to see what happens when every policy falls short.

## How much room does a retry need?

| Per-task cap | Economy | Premium | Adaptive (experimental) | Cascade |
|---|---:|---:|---:|---:|
| $0.0005 | 10 | 0 | 8 | 10 |
| $0.0030 | 10 | 17 | 14 | 10 |
| $0.0035 | 10 | 17 | 17 | 17 |

Each cell counts passes out of 18 scripted tasks, with a perfect check. At $0.0030, spending $0.0005 on Economy leaves too little for Premium. At $0.0035 the retry fits. Compare policies at your actual per-request limit before choosing one.

Run `python checks/parity.py` with Node.js installed to compare all 216 static decisions with the Python implementation. This reuses the same 18 tasks across 12 settings.

**Deprecated:** the JavaScript copy of the router in `docs/app.js` is kept for the static playground and will be removed in the next major version. New features are added to the Python version only. Do not build on the JavaScript copy.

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

## Cost comparison with a perfect check

Here the retry check is also the answer key. Cascade therefore passes whenever either model is right and can never score below Premium. Treat its row as a best case, not a forecast.

| Policy | Passed | Spend | USD per 1,000 passes |
|:--|--:|--:|--:|
| Economy only | 10/18 | $0.009 | $0.90 |
| Premium only | 17/18 | $0.054 | $3.18 |
| Cascade | 17/18 | $0.033 | $1.94 |
| Adaptive (experimental) | 17/18 | $0.036 | $2.12 |

**This does not show that Cascade is better.** With 17 of 18 correct, the 95% interval for the true pass rate runs from about 74% to 99%, so 18 tasks cannot confirm a 90% target. Adaptive sends six prompts directly to Premium. Economy could solve two of those, so the extra Premium calls outweigh the six Economy fees avoided. Both tiers miss the same letter-counting question.

The final column scales total spend divided by accepted answers to 1,000 passes. Failed tasks still contribute to spend. These 18 hand-written examples test accounting and control flow. They cannot establish real model performance or customer savings.

### Method

- Economy costs 500 microdollars per attempt and Premium costs 3,000. Even simulated timeouts incur the full fee. Validation is free here. Caching is disabled during comparisons.
- Cascade starts with Economy and tries Premium once on rejection, timeout or connection failure.
- Adaptive is experimental and not recommended. Its rule is a rough word count that punctuation can defeat: `Compare` scores 11 but `Compare,` scores 1. It remains the default in `Router.route` and the local API so that existing code keeps working. Set `policy` explicitly. Adaptive counts whitespace-separated words and adds ten for each exact case-insensitive occurrence of `compare`, `then`, `unless` or `infer`. At 20 or above it uses Premium alone. Otherwise it runs Cascade.
- The evaluator checks exact equality against the answer key. A live application needs an independent validator, which may accept mistakes or trigger unnecessary retries. `scoring.py` keeps that validator separate from the grader and counts both kinds of mistake.

## Integrate your own callables

```python
from routetally import Model, Router

router = Router(
    economy=Model(500, lambda prompt: "unknown"),
    premium=Model(3000, lambda prompt: "INR"),
)
result = router.route("Currency code for India", lambda s: s == "INR",
                      policy="cascade", budget=3500)
assert result.answer == "INR"
assert result.trace == ("economy:reject", "premium:pass")
assert result.cost == 3500
```

Replace each lambda with a function taking one prompt and returning text. The budget covers configured fixed fees only. The [local service](service.py) adds optional Groq and OpenAI clients. Live usage is measured in tokens when available. Dollar amounts are illustrative. A blocked or exhausted route returns `answer=None`. Unexpected exceptions propagate.

Use `cache=True` for exact prompt reuse within one router and policy. Hits are revalidated. The in-memory cache has no expiry or size bound. Keep instances separate by user and model configuration, and leave caching off for sensitive prompts.

## Next experiment

Replay a consented, de-identified workload using measured token charges, latency and independent labels. Compare policies on held-out tasks and include validator fees before quoting savings to customers.

[Apache License 2.0](LICENSE)
