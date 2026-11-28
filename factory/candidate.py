"""Candidate = one proposed feature: instruction + code edits + hidden tests.

Text format for code edits (robust for LLM output, unlike hand written diffs):

    @@@ FILE src/click/core.py
    @@@ FIND
    <exact existing text, must occur exactly once>
    @@@ REPLACE
    <new text>
    @@@ END
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

REQUIRED_META = ("slug", "title", "axis", "summary", "difficulty")


@dataclass
class Edit:
    path: str
    find: str
    replace: str


@dataclass
class Candidate:
    meta: dict
    instruction: str
    edits: list[Edit]
    tests: str
    origin: str = "unknown"
    history: list = field(default_factory=list)

    @property
    def slug(self) -> str:
        return self.meta["slug"]


def parse_edits(text: str) -> list[Edit]:
    edits, path, state, find, repl = [], None, None, [], []
    for line in text.split("\n"):
        if line.startswith("@@@ FILE "):
            path = line[len("@@@ FILE "):].strip()
        elif line == "@@@ FIND":
            state, find, repl = "find", [], []
        elif line == "@@@ REPLACE" and state == "find":
            state = "replace"
        elif line == "@@@ END" and state == "replace":
            if path is None:
                raise ValueError("edit block before any '@@@ FILE' line")
            edits.append(Edit(path, "\n".join(find), "\n".join(repl)))
            state = None
        elif state == "find":
            find.append(line)
        elif state == "replace":
            repl.append(line)
    if state is not None:
        raise ValueError("unterminated edit block")
    return edits


def from_parts(meta: dict, instruction: str, edits_text: str, tests: str, origin: str) -> Candidate:
    missing = [k for k in REQUIRED_META if not meta.get(k)]
    if missing:
        raise ValueError(f"candidate metadata missing: {missing}")
    slug = meta["slug"]
    if not slug.replace("-", "").isalnum() or slug != slug.lower():
        raise ValueError(f"bad slug: {slug!r}")
    return Candidate(meta, instruction.strip() + "\n", parse_edits(edits_text),
                     tests.rstrip() + "\n", origin)


def load_dir(d: Path) -> Candidate:
    return from_parts(
        json.loads((d / "meta.json").read_text()),
        (d / "instruction.md").read_text(),
        (d / "edits.txt").read_text(),
        (d / "test_feature.py").read_text(),
        origin=f"recorded:{d.name}",
    )


def save_dir(c: Candidate, d: Path, edits_text: str) -> None:
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps(c.meta, indent=2) + "\n")
    (d / "instruction.md").write_text(c.instruction)
    (d / "edits.txt").write_text(edits_text)
    (d / "test_feature.py").write_text(c.tests)
