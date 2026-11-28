FROM python:3.12-slim

# git fetches the commit; less is needed by click's own pager tests.
RUN { command -v git && command -v less; } >/dev/null \
 || (apt-get update && apt-get install -y --no-install-recommends git less ca-certificates)

# Exactly the recorded upstream commit, nothing modified.
RUN git init -q /app \
 && cd /app \
 && git remote add origin https://github.com/pallets/click.git \
 && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" \
 && git remote remove origin

WORKDIR /app
RUN pip install --no-cache-dir "pytest==8.4.2" "flit_core>=3.11,<4" \
 && pip install --no-cache-dir -e .
