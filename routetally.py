"""Budgeted two-tier routing. All amounts are integer microdollars."""
from dataclasses import dataclass
from collections.abc import Callable

POLICIES = ("adaptive", "economy", "premium", "cascade")


@dataclass(frozen=True)
class Model:
    cost: int
    generate: Callable[[str], str]

    def __post_init__(self):
        if type(self.cost) is not int or self.cost < 0:
            raise ValueError("Use a nonnegative fixed fee in microdollars")


@dataclass(frozen=True)
class Result:
    answer: str | None
    cost: int
    trace: tuple[str, ...]


def complexity(prompt):
    """Count words and explicit reasoning instructions."""
    tokens = prompt.lower().split()
    return len(tokens) + 10 * sum(t in {"compare", "then", "unless", "infer"}
                                   for t in tokens)


class Router:
    def __init__(self, economy: Model, premium: Model, threshold=20):
        self.models = {"economy": economy, "premium": premium}
        self.threshold = threshold
        self.cache = {}

    def route(self, prompt: str, accept: Callable[[str], bool], *,
              policy="adaptive", budget=10000, cache=False) -> Result:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Provide a nonempty prompt")
        if policy not in POLICIES or type(budget) is not int or budget < 0:
            raise ValueError("Invalid policy or budget")
        key = (policy, self.threshold, prompt)
        if cache and key in self.cache and accept(self.cache[key]):
            return Result(self.cache[key], 0, ("cache",))

        if policy == "adaptive":
            policy = "premium" if complexity(prompt) >= self.threshold else "cascade"
        order = ("economy", "premium") if policy == "cascade" else (policy,)
        spent, trace = 0, []
        for name in order:
            model = self.models[name]
            if spent + model.cost > budget:
                trace.append(name + ":budget")
                continue
            spent += model.cost
            try:
                answer = model.generate(prompt)
            except (TimeoutError, ConnectionError):
                trace.append(name + ":unavailable")
                continue
            if isinstance(answer, str) and answer.strip() and accept(answer):
                if cache:
                    self.cache[key] = answer
                return Result(answer, spent, tuple(trace + [name + ":pass"]))
            trace.append(name + ":reject")
        return Result(None, spent, tuple(trace))
