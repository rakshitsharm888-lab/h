from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import harbor_check
from .pipeline import Factory
from .providers import LLMProvider, ReplayProvider

ROOT = Path(__file__).resolve().parent.parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="factory", description="Click -> Harbor feature-task factory")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="generate and validate tasks")
    run.add_argument("--repo", type=Path, required=True, help="local clone of pallets/click")
    run.add_argument("--commit", default="8.5.1")
    run.add_argument("--upstream-ref", default="origin/main", help="used for the novelty check; '' to skip")
    run.add_argument("--url", default="https://github.com/pallets/click.git")
    run.add_argument("--provider", choices=["replay", "anthropic", "openai"], default="replay")
    run.add_argument("--candidates", type=Path, default=ROOT / "candidates")
    run.add_argument("--out", type=Path, default=Path("out"))
    run.add_argument("--count", type=int, default=5)
    run.add_argument("--repairs", type=int, default=3)
    run.add_argument("--mutation-threshold", type=float, default=0.80)
    run.add_argument("--no-harbor", action="store_true")
    val = sub.add_parser("validate", help="re-run the Harbor nop/oracle matrix on task folders")
    val.add_argument("tasks", type=Path)
    val.add_argument("--out", type=Path, default=Path("out/harbor_runs"))
    a = ap.parse_args(argv)

    def log(msg):
        print(msg, flush=True)

    if a.cmd == "validate":
        dirs = [a.tasks] if (a.tasks / "task.toml").exists() else sorted(p for p in a.tasks.iterdir() if (p / "task.toml").exists())
        matrix = {}
        for d in dirs:
            matrix[d.name] = harbor_check.check_task(d.resolve(), a.out.resolve())
            log(f"{d.name:<28} " + "  ".join(f"{r['agent']}={r['reward']} {'OK' if r['ok'] else 'FAIL'}" for r in matrix[d.name]))
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / "matrix.json").write_text(json.dumps(matrix, indent=2))
        return 0 if dirs and all(r["ok"] for rs in matrix.values() for r in rs) else 1

    f = Factory(a.repo.resolve(), a.commit, a.out.resolve(), a.url, a.upstream_ref or None, a.mutation_threshold, log=log)
    provider = (ReplayProvider(a.candidates) if a.provider == "replay"
                else LLMProvider(a.provider, f.repo, f.commit, a.out / "recorded_candidates"))
    summary = f.run(provider, a.count, a.repairs, harbor=not a.no_harbor)
    return 0 if summary["accepted"] >= a.count else 1


if __name__ == "__main__":
    sys.exit(main())
