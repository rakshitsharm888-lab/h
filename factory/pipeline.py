"""Orchestrates: plan axis -> propose -> gates -> sandbox -> mutate -> package -> harbor."""
from __future__ import annotations

import difflib
import json
import time
from pathlib import Path

from . import gates, harbor_check, mutate, package
from .analyze import git, leaf, repo_summary, resolve_commit
from .providers import AXES
from .sandbox import Container, build_image

HIDDEN = "tests/test_hidden_feature.py"


def make_patch(files: dict) -> str:
    out = []
    for path, (old, new) in sorted(files.items()):
        out.append(f"diff --git a/{path} b/{path}\n")
        out.extend(difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{path}", f"b/{path}"))
    return "".join(out)


def added_lines(old: str, new: str) -> set[int]:
    sm = difflib.SequenceMatcher(None, old.splitlines(), new.splitlines(), autojunk=False)
    return {j + 1 for tag, _, _, j1, j2 in sm.get_opcodes() if tag in ("replace", "insert") for j in range(j1, j2)}


class Factory:
    def __init__(self, repo: Path, ref: str, out: Path, url: str, upstream: str | None,
                 mutation_threshold: float = 0.80, repeats: int = 3, log=print):
        self.repo, self.ref, self.out, self.log = repo, ref, out, log
        self.threshold, self.repeats = mutation_threshold, repeats
        self.commit = resolve_commit(repo, ref)
        self.url = url
        self.refs = [self.commit] + ([resolve_commit(repo, upstream)] if upstream else [])
        self.upstream = upstream
        self.accepted: list[dict] = []
        self.p2p: list[str] = []

    def prepare(self) -> None:
        self.out.mkdir(parents=True, exist_ok=True)
        summary = repo_summary(self.repo, self.commit)
        self.info = {"commit": self.commit, "ref": self.ref, "url": self.url, "license": summary["license"]}
        (self.out / "repo_analysis.json").write_text(json.dumps(summary, indent=1))
        self.log(f"analyze   {self.commit} ({summary['describe']}), {len(summary['modules'])} modules, {summary['license']}")
        self.log("build     task environment image")
        self.image = build_image(self.commit, self.url)
        self.log(f"baseline  running the untouched test suite {self.repeats}x in Docker (--network none)")
        with Container(self.image) as box:
            runs = [box.pytest("tests") for _ in range(self.repeats)]
        bad = {k for r in runs for k, v in r.items() if v == "failed"}
        if not runs[0] or bad:
            raise SystemExit(f"base commit is not green: {sorted(bad)[:10]}")
        stable = set.intersection(*[{k for k, v in r.items() if v == "passed"} for r in runs])
        self.p2p = sorted(stable)
        self.log(f"baseline  {len(self.p2p)} stable passing tests, 0 failures")

    # ---- gates for one candidate ------------------------------------------------
    def evaluate(self, cand) -> dict:
        report: dict = {"slug": cand.slug, "axis": cand.meta["axis"], "origin": cand.origin, "gates": {}}
        g = report["gates"]

        def passed(name, detail):
            g[name] = detail
            self.log(f"  pass    {name:<13} {detail}")

        files = gates.apply_edits(self.repo, self.commit, cand)
        patch = make_patch(files)
        passed("patch", f"{len(cand.edits)} edits in {len(files)} file(s)")

        symbols = gates.new_symbols(files)
        hits = gates.novelty(self.repo, self.refs, symbols)
        passed("novelty", f"{len(symbols)} new public names; checked base + {self.upstream or 'no upstream ref'}; {len(hits)} incidental name reuse")

        names = gates.test_hygiene(cand.tests)
        gates.instruction_quality(cand.instruction, symbols, files)
        gates.message_contract(cand.instruction, files, cand.tests)
        passed("instruction", f"{len(cand.instruction.split())} words; all new names and asserted messages specified")

        fingerprint = {"slug": cand.slug, "title": cand.meta["title"], "axis": cand.meta["axis"],
                       "shingles": gates.shingles(cand.instruction), "surface": {leaf(s) for s in symbols}}
        sim = gates.diversity(fingerprint, self.accepted)
        passed("diversity", f"max text similarity {sim['text']}, max new-API overlap {sim['surface']}")

        with Container(self.image) as box:
            box.write(cand.tests, f"/app/{HIDDEN}")
            before = box.pytest(HIDDEN)
            f2p = sorted(before)
            if len(f2p) < len(names):
                raise gates.GateError("fail-to-pass", "tests do not collect on the base commit")
            already = [t for t, v in before.items() if v != "failed"]
            if already:
                raise gates.GateError("fail-to-pass", f"these do not fail without the feature: {already}")
            passed("nop", f"{len(f2p)}/{len(f2p)} feature tests fail on the untouched repo")

            box.write(patch, "/tmp/solution.patch")
            box.exec("cd /app && git apply --check /tmp/solution.patch && git apply /tmp/solution.patch")
            for i in range(self.repeats):
                res = box.pytest("tests")
                broken = [t for t in self.p2p if res.get(t) != "passed"]
                failing = [t for t in f2p if res.get(t) != "passed"]
                if broken or failing:
                    raise gates.GateError("oracle", f"run {i + 1}: regressions={broken[:5]} feature_failures={failing[:5]}")
            passed("oracle", f"{len(f2p)} feature + {len(self.p2p)} regression tests pass, {self.repeats}x stable")

            total, killed, survivors = 0, 0, []
            for path, (old, new) in files.items():
                for desc, mutated in mutate.mutants(new, added_lines(old, new)):
                    total += 1
                    box.write(mutated, f"/app/{path}")
                    res = box.pytest(HIDDEN, timeout=60, extra="-x")
                    if len(res) and all(res.get(t) == "passed" for t in f2p):
                        survivors.append(f"{path} {desc}")
                    else:
                        killed += 1
                box.write(new, f"/app/{path}")
            score = killed / total if total else 0.0
            report["mutation"] = {"total": total, "killed": killed, "score": round(score, 3), "survivors": survivors}
            if score < self.threshold:
                raise gates.GateError("mutation", f"tests kill only {killed}/{total} mutants ({score:.0%}); survivors: {survivors[:10]}")
            passed("mutation", f"killed {killed}/{total} mutants ({score:.0%}, threshold {self.threshold:.0%})")

        report.update(f2p=len(f2p), p2p=len(self.p2p))
        report["task_dir"] = str(package.write_task(self.out / "tasks", cand, patch, f2p, self.p2p, self.info))
        self.accepted.append(fingerprint)
        return report

    # ---- main loop --------------------------------------------------------------
    def run(self, provider, count: int, repairs: int, harbor: bool) -> dict:
        start = time.time()
        self.prepare()
        results, rejected = [], []
        for axis in AXES:
            if len(results) >= count:
                break
            feedback, cand = None, None
            for attempt in range(repairs + 1):
                try:
                    cand = provider.propose(axis, self.accepted, feedback, cand)
                    if cand is None:
                        break
                    self.log(f"\ncandidate [{axis}] {cand.slug} (attempt {attempt + 1}, {cand.origin})")
                    report = self.evaluate(cand)
                    if harbor:
                        runs = harbor_check.check_task(Path(report["task_dir"]), self.out / "harbor_runs")
                        report["harbor"] = runs
                        for r in runs:
                            self.log(f"  {'pass' if r['ok'] else 'FAIL'}    harbor-{r['agent']:<6} reward={r['reward']} (expected {r['expected']}) {r['seconds']}s")
                        if not all(r["ok"] for r in runs):
                            self.accepted.pop()
                            raise gates.GateError("harbor", f"validation matrix failed: {runs}")
                    results.append(report)
                    self.log(f"  ACCEPT  {report['task_dir']}")
                    break
                except (gates.GateError, ValueError, RuntimeError) as err:
                    feedback = str(err)[:4000]
                    rejected.append({"axis": axis, "slug": getattr(cand, "slug", None), "attempt": attempt + 1, "reason": feedback})
                    self.log(f"  REJECT  {feedback[:600]}")
        summary = {"repository": self.url, "base_commit": self.commit, "base_ref": self.ref,
                   "provider": provider.name, "requested": count, "accepted": len(results),
                   "rejected_attempts": len(rejected), "regression_tests": len(self.p2p),
                   "seconds": round(time.time() - start, 1), "tasks": results, "rejections": rejected}
        (self.out / "run_report.json").write_text(json.dumps(summary, indent=2) + "\n")
        self.log(f"\ndone      {len(results)}/{count} accepted, {len(rejected)} rejected attempts, {summary['seconds']}s")
        return summary
