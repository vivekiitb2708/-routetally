"""Run a setup of one to four steps over tasks, then grade it. EXPERIMENTAL.

You supply the function that returns model replies. This module makes no network call.
"""
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from decimal import Decimal

from formats import SetupFile, Task
from rules import accept, is_right

OUTCOMES = ("wrong_accepted", "right_accepted", "right_rejected", "wrong_rejected",
            "unusable", "unavailable")


@dataclass(frozen=True)
class Request:
    task_id: str
    model: str  # The name used in the setup file.
    input: str
    attempt: int  # 1 for the first call to this model in this task, then 2, and so on.


@dataclass(frozen=True)
class Reply:
    text: str = ""
    input_tokens: int | None = None  # None means unknown, not zero.
    output_tokens: int | None = None
    truncated: bool = False
    failed: bool = False  # The provider gave no reply. This is not a wrong answer.


@dataclass(frozen=True)
class Attempt:
    model: str
    decision: str  # accepted, rejected, unusable or unavailable
    text: str
    usd: Decimal | None


@dataclass(frozen=True)
class Route:
    attempts: tuple[Attempt, ...]
    accepted: bool
    answer: str | None  # What the user would receive.


@dataclass(frozen=True)
class TaskRun:
    task_id: str
    group: str | None
    route: Route
    outcomes: tuple[str, ...]  # One of OUTCOMES for each attempt.
    correct: bool


def _cost(model, reply):
    if model.input_price is None:
        return None
    if model.input_price == model.output_price == 0:
        return Decimal(0)
    counts = (reply.input_tokens, reply.output_tokens)
    if any(type(n) is not int or n < 0 for n in counts):
        return None
    return (counts[0] * model.input_price + counts[1] * model.output_price) / 1_000_000


def route(file: SetupFile, name: str, task_id: str, text: str,
          call: Callable[[Request], Reply]) -> Route:
    """Route one input. This function is never given the grade."""
    setup = file.setups[name]
    attempts, used, last = [], Counter(), None
    for step in setup.steps:
        used[step.model] += 1
        try:
            reply = call(Request(task_id, step.model, text, used[step.model]))
        except (TimeoutError, ConnectionError):
            reply = Reply(failed=True)
        if not isinstance(reply, Reply):
            raise TypeError("The call function must return a Reply")
        if reply.failed:
            decision, action = "unavailable", step.on_error
        elif reply.truncated or not isinstance(reply.text, str) or not reply.text.strip():
            decision, action = "unusable", step.on_reject
        elif accept(step.check, reply.text):
            decision, action = "accepted", "stop"
        else:
            decision, action, last = "rejected", step.on_reject, reply.text
        attempts.append(Attempt(step.model, decision, reply.text,
                                _cost(file.models[step.model], reply)))
        if decision == "accepted":
            return Route(tuple(attempts), True, reply.text)
        if action == "stop":
            break
    return Route(tuple(attempts), False, last if setup.on_exhausted == "last_answer" else None)


def run(file: SetupFile, name: str, tasks: Iterable[Task],
        call: Callable[[Request], Reply]) -> list[TaskRun]:
    """Route every task first. Only then grade the recorded replies."""
    tasks = list(tasks)
    routes = [route(file, name, t.id, t.input, call) for t in tasks]
    runs = []
    for task, routed in zip(tasks, routes, strict=True):
        outcomes = tuple(
            a.decision if a.decision in ("unusable", "unavailable")
            else ("right_" if is_right(task.grade, a.text) else "wrong_") + a.decision
            for a in routed.attempts)
        correct = routed.answer is not None and is_right(task.grade, routed.answer)
        runs.append(TaskRun(task.id, task.group, routed, outcomes, correct))
    return runs


def summarize(runs: Iterable[TaskRun]) -> dict:
    """Totals for one setup. Filter `runs` by group first to find weak areas."""
    runs = list(runs)
    costs = [a.usd for r in runs for a in r.route.attempts]
    unknown = costs.count(None)
    usd = sum((c for c in costs if c is not None), Decimal(0))
    correct = sum(r.correct for r in runs)
    counts = Counter(o for r in runs for o in r.outcomes)
    return dict(tasks=len(runs), accepted=sum(r.route.accepted for r in runs), correct=correct,
                wrong_delivered=sum(r.route.answer is not None and not r.correct for r in runs),
                no_answer=sum(r.route.answer is None for r in runs),
                calls=len(costs), known_usd=usd, calls_with_unknown_cost=unknown,
                usd_per_correct=usd / correct if correct and not unknown else None,
                **{name: counts[name] for name in OUTCOMES})


def demo():
    """Run the example files with scripted replies and invented token counts."""
    from pathlib import Path

    from formats import load_setup, load_tasks

    folder = Path(__file__).parent / "examples"
    file, tasks = load_setup(folder / "setup.json"), load_tasks(folder / "tasks.jsonl")
    replies = {"cheap": {"t-001": "shipping", "t-002": "shipping", "t-003": "Maybe other?"},
               "strong": {"t-001": "billing", "t-002": "shipping", "t-003": "other"}}

    def scripted(request):
        return Reply(replies[request.model][request.task_id], input_tokens=40, output_tokens=2)

    return {name: summarize(run(file, name, tasks, scripted))
            for name in (file.current, file.candidate)}


if __name__ == "__main__":
    results = demo()
    print("SYNTHETIC: 3 example tasks, scripted replies, placeholder prices. Not a verdict.\n")
    print(f"{'':<26}" + "".join(f"{name:>20}" for name in results))
    for key in next(iter(results.values())):
        values = [r[key] for r in results.values()]
        shown = [format(v, ".6f") if isinstance(v, Decimal) else "unknown" if v is None else v
                 for v in values]
        print(f"{key.replace('_', ' '):<26}" + "".join(f"{v:>20}" for v in shown))
