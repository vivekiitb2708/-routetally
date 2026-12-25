# Task and setup files

**Experimental.** These formats may change until teams outside the project have tried them. A command checks the files. Running them needs a few lines of Python for now ([see below](#run-a-setup)).

```sh
python formats.py --tasks examples/tasks.jsonl --setup examples/setup.json
```

The command reads files only and never calls a model. It lists up to 20 problems for each file, each with its line. Exit codes: 0 valid, 2 invalid.

## Rules for both files

- `schema` is required and must be 1.
- Unknown fields are errors, so a typo cannot be ignored silently.
- Never put an API key in a file. Use `api_key_env` to name an environment variable. Text that looks like a common key is refused and never repeated in the message. This is a safety net: it does not recognise every kind of key.

## Tasks

JSON Lines, UTF-8. The first line is `{"schema": 1}` and every later line is one task. See [tasks.jsonl](examples/tasks.jsonl).

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Unique name for the task |
| `input` | yes | Text sent to the model |
| `grade` | yes | How to tell whether an answer is right |
| `group` | no | Such as `billing`, to find weak areas |

| `grade.type` | Other fields | An answer will be right when |
|---|---|---|
| `exact` | `expected` | it matches, including capitals, ignoring spaces at each end |
| `text` | `expected` | it matches, also ignoring capitals and repeated spaces |
| `label` | `expected` | it is that label, ignoring capitals and spaces at each end |
| `number` | `expected`, optional `tolerance` | it is within the tolerance, 0 by default |
| `regex` | `pattern` | the whole answer matches the pattern |
| `json_fields` | `expected` (an object) | it is JSON containing those fields and values |

CSV also works for simple cases: columns `schema,id,input,expected` and optionally `group`. Every CSV task uses the `exact` grade. See [tasks.csv](examples/tasks.csv).

## Setup

One JSON file. See [setup.json](examples/setup.json). Its model names and prices are placeholders.

| Field | Required | Meaning |
|---|---|---|
| `current`, `candidate` | yes | Names of the two setups to compare |
| `models` | yes | Each has `base_url` and `model`, and optionally `api_key_env`, `usd_per_million` and `max_output_tokens` (default 1024) |
| `setups` | yes | Each has 1 to 4 `steps`, and optionally `on_exhausted` |
| `bar` | no | Share of answers that must be right. Default 0.90 |
| `margin` | no | How much worse the candidate may be. Default 0.03, meaning 3 points |
| `looks` | no | Times you plan to check the result, 1 or 2. Default 1. Decide before you start |
| `monthly_tasks` | no | Your volume, for projected cost |

Prices are text in quotes, in USD per million tokens. A missing price means unknown, not free. Write `"0"` for a free local model. A model that uses a key must have an `https://` address unless it runs on the same machine.

Each step has a `model` and may have:

- `check`: decides whether to accept the reply. Without one, any reply that is not empty is accepted.
- `on_reject` and `on_error`: `next` or `stop`. The default is `next`, or `stop` on the last step.

`on_exhausted` says what the user receives if every step fails: `no_answer` (default) or `last_answer`.

| `check.type` | Other fields | A reply will be accepted when |
|---|---|---|
| `label_set` | `values` | it is one of the labels |
| `number` | `min`, `max` or both | it is a number in that range |
| `regex` | `pattern` | the whole reply matches the pattern |
| `json_fields` | `required` (a list) | it is JSON containing those fields |

Labels ignore capitals and spaces at each end. A number must stand alone: `5 kg`, `1,000` and `about 5` are refused. JSON must be the whole reply, so a reply wrapped in a code fence is refused. In `json_fields`, extra fields are allowed and `true` is not the same as `1`. Patterns have no time limit, so avoid ones that can run for a very long time.

A check cannot contain `expected`. In production it would not know the right answer, so it may not know it here.

## Run a setup

`python engine.py` runs the example files with scripted replies. To use your own, write one function that returns a `Reply`:

```python
from engine import Reply, run, summarize
from formats import load_setup, load_tasks

file = load_setup("examples/setup.json")
tasks = load_tasks("examples/tasks.jsonl")

def call(request):
    # request has task_id, model, input and attempt. Replace ask_my_model with your code.
    text, tokens_in, tokens_out = ask_my_model(request.model, request.input)
    return Reply(text, tokens_in, tokens_out)

report = summarize(run(file, file.candidate, tasks, call))
print(report)
```

**If your function calls a paid model, you pay for it.** There is no spending limit, saving or resume yet, so return stored replies where you can. The function receives the task `id`, so do not put the right answer in it.

- Raise `TimeoutError` or `ConnectionError`, or return `Reply(failed=True)`, when a provider gives no reply. This is counted as `unavailable`, not as a wrong answer. Any other error stops the run.
- Set `truncated=True` if the reply was cut off. Cut-off and empty replies are `unusable` and follow `on_reject`.
- Leave token counts out if you do not know them. The cost is then unknown, and no cost per correct answer is shown.
- To compare two setups fairly, return the same stored reply when both ask the same model about the same task.

The report has no verdict yet. A difference on a small number of tasks may be chance.

| Result | Meaning |
|---|---|
| `accepted` | Tasks where a check accepted a reply |
| `correct` | Tasks where the user would receive a right answer |
| `wrong_delivered` | Tasks where the user would receive a wrong answer |
| `no_answer` | Tasks where the user would receive nothing |
| `wrong_accepted`, `right_accepted`, `right_rejected`, `wrong_rejected` | Each reply, by whether it was right and what the check decided |
