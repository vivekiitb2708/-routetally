# Task and setup files

**Experimental.** These formats may change until teams outside the project have tried them. This version checks the files. It cannot run them yet.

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
| `exact` | `expected` | it matches, ignoring spaces at each end |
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

A check cannot contain `expected`. In production it would not know the right answer, so it may not know it here.
