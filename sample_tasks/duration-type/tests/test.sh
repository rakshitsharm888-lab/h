#!/bin/bash
# Verifier entry point. Always writes /logs/verifier/reward.txt.
set -u
mkdir -p /logs/verifier
echo 0.0 > /logs/verifier/reward.txt
cd /app || exit 1

# Anti-tampering: restore the upstream test suite and drop injected pytest hooks/config.
git checkout -q cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 -- tests
git clean -fdxq tests
rm -f conftest.py pytest.ini tox.ini

cp /tests/test_feature.py tests/test_hidden_feature.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/tests timeout 480 python -m pytest \
    -c /tests/pytest.ini --rootdir=/app -p record -p no:cacheprovider -q tests 2>&1 \
    | tee /logs/verifier/pytest.log
python /tests/grade.py
