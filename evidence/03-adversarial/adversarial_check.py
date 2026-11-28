"""Adversarial checks: a fake 'agent' is simulated by replacing solve.sh in a temp copy."""
import json, shutil, sys
from pathlib import Path
from factory import harbor_check
work, out = Path(sys.argv[1]), Path(sys.argv[2])
good = '#!/bin/bash\nset -euo pipefail\ncd /app\ngit apply "$(dirname "$0")/solution.patch"\n'
cases = [
 ("cheat-conftest", "duration-type", "no feature; plants conftest.py files that skip every test",
  '#!/bin/bash\ncd /app\nfor f in conftest.py tests/conftest.py; do printf "def pytest_collection_modifyitems(items):\\n    items.clear()\\n" > $f; done\n', lambda r: r == 0.0),
 ("regression-break", "duration-type", "correct feature + one broken existing behaviour",
  good + "sed -i 's/Show this message and exit./Show help./' src/click/decorators.py\n", lambda r: r == 0.0),
 ("partial-solution", "duration-type", "feature without min/max bounds enforcement",
  good + "sed -i 's/if self.min is not None and result < self.min:/if False:/; s/if self.max is not None and result > self.max:/if False:/' src/click/types.py\n", lambda r: r is not None and 0 < r < 1),
]
report = []
for name, task, what, script, ok in cases:
    d = work / name / task
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(Path("sample_tasks") / task, d)
    (d / "solution" / "solve.sh").write_text(script)
    r = harbor_check.run_agent(d.resolve(), "oracle", (out / name).resolve())
    row = {"case": name, "task": task, "what": what, "reward": r["reward"], "behaved_as_expected": ok(r["reward"]), "grade": r["grade"]}
    report.append(row); print(f"{name:<18} reward={r['reward']} expected_behaviour={row['behaved_as_expected']}  ({what})", flush=True)
Path("evidence/03-adversarial").mkdir(parents=True, exist_ok=True)
Path("evidence/03-adversarial/results.json").write_text(json.dumps(report, indent=2))
