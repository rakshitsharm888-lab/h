# Click Task Factory

Innodata AI Hackathon, **Track 1: Coding Task Factory**. An automated pipeline that reads a clone of
[`pallets/click`](https://github.com/pallets/click) and emits validated **Harbor 0.25** feature-development tasks.

Base commit: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (release `8.5.1`).

## Quick start

Needs Python 3.11+, Git, a running Docker daemon.

```bash
pip install "harbor==0.25.*"
git clone https://github.com/pallets/click

# generate 5 tasks and run every gate, including Harbor nop/oracle (about 7 min on 2 CPUs)
python -m factory run --repo ./click --commit 8.5.1 --out out

# only re-check the shipped samples
python -m factory validate sample_tasks
```

## Live generation (needs your own API key)

```bash
export ANTHROPIC_API_KEY=...      # or OPENAI_API_KEY with --provider openai
export FACTORY_MODEL=<model id>
python -m factory run --repo ./click --provider anthropic --count 5 --repairs 3 --out out-live
```

Accepted and rejected proposals go through identical gates. Every parsed proposal is saved in
`out-live/recorded_candidates/` for audit. `FACTORY_API_BASE` points to a compatible gateway.

> **Status:** the live adapter is tested against a local stub server only. It has not been run
> against a real model API. The default `replay` provider needs no key and replays the five recorded
> proposals in `candidates/`.

## Sample tasks

| Task | Axis | Feature tests | Regression tests |
|---|---|---|---|
| `option-relations` | parameter validation | 19 | 2434 |
| `duration-type` | type conversion | 39 | 2434 |
| `help-panels` | help rendering | 13 | 2434 |
| `command-aliases` | command dispatch | 19 | 2434 |
| `default-from` | value resolution | 24 | 2434 |

## Layout

```
factory/        pipeline (standard library only) and runtime files copied into tasks
candidates/     recorded proposals used by the replay provider
sample_tasks/   five Harbor task packages
evidence/       rejection logs, run logs, Harbor rewards, adversarial checks
docs/           technical explanation, validation report, demo video, solution deck
tests/          unit tests of the factory (python -m pytest -q tests)
```

The `validate` GitHub Actions workflow runs the unit tests, the Harbor matrix and a full regeneration on the
official `python:3.12-slim` image.

See [docs/TECHNICAL.md](docs/TECHNICAL.md) and [docs/VALIDATION.md](docs/VALIDATION.md).

`sample_tasks/` and `candidates/` contain patches against click (BSD-3-Clause, see `THIRD_PARTY.md`).
