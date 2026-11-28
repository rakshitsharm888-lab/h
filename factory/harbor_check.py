"""The official validation matrix: nop must score 0.0, oracle must score 1.0."""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

EXPECTED = {"nop": 0.0, "oracle": 1.0}


def run_agent(task: Path, agent: str, out: Path) -> dict:
    dest = out / task.name / agent
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    cmd = ["harbor", "run", "-p", str(task), "-a", agent, "-k", "1", "-o", str(dest), "--no-delete", "-y"]
    start = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    (dest / "harbor_stdout.log").write_text(p.stdout + p.stderr)
    rewards = [float(f.read_text().strip()) for f in dest.rglob("verifier/reward.txt")]
    grades = [json.loads(f.read_text()) for f in dest.rglob("verifier/grade.json")]
    reward = rewards[0] if len(rewards) == 1 else None
    return {"agent": agent, "reward": reward, "expected": EXPECTED[agent], "ok": reward == EXPECTED[agent],
            "seconds": round(time.time() - start, 1), "grade": grades[0] if grades else None}


def check_task(task: Path, out: Path) -> list[dict]:
    return [run_agent(task, a, out) for a in EXPECTED]
