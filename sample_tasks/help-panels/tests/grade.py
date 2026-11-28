"""Reward: any regression failure -> 0.0; else share of feature tests passing."""
import json
from pathlib import Path


def grade(results: dict, f2p: list, p2p: list) -> tuple:
    broken = [t for t in p2p if results.get(t) != "passed"]
    passed = [t for t in f2p if results.get(t) == "passed"]
    if broken or not f2p:
        reward = 0.0
    else:
        reward = round(len(passed) / len(f2p), 4)
    return reward, {"feature_passed": len(passed), "feature_total": len(f2p),
                    "regressions_broken": len(broken), "regressions_total": len(p2p),
                    "broken_sample": broken[:20]}


if __name__ == "__main__":
    tests, logs = Path("/tests"), Path("/logs/verifier")
    try:
        results = json.loads((logs / "results.json").read_text())
    except (OSError, ValueError):
        results = {}
    reward, detail = grade(results, json.loads((tests / "fail_to_pass.json").read_text()),
                           json.loads((tests / "pass_to_pass.json").read_text()))
    (logs / "reward.txt").write_text(f"{reward}\n")
    (logs / "grade.json").write_text(json.dumps(detail, indent=2) + "\n")
    print(reward, json.dumps(detail))
