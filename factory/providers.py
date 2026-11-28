"""Where candidates come from. Every provider output goes through the same gates."""
from __future__ import annotations

import json
import os
import re
import urllib.request
from pathlib import Path

from .analyze import git
from .candidate import Candidate, from_parts, load_dir, save_dir

# Variation strategy: the planner walks these axes; at most one accepted task per axis.
AXES = {
    "parameter-validation": ("Rules that relate several parameters and reject invalid combinations.", ["src/click/core.py"]),
    "type-conversion": ("A new input format: parsing, normalisation, bounds and errors.", ["src/click/types.py", "src/click/__init__.py"]),
    "help-rendering": ("A change to how --help organises or lays out information.", ["src/click/core.py", "src/click/formatting.py"]),
    "command-dispatch": ("A change to how a Group finds, names or completes subcommands.", ["src/click/core.py"]),
    "value-resolution": ("A change to where a parameter value comes from and in what order.", ["src/click/core.py"]),
    "shell-completion": ("New completion behaviour with ordering and filtering rules.", ["src/click/shell_completion.py", "src/click/core.py"]),
    "terminal-interaction": ("New behaviour for prompts or confirmations, including retry rules.", ["src/click/termui.py"]),
    "test-harness": ("A CliRunner capability that library users need when testing CLIs.", ["src/click/testing.py"]),
}


class ReplayProvider:
    """Replays recorded model proposals from disk. Deterministic, no API key."""

    name = "replay"

    def __init__(self, directory: Path):
        self.items = [load_dir(d) for d in sorted(directory.iterdir()) if (d / "meta.json").exists()]

    def propose(self, axis: str, accepted: list, feedback: str | None, previous) -> Candidate | None:
        if feedback:  # a recording cannot repair itself
            return None
        return next((c for c in self.items if c.meta["axis"] == axis), None)


PROMPT = """You design ONE new feature-development task for the Python library `click` at commit {commit}.
Capability axis: {axis} - {axis_desc}
Rules:
- A NEW feature or behaviour change. Never a bug fix. It must not exist in click.
- Already accepted tasks (be substantively different): {accepted}
- The instruction is the ONLY thing the solver sees. State every public name, rule, precedence, error type and exact error text the tests rely on. No solution code.
- Tests use only the public API (click.*, click.testing.CliRunner). EVERY test must fail without the feature. No private names, network or sleeping. Do not reference new names at module level.
- All existing tests must still pass. Only edit files under src/.
- Tests must be strong: automated mutation testing of your patch must detect at least 80% of mutants.

Reply with exactly these four blocks:
<meta>{{"slug": "kebab-case", "title": "...", "axis": "{axis}", "summary": "...", "difficulty": "medium|hard"}}</meta>
<instruction>
markdown
</instruction>
<edits>
@@@ FILE src/click/....py
@@@ FIND
text occurring exactly once
@@@ REPLACE
new text
@@@ END
</edits>
<tests>
pytest module
</tests>

Public API of the relevant modules and their full source follow.
{sources}"""


class LLMProvider:
    """Live generation through the Anthropic Messages API or an OpenAI-compatible API."""

    def __init__(self, kind: str, repo: Path, commit: str, record_dir: Path):
        self.name, self.kind, self.repo, self.commit, self.record = f"llm-{kind}", kind, repo, commit, record_dir
        key_var = "ANTHROPIC_API_KEY" if kind == "anthropic" else "OPENAI_API_KEY"
        self.key = os.environ.get(key_var)
        self.model = os.environ.get("FACTORY_MODEL")
        default = "https://api.anthropic.com" if kind == "anthropic" else "https://api.openai.com"
        self.base = os.environ.get("FACTORY_API_BASE", default).rstrip("/")
        if not self.key or not self.model:
            raise SystemExit(f"--provider {kind} needs {key_var} and FACTORY_MODEL in the environment")
        self.calls, self.threads = 0, {}

    def _post(self, messages: list[dict]) -> str:
        if self.kind == "anthropic":
            url = f"{self.base}/v1/messages"
            headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01"}
        else:
            url = f"{self.base}/v1/chat/completions"
            headers = {"authorization": f"Bearer {self.key}"}
        body = {"model": self.model, "max_tokens": 16000, "messages": messages}
        req = urllib.request.Request(url, json.dumps(body).encode(), {**headers, "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            data = json.load(r)
        self.calls += 1
        if self.kind == "anthropic":
            return "".join(b.get("text", "") for b in data["content"])
        return data["choices"][0]["message"]["content"]

    def propose(self, axis: str, accepted: list, feedback: str | None, previous) -> Candidate | None:
        if feedback and axis in self.threads:
            msgs = self.threads[axis] + [{"role": "user", "content":
                    "The automated gates rejected this candidate:\n" + feedback + "\nReturn all four blocks again, corrected."}]
        else:
            desc, files = AXES[axis]
            sources = "\n".join(f"===== {f} =====\n{git(self.repo, 'show', f'{self.commit}:{f}')}" for f in files)
            msgs = [{"role": "user", "content": PROMPT.format(
                commit=self.commit, axis=axis, axis_desc=desc, sources=sources,
                accepted=[a["title"] for a in accepted] or "none")}]
        text = self._post(msgs)
        self.threads[axis] = msgs + [{"role": "assistant", "content": text}]

        def block(tag: str) -> str:
            m = re.search(rf"<{tag}>\n?(.*?)\n?</{tag}>", text, re.S)
            if not m:
                raise ValueError(f"model reply lacks <{tag}> block")
            return m.group(1)

        meta = json.loads(block("meta"))
        meta["axis"] = axis
        cand = from_parts(meta, block("instruction"), block("edits"), block("tests"), f"{self.name}:{self.model}")
        save_dir(cand, self.record / cand.slug, block("edits"))  # recorded so the run can be replayed
        return cand
