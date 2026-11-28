# Technical explanation

## Design
```
analyze -> green baseline -> [for each capability axis]
  propose (replay | live LLM) -> static gates -> nop gate -> oracle gate (3x)
  -> mutation gate -> package -> harbor nop + oracle -> accept
                 ^------ failure text returned to a live LLM (max N repairs)
```
The model only **proposes**. Acceptance is decided by deterministic code.

## Gates
| Gate | Rule |
|---|---|
| patch | exact find/replace blocks, each matching once; only `src/click/*.py`; result parses |
| novelty | new public names (AST diff) are not already defined at the base commit or `origin/main`; rejected if half or more clash |
| test hygiene | at least 6 test functions; no network, subprocess, time or random imports; no private API |
| instruction | 120+ words; every new public name present; no bug-fix wording; no 3 consecutive solution lines |
| message contract | new error text that `assert` checks, and `pytest.raises(match=)` text, must be promised by the instruction |
| diversity | one task per axis; instruction 5-gram Jaccard <= 0.20; new-API overlap <= 0.30 |
| nop | tests collect on the untouched repo and **every** one fails |
| oracle | all feature and all regression tests pass, 3 repeated runs |
| mutation | AST mutants on the lines the patch added; at least 80% must be detected |
| Harbor | `-a nop` gives 0.0 and `-a oracle` gives 1.0 |

## Task variation strategy
The planner walks a list of **capability axes** (`factory/providers.py: AXES`), each tied to a different
part of click, with at most one accepted task per axis. Three further axes (shell completion, terminal
interaction, test harness) are available to the live provider. A live model is also told which titles were
already accepted. The similarity checks catch rewording and shared API; behavioural difference rests mainly
on the axis rule plus human review.

## Grading
`pass_to_pass.json` holds tests that passed in all baseline runs inside the task image.
Any of them not passing gives 0.0; otherwise reward = passing share of `fail_to_pass.json`.
Before grading, `test.sh` restores `tests/` from the base commit, removes untracked files there and
injected root `conftest.py` / pytest config, and runs with its own `pytest.ini`. A reward is always written.

## Core assumptions
- Target is click at a commit whose suite is green; the pipeline stops otherwise.
- The image can reach GitHub and a Python package index at **build** time. Gate test runs use `--network none`.
- Adapting to another repository needs a new Dockerfile template, axes, patch scope and surface analyzer.

## Reused components
Harbor 0.25.0 (task runner), pytest 8.4.2, Docker, Git. The factory itself uses only the Python
standard library. The mutation engine, grader and gates were written for this project.

## Models and tools (declaration)
- Factory code, gates, documentation, video and the five recorded candidates were written by
  **Anthropic Claude** in an interactive Claude coding session (configured model id `claude-sonnet-5-5`;
  the serving model can differ).
- The shipped samples come from the `replay` provider. No model is called during replay.
- The `anthropic` / `openai` providers use whatever `FACTORY_MODEL` names.

## Known limits
- Live generation is untested against a real model, so no acceptance rate or cost is claimed.
- Replay yields at most the five recorded tasks. Continuous production of new tasks needs a live model.
- The novelty check is name-based. A same behaviour under another name upstream would not be detected;
  open pull requests and third-party plugins are not searched.
- Gates cannot prove an instruction is complete. No independent solver was run against the instructions.
- The verifier shares the agent's container. An agent that alters installed packages or the Python
  interpreter is outside the anti-tampering measures.
