"""Decide whether a candidate setup is safe, not safe or not yet proven. EXPERIMENTAL.

Methods: Wilson interval for a pass rate, and Tango's score interval (Statistics in
Medicine, 1998) for the difference between two setups that answered the same tasks.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from math import sqrt
from statistics import NormalDist

from engine import TaskRun, summarize
from formats import SetupFile, Task

SAFE, NOT_SAFE, NOT_ENOUGH = "safe", "not safe", "not enough evidence"
MAX_TASKS = 1_000_000


def critical(looks=1):
    """95% intervals for one look. Two planned looks share the same 5% risk."""
    return NormalDist().inv_cdf(1 - 0.025 / looks)


def wilson(right, n, z):
    """Plausible range for the true pass rate."""
    share, scale = right / n, 1 + z * z / n
    middle = (share + z * z / (2 * n)) / scale
    half = z * sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / scale
    # Rounding can push an end past the observed share when it is 0 or 1.
    return min(share, max(0.0, middle - half)), max(share, min(1.0, middle + half))


def _score(won, lost, n, gap):
    """Tango's statistic for a true difference of `gap`."""
    b = -won - lost + (2 * n - won + lost) * gap
    c = -lost * gap * (1 - gap)
    q = (sqrt(max(b * b - 8 * n * c, 0)) - b) / (4 * n)
    variance = n * (2 * q + gap * (1 - gap))
    top = won - lost - n * gap
    if variance <= 0:
        return 0.0 if top == 0 else float("inf") if top > 0 else float("-inf")
    return top / sqrt(variance)


def difference(won, lost, n, z):
    """Plausible range for candidate minus current pass rate.

    `won` counts tasks only the candidate got right. `lost` counts tasks only the
    current setup got right.
    """
    def solve(low, high, target):
        for _ in range(60):
            middle = (low + high) / 2
            if _score(won, lost, n, middle) > target:
                low = middle
            else:
                high = middle
        return (low + high) / 2
    seen = (won - lost) / n
    return (-1.0 if seen <= -1 else solve(-1.0, seen, z),
            1.0 if seen >= 1 else solve(seen, 1.0, -z))


def _proves_safe(right, won, lost, n, bar, margin, z):
    return (wilson(right, n, z)[0] >= bar
            and difference(won, lost, n, z)[0] > -margin)


def _smallest(ready, start=1):
    """Smallest number of tasks for which ready(n) holds, or None if out of reach."""
    high = start
    while not ready(high):
        high *= 2
        if high > MAX_TASKS:
            return None
    low = 0
    while high - low > 1:
        middle = (low + high) // 2
        if ready(middle):
            high = middle
        else:
            low = middle
    return high


@lru_cache
def fewest_tasks(bar, margin, looks=1):
    """The floor: fewer tasks are never called safe.

    It is the number needed when both setups get every answer right. Without this floor, a
    lucky run of wins could be called safe with far fewer tasks.
    """
    z = critical(looks)
    return _smallest(lambda n: _proves_safe(n, 0, 0, n, bar, margin, z))


def tasks_needed(right, won, lost, n, bar, margin, looks=1):
    """Rough total for about an 80% chance of "safe", if the rates seen so far are true.

    Returns None when those rates would not be safe, or need over a million tasks.
    """
    if right / n <= bar or (won - lost) / n <= -margin:
        return None
    z = critical(looks) + NormalDist().inv_cdf(0.8)
    found = _smallest(lambda m: _proves_safe(right / n * m, won / n * m, lost / n * m, m,
                                             bar, margin, z))
    fewest = fewest_tasks(bar, margin, looks)
    return max(found, fewest) if found and fewest else None


