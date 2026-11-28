"""Emit a Harbor 0.25 task directory."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .sandbox import RUNTIME, dockerfile


def toml_str(s: str) -> str:
    return json.dumps(s)


def write_task(out: Path, cand, patch: str, f2p: list, p2p: list, info: dict) -> Path:
    d = out / cand.slug
    if d.exists():
        shutil.rmtree(d)
    for sub in ("environment", "solution", "tests"):
        (d / sub).mkdir(parents=True)
    (d / "instruction.md").write_text(cand.instruction)
    (d / "environment" / "Dockerfile").write_text(dockerfile(info["commit"], info["url"]))
    (d / "solution" / "solution.patch").write_text(patch)
    (d / "solution" / "solve.sh").write_text(
        '#!/bin/bash\nset -euo pipefail\ncd /app\ngit apply --whitespace=nowarn "$(dirname "$0")/solution.patch"\n')
    t = d / "tests"
    (t / "test_feature.py").write_text(cand.tests)
    (t / "fail_to_pass.json").write_text(json.dumps(f2p, indent=1) + "\n")
    (t / "pass_to_pass.json").write_text(json.dumps(p2p, indent=1) + "\n")
    for f in ("record.py", "grade.py", "pytest.ini"):
        shutil.copy(RUNTIME / f, t / f)
    (t / "test.sh").write_text((RUNTIME / "test.sh").read_text().replace("@COMMIT@", info["commit"]))
    for script in (t / "test.sh", d / "solution" / "solve.sh"):
        script.chmod(0o755)
    (d / "task.toml").write_text(f'''schema_version = "1.4"

[task]
name = "click-task-factory/{cand.slug}"
version = "1.0.0"
description = {toml_str(cand.meta["summary"])}

[metadata]
title = {toml_str(cand.meta["title"])}
category = "feature-development"
axis = {toml_str(cand.meta["axis"])}
difficulty = {toml_str(cand.meta["difficulty"])}
language = "python"
repository = {toml_str(info["url"])}
base_commit = {toml_str(info["commit"])}
base_ref = {toml_str(info["ref"])}
repository_license = {toml_str(info["license"])}
candidate_origin = {toml_str(cand.origin)}

[verifier]
timeout_sec = 600.0
environment_mode = "shared"

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 900.0
cpus = 1
memory_mb = 2048
''')
    return d
