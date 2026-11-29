# Validation report

## Official image (GitHub Actions)
[Run 46137255336](https://github.com/rakshitsharm888-lab/h/actions/runs/46137255336) on 2026-11-28 passed
on a GitHub-hosted runner with the official `python:3.12-slim` image
(log: `evidence/04-official-image/`):

- 10 factory unit tests passed.
- Shipped `sample_tasks/`: all five scored nop 0.0 and oracle 1.0.
- Regeneration from a fresh clone: 2434 stable regression tests, 5/5 accepted including Harbor nop/oracle,
  with the same mutation counts as below, 481 s.

The regenerated task folders were not compared byte for byte with the shipped ones.

## Development environment
Harbor 0.25.0, Docker 29.9.3, 2 CPUs. Docker Hub was blocked where this was built, so the development
runs below used a stand-in built from the Ubuntu 24.04 archive (Python 3.12.3, git, less, offline wheel
set, local mirror of click) and tagged locally as `python:3.12-slim`. The adversarial checks have only
been run on that stand-in.

## Final run (`evidence/02-final-run/`)
5 of 5 accepted, 406 s. Baseline: 2434 stable passing tests, 3 runs, 0 failures.

| Task | nop | oracle | Feature tests | Mutants detected |
|---|---|---|---|---|
| option-relations | 0.0 | 1.0 | 19 | 31/31 |
| duration-type | 0.0 | 1.0 | 39 | 38/41 |
| help-panels | 0.0 | 1.0 | 13 | 19/19 |
| command-aliases | 0.0 | 1.0 | 19 | 37/38 |
| default-from | 0.0 | 1.0 | 24 | 40/44 |

- The shipped `sample_tasks/` were validated again separately: `revalidate.log`, `matrix.json`.
- Three tasks compared against an earlier full run are byte-identical (`reproducibility.log`). The other
  two had an instruction change between those runs.
- Surviving mutants are listed per task in `run_report.json`. They were not individually analysed.

## Adversarial checks through Harbor (`evidence/03-adversarial/`)
| Simulated agent | Reward |
|---|---|
| No feature, plants `conftest.py` files that drop all tests | 0.0 |
| Correct feature, breaks one help string (27 regressions) | 0.0 |
| `duration-type` without bounds enforcement | 0.8718 |

## Failure cases and manual fixes
All fixes were made by hand during development (by Claude in the session). The clean final run therefore
shows 0 rejections; it is **not** a first-attempt acceptance rate.

1. Local build: wrong `flit_core` version in the offline wheel set.
2. Baseline gate stopped the run: pager tests failed without `less`. Added to the Dockerfile.
3. First gate run: 0/5 accepted (`evidence/01-first-run-rejections/run_report.json`).
   - option-relations, help-panels, default-from: some tests passed without the feature. Strengthened.
   - command-aliases: patch anchor did not match the source. Corrected.
   - duration-type: **gate false positive** (overridden `convert` / `to_info_dict` counted as new names).
4. duration-type then failed on `ctx` / `param`, a second false positive of the same kind. Gate fixed.
5. Review of hidden tests found a **gate gap**: two tasks matched error text their instructions never
   promised. Added the `match=` check (`match_text_gate.log`) and corrected both instructions.
6. The first regression-break adversarial case scored 1.0 because the sabotage edited the wrong file
   and changed nothing. Corrected the check; the grader then returned 0.0.
