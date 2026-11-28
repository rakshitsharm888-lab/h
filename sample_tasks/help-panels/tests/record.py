"""Tiny pytest plugin: writes exact node ids and outcomes to results.json."""
import json
import os

RESULTS: dict = {}
OUT = os.environ.get("RESULTS_PATH", "/logs/verifier/results.json")


def pytest_runtest_logreport(report):
    current = RESULTS.get(report.nodeid)
    if report.failed:
        RESULTS[report.nodeid] = "failed"
    elif current == "failed":
        return
    elif report.skipped:
        RESULTS[report.nodeid] = "xfailed" if hasattr(report, "wasxfail") else "skipped"
    elif report.when == "call":
        RESULTS[report.nodeid] = "passed"


def pytest_sessionfinish(session):
    with open(OUT, "w") as f:
        json.dump(RESULTS, f)
