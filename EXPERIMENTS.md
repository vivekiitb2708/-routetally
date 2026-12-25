# Paired evaluation guide

## First run

```sh
python experiment.py --out runs/demo
python experiment.py --replay runs/demo/capture.json --rates 0.1 0.3 1 4 --out runs/alternative
```

Open either report.html file locally. Each new directory also contains summary.csv, rates.json and capture.json. Use fresh directory names to preserve history. The repository ignores runs/ by default. Captures contain prompts, outcomes and usage metadata. Treat them as private. Raw model responses and credentials are excluded.

The demo uses the 18 bundled tasks, scripted outcomes and artificial counts based on word counts. The illustrative rates are 0.2, 0.6, 2 and 8 USD per million tokens. The example timeout has missing usage. Only Premium has complete coverage in the full synthetic example. No savings claim follows from that comparison.

## Optional paid evaluation

Configure both providers as described in [API.md](API.md). Use current rates for your exact models and account tier. Order the four rates as Economy input, Economy output, Premium input and Premium output in USD per million tokens. Replace the placeholders before use.

```sh
python experiment.py --paid-live --limit 1 --rates E_IN E_OUT P_IN P_OUT --out runs/pilot
```

This command sends the first bundled task to both providers. The explicit limit selects the first 1–18 tasks in CSV order. Each task makes up to two paid requests, each capped at 256 completion tokens. There is no dollar cap. The capture stops on HTTP 400, 401, 403, 404 or 429. An interrupted capture may still incur charges without producing a report. Check provider dashboards before repeating it.

## How to interpret results

1. Each provider sees the same prompt with an answer-only instruction in live mode. The server compares trimmed text against the answer key. The adaptive policy scores the submitted text, including the instruction.
2. Replay selects which recorded attempts a policy would have used, with no nominal budget limit. Live capture calls both providers even when a replay would have stopped at Economy. Each policy is a separate scenario.
3. Estimate each call as (input tokens × input rate + output tokens × output rate) / 1,000,000. Include rejected answers. Missing usage leaves known spend as a subtotal. Never rank incomplete estimates against complete ones.
4. Divide spend by successful tasks only when usage is complete and there is at least one pass. Mean latency sums selected call durations per task and averages across all tasks. Network conditions may change between capture and production.
5. Compare against actual provider invoices before reporting savings. Flat rates omit cache discounts, batch pricing, taxes and other adjustments. A known answer key simulates a perfect validator, so Cascade and Adaptive results are best cases. Run `python scoring.py` to see how a weak check changes the picture. Adaptive is experimental and not recommended. Results from this small sample cannot predict production accuracy.

For a pilot, agree on a minimum pass rate, collect a representative approved holdout set and validate grading independently before making a purchasing decision.