@dataclass(frozen=True)
class Verdict:
    verdict: str
    tasks: int  # Tasks counted: different inputs where neither setup had an outage.
    current_right: int
    right: int
    won: int
    lost: int
    pass_range: tuple[float, float] | None
    difference_range: tuple[float, float] | None
    total_needed: int | None  # Rough. None if not applicable, or if more is unlikely to help.
    minimum: int | None
    outages: int
    repeats: int
    cost: str  # cheaper, not cheaper or unknown
    cost_change: float | None  # -0.4 means 40% less.
    groups: dict[str, tuple[int, int, int]]  # name: tasks, current right, candidate right


def judge(right, won, lost, n, bar, margin, looks=1, outages=()):
    """Apply the rule to plain counts.

    `outages` holds one (current, candidate) pair for each task an outage left without an
    answer: True or False if that setup answered, None if it did not. Each None is taken
    the hard way for "safe" and again for "not safe", so an outage can never decide.
    """
    z = critical(looks)
    total = n + len(outages)
    if total == 0:
        return NOT_ENOUGH

    def counts(current_guess, candidate_guess):
        pairs = [(current_guess if a is None else a, candidate_guess if b is None else b)
                 for a, b in outages]
        return (right + sum(b for _, b in pairs), won + sum(b and not a for a, b in pairs),
                lost + sum(a and not b for a, b in pairs))

    fewest = fewest_tasks(bar, margin, looks)
    if fewest and n >= fewest and _proves_safe(*counts(True, False), total, bar, margin, z):
        return SAFE
    best_right, best_won, best_lost = counts(False, True)
    if (wilson(best_right, total, z)[1] < bar
            or difference(best_won, best_lost, total, z)[1] < -margin):
        return NOT_SAFE
    return NOT_ENOUGH


def _known(run):
    """Right or wrong, or None if an outage is why the user got no answer."""
    if run.route.answer is None and any(a.decision == "unavailable" for a in run.route.attempts):
        return None
    return run.correct


def decide(file: SetupFile, tasks: Iterable[Task], current: Iterable[TaskRun],
           candidate: Iterable[TaskRun]) -> Verdict:
    """Compare two setups that ran exactly the same tasks in the same order."""
    tasks, current, candidate = list(tasks), list(current), list(candidate)
    ids = [t.id for t in tasks]
    if not ids or len(set(ids)) != len(ids) or any(
            [r.task_id for r in runs] != ids for runs in (current, candidate)):
        raise ValueError("Both setups must have run exactly these tasks, each once and in order")
    seen, pairs, outages, groups = set(), [], [], {}
    for task, a, b in zip(tasks, current, candidate):
        text = " ".join(task.input.split())
        if text in seen:  # A repeat is not new evidence.
            continue
        seen.add(text)
        pair = (_known(a), _known(b))
        if None in pair:
            outages.append(pair)
            continue
        pairs.append(pair)
        n, x, y = groups.get(task.group or "(no group)", (0, 0, 0))
        groups[task.group or "(no group)"] = (n + 1, x + pair[0], y + pair[1])
    n, right = len(pairs), sum(b for _, b in pairs)
    won, lost = sum(b and not a for a, b in pairs), sum(a and not b for a, b in pairs)
    result = judge(right, won, lost, n, file.bar, file.margin, file.looks, outages)
    z = critical(file.looks)

    old, new = summarize(current), summarize(candidate)
    cost, change = "unknown", None
    if not old["calls_with_unknown_cost"] and not new["calls_with_unknown_cost"]:
        cost = "cheaper" if new["known_usd"] < old["known_usd"] else "not cheaper"
        if old["known_usd"]:
            change = float(new["known_usd"] / old["known_usd"] - 1)
    return Verdict(
        result, n, sum(a for a, _ in pairs), right, won, lost,
        wilson(right, n, z) if n else None, difference(won, lost, n, z) if n else None,
        tasks_needed(right, won, lost, n, file.bar, file.margin, file.looks)
        if n and result == NOT_ENOUGH else None,
        fewest_tasks(file.bar, file.margin, file.looks),
        len(outages), len(tasks) - len(seen), cost, change, groups)


