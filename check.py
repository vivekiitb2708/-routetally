"""Give a verdict from replies you already have. EXPERIMENTAL.

    python check.py FOLDER

The folder holds tasks.jsonl, setup.json and replies.jsonl. Nothing is sent anywhere.
Exit codes: 0 safe, 1 not safe, 2 invalid or missing input, 3 not enough evidence.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from engine import Reply, route, run, summarize
from formats import FormatError, load_replies, load_setup, load_tasks
from verdict import NOT_ENOUGH, NOT_SAFE, SAFE, decide, explain

EXIT = {SAFE: 0, NOT_SAFE: 1, NOT_ENOUGH: 3}


class Missing(Exception):
    pass


def saved(replies):
    """A call function that only looks up saved replies."""
    def call(request):
        r = replies.get((request.task_id, request.model, request.attempt))
        if r is None:
            raise Missing(request)
        return Reply(r.text, r.input_tokens, r.output_tokens, r.truncated, r.failed)
    return call


def find_missing(file, tasks, call):
    """Requests that a setup needs but the saved replies do not hold."""
    missing = {}
    for name in (file.current, file.candidate):
        for task in tasks:
            try:
                route(file, name, task.id, task.input, call)
            except Missing as exc:
                missing.setdefault(exc.args[0], name)
    return missing


def explain_missing(missing, total):
    counts = Counter((name, request.model) for request, name in missing.items())
    lines = ["NO VERDICT: some replies are missing."]
    for (name, model), n in counts.items():
        lines.append(f"  {name} needs at least {n} more replies from {model}, across {total} tasks.")
    first = ", ".join(r.task_id for r in list(missing)[:5])
    lines += [f"  First tasks affected: {first}.",
              "  Did these replies come from a live fallback? Then the later model was asked only when",
              "  an earlier reply was rejected. Those logs cannot show how it would have done on the",
              "  other tasks, so this tool does not guess. Ask it about every task it needs.",
              "  Do not just delete the affected tasks: that would leave an unfair sample."]
    return "\n".join(lines)


def table(results):
    rows = (("Tasks", "tasks"), ("Accepted", "accepted"), ("Actually right", "correct"),
            ("Wrong answers delivered", "wrong_delivered"), ("No answer", "no_answer"),
            ("Model calls", "calls"))
    width = max(22, *(len(name) + 2 for name in results))
    lines = [f"{'':<26}" + "".join(f"{name:>{width}}" for name in results)]
    for label, key in rows:
        lines.append(f"{label:<26}" + "".join(f"{r[key]:>{width}}" for r in results.values()))
    costs = ["unknown" if r["usd_per_correct"] is None else f"${r['usd_per_correct'] * 1000:.4f}"
             for r in results.values()]
    lines.append(f"{'Cost per 1,000 right':<26}" + "".join(f"{c:>{width}}" for c in costs))
    return "\n".join(lines)


def check_records(file, runs):
    """How each check in a setup did: what it accepted and rejected, right and wrong."""
    records = []
    for i, step in enumerate(file.setups[file.candidate].steps):
        if step.check is None:
            continue
        seen = [(r.task_id, r.outcomes[i]) for r in runs if len(r.outcomes) > i]
        counts = Counter(outcome for _, outcome in seen)
        records.append({"step": i + 1, "model": step.model, "check": step.check["type"],
                        **{k: counts[k] for k in ("right_accepted", "wrong_accepted",
                                                  "right_rejected", "wrong_rejected")},
                        "wrong_accepted_ids": [t for t, o in seen if o == "wrong_accepted"]})
    return records


def explain_checks(file, records):
    if not records:
        return f"{file.candidate} has no check, so every reply that is not empty is accepted."
    lines = [f"Checks in {file.candidate}:"]
    for r in records:
        accepted = r["right_accepted"] + r["wrong_accepted"]
        rejected = r["right_rejected"] + r["wrong_rejected"]
        lines.append(f"  Step {r['step']}, {r['model']}, {r['check']}: accepted {accepted}, of which "
                     f"{r['wrong_accepted']} were wrong. Rejected {rejected}, of which "
                     f"{r['right_rejected']} were right.")
        if r["wrong_accepted_ids"]:
            lines.append(f"    Wrong but accepted: {_ids(r['wrong_accepted_ids'])}")
    return "\n".join(lines)


def _ids(names):
    return ", ".join(names[:10]) + (f" and {len(names) - 10} more" if len(names) > 10 else "")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("folder", nargs="?", type=Path)
    for name in ("tasks", "setup", "replies"):
        parser.add_argument("--" + name, type=Path, help=f"use this {name} file")
    parser.add_argument("--json", type=Path, help="also save the figures, without any task or reply text")
    parser.add_argument("--missing", type=Path,
                        help="save the requests still needed. This file contains task text")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    paths = {}
    for name, default in (("tasks", "tasks.jsonl"), ("setup", "setup.json"), ("replies", "replies.jsonl")):
        paths[name] = getattr(args, name) or (args.folder and args.folder / default)
        if not paths[name]:
            parser.error(f"Give a folder or --{name}")
    for path in (args.json, args.missing):
        if path and path.exists():
            parser.error(f"{path} already exists. Choose a new name")
        if path and not path.parent.is_dir():
            parser.error(f"The folder {path.parent} does not exist")

    problems, tasks, file = [], None, None
    try:
        tasks = load_tasks(paths["tasks"])
    except FormatError as exc:
        problems.append(exc)
    try:
        file = load_setup(paths["setup"])
    except FormatError as exc:
        problems.append(exc)
    if not problems:
        try:
            replies = load_replies(paths["replies"], tasks, file.models)
        except FormatError as exc:
            problems.append(exc)
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        return 2

    call = saved(replies)
    missing = find_missing(file, tasks, call)
    if missing:
        print(explain_missing(missing, len(tasks)), file=sys.stderr)
        if args.missing:
            args.missing.write_text("".join(json.dumps(
                {"id": r.task_id, "model": r.model, "attempt": r.attempt, "input": r.input},
                ensure_ascii=False) + "\n" for r in missing), encoding="utf8")
            print(f"  Saved the requests still needed to {args.missing}.", file=sys.stderr)
        return 2

    runs = {name: run(file, name, tasks, call) for name in (file.current, file.candidate)}
    results = {name: summarize(r) for name, r in runs.items()}
    verdict = decide(file, tasks, *runs.values())
    checks = check_records(file, runs[file.candidate])
    print("\n\n".join((explain(verdict, file), explain_checks(file, checks), table(results))))
    if args.json:
        report = {"schema": 1, "verdict": verdict.__dict__, "current": file.current,
                  "candidate": file.candidate, "bar": file.bar, "margin": file.margin,
                  "looks": file.looks, "setups": results, "checks": checks}
        args.json.write_text(json.dumps(report, indent=2, default=str) + "\n", encoding="utf8")
    return EXIT[verdict.verdict]


if __name__ == "__main__":
    sys.exit(main())
