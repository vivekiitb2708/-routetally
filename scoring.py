"""Score a routing policy with the routing check and the grader kept apart.

The routing check decides whether to retry. In production it cannot see the right
answer. The grader knows the right answer and runs only after routing has ended.
"""
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from routetally import Model, Result, Router

COUNTS = ("wrong_accepted", "right_accepted", "right_rejected", "wrong_rejected",
          "unusable", "unavailable")


@dataclass(frozen=True)
class Scored:
    result: Result
    outcomes: tuple[tuple[str, str], ...]  # (tier, one of COUNTS) for each paid attempt
    correct: bool


def score(economy: Model, premium: Model, prompt: str, check: Callable[[str], bool],
          grade: Callable[[str], bool], **options) -> Scored:
    """Route one prompt using only `check`, then grade every recorded answer.

    `options` are passed to Router.route, for example policy and budget. Caching is
    refused because a cached answer is not a new attempt.
    """
    if options.get("cache"):
        raise ValueError("Scoring does not support cached answers")
    answers = []

    def record(model):
        def generate(text):
            answers.append(None)  # Stays None if the provider call fails.
            answers[-1] = model.generate(text)
            return answers[-1]
        return Model(model.cost, generate)

    result = Router(record(economy), record(premium)).route(prompt, check, **options)

    attempts = [t.split(":") for t in result.trace if not t.endswith(":budget")]
    outcomes = []
    for (tier, decision), answer in zip(attempts, answers, strict=True):
        if decision == "unavailable":
            outcome = decision
        elif not isinstance(answer, str) or not answer.strip():
            outcome = "unusable"
        else:
            outcome = ("right" if grade(answer) else "wrong") + (
                "_accepted" if decision == "pass" else "_rejected")
        outcomes.append((tier, outcome))
    correct = bool(outcomes) and outcomes[-1][1] == "right_accepted"
    return Scored(result, tuple(outcomes), correct)


def summarize(scored):
    """Count reported passes and correct answers separately, never as one number."""
    scored = list(scored)
    counts = Counter(outcome for s in scored for _, outcome in s.outcomes)
    return dict(tasks=len(scored),
                reported_passes=sum(s.result.answer is not None for s in scored),
                correct=sum(s.correct for s in scored),
                micro_usd=sum(s.result.cost for s in scored),
                **{name: counts[name] for name in COUNTS})


def demo(accept_everything, policy="cascade"):
    """Replay the 18 scripted tasks. Synthetic answers and illustrative fees."""
    from service import CASES

    def scripted(tier, cost):
        def generate(prompt):
            if CASES[prompt][tier] == "!timeout":
                raise TimeoutError
            return CASES[prompt][tier]
        return Model(cost, generate)

    rows = []
    for prompt, case in CASES.items():
        grade = case["expected"].__eq__
        check = (lambda answer: True) if accept_everything else grade
        rows.append(score(scripted("economy", 500), scripted("premium", 3000),
                          prompt, check, grade, policy=policy))
    return summarize(rows)


if __name__ == "__main__":
    print("SYNTHETIC: 18 scripted tasks, cascade policy, illustrative fees")
    for label, weak in (("Perfect check (sees the answer key)", False),
                        ("Weak check (accepts everything)", True)):
        print("\n" + label)
        for name, value in demo(weak).items():
            print(f"  {name.replace('_', ' '):<16}{value:>6}")