def _about(n):
    """Two significant figures, rounded up, because the estimate is rough."""
    step = 10 ** max(len(str(n)) - 2, 0)
    return f"{-(-n // step) * step:,}"


def explain(v: Verdict, file: SetupFile) -> str:
    """The verdict in plain words."""
    points = file.margin * 100
    saving = {"cheaper": "", "not cheaper": ", no saving", "unknown": ", saving unknown"}[v.cost]
    lines = [f"VERDICT: {v.verdict.upper()}{saving if v.verdict == SAFE else ''}",
             f"  Candidate: {file.candidate}. Current: {file.current}."]
    if v.tasks:
        low, high = v.pass_range
        worse, better = v.difference_range
        lines += [
            f"  Right answers: {v.right} of {v.tasks}, against {v.current_right} now.",
            f"  True pass rate is plausibly {low:.1%} to {high:.1%}. The bar is {file.bar:.1%}.",
            f"  Difference is plausibly {worse * 100:+.1f} to {better * 100:+.1f} points. "
            f"The limit is {-points:+g}.",
            f"  Only the candidate was right on {v.won}. Only the current setup was right on {v.lost}."]
    if v.verdict == NOT_ENOUGH:
        if v.minimum and v.tasks < v.minimum:
            lines.append(f"  These settings need at least {v.minimum} different tasks, whatever "
                         "the result.")
        if v.total_needed is None:
            lines.append("  At the rates seen here, more tasks are unlikely to make this safe.")
        elif v.total_needed > v.tasks:
            more = v.total_needed - v.tasks
            lines.append(f"  Rough guide: about {_about(more)} more tasks would have been needed"
                         + (f", {_about(v.total_needed)} in total."
                            if _about(more) != _about(v.total_needed) else "."))
            lines.append("  You planned one look, so do not add tasks to this result. Run a new test "
                         "with fresh tasks." if file.looks == 1 else
                         "  If this was your first look, you may add fresh tasks once and look again.")
        else:
            lines.append("  The outages left this open. Run those tasks again.")
    if v.outages:
        lines.append(f"  {v.outages} tasks had no answer because of an outage. They are left out of "
                     "the figures above and can only make the verdict less certain.")
    if v.repeats:
        lines.append(f"  {v.repeats} tasks repeated an earlier input and were not counted.")
    change = "" if v.cost_change is None else f" ({v.cost_change:+.1%})"
    lines.append(f"  Cost: {v.cost}{change}.")
    weak = sorted((y - x, name, n, x, y) for name, (n, x, y) in v.groups.items() if y < x)[:5]
    if weak:
        lines.append("  Groups where the candidate did worse (too small to judge alone): " + "; ".join(
            f"{name} {y} of {n}, against {x}" for _, name, n, x, y in weak) + ".")
    lines.append("  This covers these tasks, models and settings only.")
    return "\n".join(lines)


EXAMPLES = (("Good", 300, 286, 5, 4), ("Bad", 300, 255, 3, 33), ("Borderline", 300, 280, 4, 9),
            ("Undersized", 50, 47, 1, 2), ("18-task demo", 18, 17, 0, 0))

if __name__ == "__main__":
    print("SYNTHETIC counts. Bar 90%, margin 3 points, one look.\n")
    print(f"{'':<14}{'tasks':>6}{'right':>7}{'pass rate':>18}{'difference':>18}  verdict")
    for label, n, right, won, lost in EXAMPLES:
        (a, b), (c, d) = wilson(right, n, critical()), difference(won, lost, n, critical())
        need = tasks_needed(right, won, lost, n, 0.9, 0.03)
        result = judge(right, won, lost, n, 0.9, 0.03)
        hint = f" (about {_about(need)} needed)" if result == NOT_ENOUGH and need else ""
        print(f"{label:<14}{n:>6}{right:>7}{f'{a:.1%} to {b:.1%}':>18}"
              f"{f'{c * 100:+.1f} to {d * 100:+.1f}':>18}  {result}{hint}")
