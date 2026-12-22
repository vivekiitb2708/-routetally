"""Paired evaluations with optional paid capture and offline repricing."""
import argparse
import csv
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from html import escape
from pathlib import Path

from routetally import POLICIES, Model, Router
from service import CASES, PROVIDERS, evaluate

TIERS = tuple(PROVIDERS)
SUFFIX = "\nReturn only the answer without explanation."


def charge(attempt, rates):
    """USD per million tokens. Missing usage is unknown, including failures."""
    counts = [attempt.get(k) for k in ("prompt_tokens", "completion_tokens")]
    if any(type(n) is not int or n < 0 for n in counts):
        return None
    return sum(n * rate for n, rate in zip(counts, rates, strict=True)) / 1_000_000


def parse_rates(values):
    rates = [Decimal(v) for v in values]
    if len(rates) != 4 or any(not v.is_finite() or v < 0 or v > 1000000 for v in rates):
        raise ValueError("Supply four finite nonnegative rates up to 1M USD/M tokens")
    return dict(zip(TIERS, (rates[:2], rates[2:])))


def capture(limit, live):
    if live:
        for _, _, prefix in PROVIDERS.values():
            for suffix in ("_MODEL", "_API_KEY"):
                if not os.getenv(prefix + suffix, "").strip():
                    raise ValueError("Missing " + prefix + suffix)
    rows = []
    for prompt, case in list(CASES.items())[:limit]:
        text = prompt + SUFFIX if live else prompt
        row = {"prompt": text}
        for tier in TIERS:
            payload = dict(mode="live" if live else "demo", prompt=text,
                           policy=tier, expected=case["expected"])
            result = evaluate(payload, live)
            attempt = result["attempts"][0]
            attempt["outcome"] = result["trace"][0].split(":")[1]
            if not live:
                attempt.pop("elapsed_ms")
                attempt["model"] = "scripted-" + tier
                if attempt["outcome"] != "unavailable":
                    # Artificial token counts for arithmetic tests only.
                    attempt.update(prompt_tokens=len(prompt.split()) + 8,
                                   completion_tokens=len(case[tier].split()) + 1)
            row[tier] = attempt
            if live and attempt.get("http_status") in (400, 401, 403, 404, 429):
                raise RuntimeError(f"Stopped capture at {tier}: HTTP {attempt['http_status']}. "
                                   "Earlier calls may have incurred charges.")
        rows.append(row)
    return dict(source="live" if live else "synthetic", tasks=rows,
                captured_at=datetime.now(timezone.utc).isoformat() if live else None)


def compare(run, rates):
    if run["source"] not in ("live", "synthetic") or not run["tasks"]:
        raise ValueError("Expected a nonempty capture")
    for policy in POLICIES:
        selected, durations = [], []
        passes = 0
        for row in run["tasks"]:
            used = []

            def adapter(tier):
                def call(_):
                    attempt = row[tier]
                    used.append(attempt)
                    selected.append(charge(attempt, rates[tier]))
                    if attempt["outcome"] == "unavailable":
                        raise ConnectionError
                    return {"pass": "yes", "reject": "no"}[attempt["outcome"]]
                return Model(0, call)

            router = Router(*(adapter(t) for t in TIERS))
            result = router.route(row["prompt"], "yes".__eq__, policy=policy)
            passes += int(result.answer is not None)
            if all("elapsed_ms" in a for a in used):
                durations.append(sum(a["elapsed_ms"] for a in used))
        missing = selected.count(None)
        subtotal = sum((v for v in selected if v is not None), Decimal(0))
        yield dict(policy=policy, tasks=len(run["tasks"]), passes=passes,
                   calls=len(selected), unknown_calls=missing,
                   known_usd=format(subtotal, "f"),
                   usd_per_pass=format(subtotal / passes, ".10f") if passes and not missing else None,
                   mean_ms=round(sum(durations) / len(durations), 2)
                   if len(durations) == len(run["tasks"]) else None)


def export(folder, run, rates):
    rows = list(compare(run, rates))
    with (folder / "summary.csv").open("w", newline="", encoding="utf8") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (folder / "rates.json").write_text(json.dumps(rates, default=str, indent=2))
    costs = [charge(row[t], rates[t]) for row in run["tasks"] for t in TIERS]
    total = sum((v for v in costs if v is not None), Decimal(0))
    header = "".join(f"<th>{key.replace('_', ' ')}</th>" for key in rows[0])
    body = ""
    for row in rows:
        cells = "".join(f"<td>{escape(str(v)) if v is not None else '—'}</td>"
                        for v in row.values())
        body += f"<tr>{cells}</tr>"
    pricing = " · ".join(f"{t} {i} / {o}" for t, (i, o) in rates.items())
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RouteTally | Paired evaluation</title>
<style>body{{max-width:1060px;margin:6% auto;padding:20px;font:16px/1.6 system-ui;color:#173337}}
small{{color:#007454;font-weight:bold}}div{{overflow:auto}}table{{width:100%;border-collapse:collapse}}
th,td{{text-align:right;padding:12px;border-bottom:1px solid #b7cdca;white-space:nowrap}}
th:first-child,td:first-child{{text-align:left}}th{{background:#daf5eb}}</style>
<small>ROUTETALLY / {run['source'].upper()} CAPTURE</small><h1>Cost per accepted answer</h1>
<p>USD per million tokens, input / output · {escape(pricing)}</p>
<p>Full capture · {len(costs)} attempts · USD {total:f} known · {costs.count(None)} unpriced.
The policy rows below are alternative replays. Do not add them together.</p>
<div><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>
<p>Known USD excludes attempts with missing usage. A dash indicates incomplete data or zero passes.
Rates estimate spend. They do not establish billed charges.</p>
<p>Each policy reuses the same paired outcomes. Mean latency sums the selected calls per task.
The synthetic example uses invented counts and prices.</p></html>"""
    (folder / "report.html").write_text(page, encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--paid-live", action="store_true")
    source.add_argument("--replay", type=Path)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--rates", nargs=4, metavar=("E_IN", "E_OUT", "P_IN", "P_OUT"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if (args.paid_live or args.replay) and not args.rates:
        parser.error("Explicit --rates required")
    if args.paid_live and args.limit is None:
        parser.error("Set --limit explicitly. Two paid requests per task.")
    if args.limit is not None and (args.replay or not 1 <= args.limit <= len(CASES)):
        parser.error("Use --limit 1 through 18 only for new captures")
    rates = parse_rates(args.rates or ["0.2", "0.6", "2", "8"])
    args.out.mkdir(parents=True, exist_ok=False)
    run = (json.loads(args.replay.read_text(encoding="utf8")) if args.replay else
           capture(args.limit or len(CASES), args.paid_live))
    (args.out / "capture.json").write_text(json.dumps(run, indent=2), encoding="utf8")
    export(args.out, run, rates)
    print((args.out / "summary.csv").read_text())


if __name__ == "__main__":
    main()
