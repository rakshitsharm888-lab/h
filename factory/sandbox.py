"""Hermetic execution: every test run happens inside the task's own Docker image."""
from __future__ import annotations

import json
import subprocess
import tempfile
import uuid
from pathlib import Path

RUNTIME = Path(__file__).parent / "runtime"


def sh(*cmd: str, timeout: int = 900, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if check and p.returncode:
        raise RuntimeError(f"{' '.join(cmd)}\n{p.stdout[-2000:]}\n{p.stderr[-2000:]}")
    return p


def dockerfile(commit: str, url: str) -> str:
    return (RUNTIME / "Dockerfile.template").read_text().replace("@COMMIT@", commit).replace("@URL@", url)


def build_image(commit: str, url: str) -> str:
    tag = f"click-task-factory:{commit[:12]}"
    with tempfile.TemporaryDirectory() as d:
        Path(d, "Dockerfile").write_text(dockerfile(commit, url))
        sh("docker", "build", "-q", "-t", tag, d)
    return tag


class Container:
    def __init__(self, image: str):
        self.name = f"ctf-{uuid.uuid4().hex[:10]}"
        self.image = image

    def __enter__(self) -> "Container":
        sh("docker", "run", "-d", "--rm", "--network", "none", "--name", self.name, self.image, "sleep", "3600")
        self.exec("mkdir -p /tests /logs/verifier")
        for f in ("record.py", "pytest.ini"):
            self.put(RUNTIME / f, f"/tests/{f}")
        return self

    def __exit__(self, *exc) -> None:
        sh("docker", "rm", "-f", self.name, check=False)

    def exec(self, script: str, timeout: int = 600, check: bool = True):
        return sh("docker", "exec", self.name, "bash", "-c", script, timeout=timeout, check=check)

    def put(self, src: Path, dst: str) -> None:
        sh("docker", "cp", str(src), f"{self.name}:{dst}")

    def write(self, text: str, dst: str) -> None:
        with tempfile.NamedTemporaryFile("w", delete=False) as f:
            f.write(text)
        self.put(Path(f.name), dst)
        Path(f.name).unlink()

    def pytest(self, targets: str, timeout: int = 600, extra: str = "") -> dict[str, str]:
        """Run pytest and return {nodeid: passed|failed|skipped|xfailed}."""
        self.exec("rm -f /logs/verifier/results.json", check=False)
        try:
            self.exec(f"cd /app && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tests timeout {timeout} python -m pytest "
                      f"-c /tests/pytest.ini --rootdir=/app -p record -p no:cacheprovider -q {extra} {targets}",
                      timeout=timeout + 30, check=False)
        except subprocess.TimeoutExpired:
            return {}
        out = self.exec("cat /logs/verifier/results.json 2>/dev/null || echo '{}'").stdout
        return json.loads(out)
