# RouteTally: see a full result in 15 minutes

**Everything in this guide uses made-up data.** The support tickets, model answers, token counts and prices were invented to show how the tool works. They say nothing about any real model.

You need Python 3.10 or newer. There is nothing else to install, no account and no API key. The tool calls no model and sends nothing anywhere. Only the download uses the internet.

## The situation in the sample

A support team sorts 300 tickets into billing, shipping or other. It has two setups:

- **Now:** a strong, expensive model answers everything.
- **Proposed:** a cheap model answers first. A check looks at each reply. If the check rejects it, the strong model answers instead.

The question is whether the proposed setup is really as good.

## 1. Get the trial version (about 3 minutes)

Every trial team uses the same fixed version, so results can be compared.

```sh
git clone https://github.com/vivekiitb2708/-routetally routetally-trial
cd routetally-trial
git checkout f440e266e8eb37d3e7db3941e912f2e00c80d6b5
```

Git may mention a "detached HEAD". That is expected.

**No Git?** Download [this ZIP](https://github.com/vivekiitb2708/-routetally/archive/f440e266e8eb37d3e7db3941e912f2e00c80d6b5.zip) and unzip it. Open the folder that contains `README.md`, which may be one level down. On Windows, right-click inside it and choose "Open in Terminal".

On a Mac or Linux, type `python3` wherever this guide says `python`. On Windows, use `py` if `python` is not found.

## 2. Make the sample data (about 1 minute)

```sh
python make_demo.py runs/samples
```

This writes three made-up projects: `good`, `bad` and `undersized`.

## 3. Look at the bad one first (about 4 minutes)

```sh
python check.py runs/samples/bad
```

The main lines, from **made-up data**:

```text
VERDICT: NOT SAFE
  Right answers: 255 of 300, against 285 now.
  Cost: cheaper (-72.7%).
  Step 1, cheap, label_set: accepted 233, of which 33 were wrong. Rejected 67, of which 0 were right.
```

In plain words:

- The new setup costs 73% less, but gets 30 fewer tickets right.
- The check accepted 233 replies from the cheap model, and 33 of those were wrong. Nobody would have been told.
- Ticket `t-002` shows how. The customer says "I am still waiting for order 1001". The right label is shipping. The cheap model said "other". That is an allowed label, so the check let it through.

A cost report alone would have called this setup a success.

## 4. Compare the good one (about 2 minutes)

```sh
python check.py runs/samples/good
```

Also **made-up data**: `VERDICT: SAFE`, with 286 right against 285 now, at 63% lower cost. Here the check let only 4 wrong answers through.

"Safe" has a narrow meaning: on these tasks, at least 90% are right and the new setup is no more than 3 points worse, allowing for chance. You can change both limits.

## 5. See what happens with too little data (about 2 minutes)

```sh
python check.py runs/samples/undersized
```

Still **made-up data**: 47 of 50 right, against 48 now. That looks fine, but the verdict is `NOT ENOUGH EVIDENCE`. With 50 tasks, a difference like this could be luck. The tool says so instead of guessing.

## That's the whole tool

You have now seen all three verdicts. Please tell us which line, if any, you had to read twice.

## If you want to try your own data

Nothing here is needed for the first 15 minutes. You would prepare three files:

| File | What it holds |
|---|---|
| `tasks` | Your real inputs, each with its right answer |
| `replies` | What each model answered. The strong model must have answered **every** task, not only the ones it was asked to rescue |
| `setup.json` | The two setups, your check and your prices |

`FORMATS.md` in the download explains each one. Tasks and replies can be spreadsheets saved as CSV. We can help you on a call.

Your data stays on your machine. Please do not send us your tasks or replies.

## If something goes wrong

| You see | Do this |
|---|---|
| `python` is not found, or Windows opens the Store | Try `py` on Windows or `python3` on Mac and Linux. Otherwise install Python from python.org |
| An error mentioning `str \| None` or `dataclass` | Your Python is older than 3.10. Check with `python --version` |
| `already exists. Choose a new folder` | The sample data is already there. Go to the next step |
| Anything else | Send us the message exactly as shown. That is useful feedback |

To remove everything, delete the folder.
