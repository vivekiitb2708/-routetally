# Changelog

## Unreleased

### Added

- `scoring.py` counts reported passes and correct answers separately, and records right and wrong answers that the routing check accepted or rejected.
- `formats.py` loads and checks task and setup files and reports every problem with its line number. The formats are experimental.
- `engine.py` runs a setup of one to four steps with built-in checks, then grades the replies. It makes no network calls: you supply the function that returns replies. Experimental.
- `verdict.py` compares two setups on the same tasks and answers safe, not safe or not enough evidence, with a rough guide to how many tasks are needed. Experimental.
- `check.py` gives that verdict in one command from replies you already have, reports each check's mistakes, and refuses to guess when replies are missing. `make_demo.py` writes synthetic sample projects. Experimental.

### Corrected

- Earlier versions said "Cascade wins at a 90% target". That claim is withdrawn. The retry check was the answer key, which no production system has, and 18 tasks are too few to confirm a 90% pass rate.
- The published v0.3 figures have not changed. They are now labelled as best cases that assume a perfect check.

### Changed

- The playground and benchmark pages open on Cascade instead of Adaptive.
- The Adaptive policy is experimental and no longer recommended. It is still available, and still the default in `Router.route` and the local API so that existing code keeps working.

### Deprecated

- The JavaScript copy of the router in `docs/app.js`. It will be removed in the next major version.

## 0.3

- Paired model capture, token pricing, offline replay and exportable reports.

## 0.2

- Local evaluation API, optional provider adapters, playground and budget sweep.

## 0.1

- Budgeted routing, offline benchmark and cost lab.
