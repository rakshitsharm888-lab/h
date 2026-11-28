"""Static quality gates. Dynamic gates live in pipeline.py."""
from __future__ import annotations

import ast
import re
from pathlib import Path

from .analyze import git, leaf, public_surface
from .candidate import Candidate


class GateError(Exception):
    def __init__(self, gate: str, message: str):
        super().__init__(f"[{gate}] {message}")
        self.gate, self.message = gate, message


def apply_edits(repo: Path, commit: str, c: Candidate) -> dict[str, tuple[str, str]]:
    """Return {path: (old, new)}. Every FIND must match exactly once."""
    if not c.edits:
        raise GateError("patch", "no edits")
    files: dict[str, list[str]] = {}
    for e in c.edits:
        if not e.path.startswith("src/click/") or ".." in e.path or not e.path.endswith(".py"):
            raise GateError("patch", f"edits are limited to src/click/*.py, got {e.path}")
        if e.path not in files:
            old = git(repo, "show", f"{commit}:{e.path}")
            files[e.path] = [old, old]
        n = files[e.path][1].count(e.find)
        if n != 1:
            raise GateError("patch", f"FIND block matches {n} times in {e.path}: {e.find[:80]!r}")
        files[e.path][1] = files[e.path][1].replace(e.find, e.replace)
    for path, (old, new) in files.items():
        try:
            ast.parse(new)
        except SyntaxError as err:
            raise GateError("patch", f"{path} does not parse: {err}") from None
    return {p: (o, n) for p, (o, n) in files.items()}


# Methods a new subclass overrides from click's own protocols are not new API names.
PROTOCOL = {"convert", "to_info_dict"}


def new_symbols(files: dict) -> set[str]:
    out: set[str] = set()
    for old, new in files.values():
        out |= public_surface(new) - public_surface(old)
    return {s for s in out
            if leaf(s) not in PROTOCOL and s.split("(")[0].rsplit(".", 1)[-1] not in PROTOCOL}


def novelty(repo: Path, refs: list[str], symbols: set[str]) -> list[str]:
    """No new public name may already be defined at the base commit or upstream main."""
    names = sorted({leaf(s) for s in symbols})
    if not names:
        raise GateError("novelty", "patch adds no public surface; not a feature task")
    hits = []
    generic = {"value", "name", "text", "ctx", "param", "args", "kwargs", "min", "max"}
    specific = [n for n in names if n not in generic]
    for ref in refs:
        for n in specific:
            pattern = rf"(\bdef {n}\b|\bclass {n}\b|^\s*{n}\s*:\s|\bself\.{n}\s*[:=])"
            found = git(repo, "grep", "-nP", pattern, ref, "--", "src/click", check=False)
            if found:
                hits.append(f"{n} already defined at {ref}: {found.splitlines()[0][:110]}")
    # A name may be reused legitimately; reject only when most of the feature already exists.
    clashing = {h.split()[0] for h in hits}
    if specific and len(clashing) / len(specific) >= 0.5:
        raise GateError("novelty", "feature appears to exist upstream:\n" + "\n".join(hits[:8]))
    return hits


def instruction_quality(instruction: str, symbols: set[str], files: dict) -> None:
    words = len(instruction.split())
    if words < 120:
        raise GateError("instruction", f"too short to be a complete requirement ({words} words)")
    bug = re.search(r"\b(bug|bugfix|fix(es|ed)?|broken|crash(es)?)\b", instruction, re.I)
    if bug:
        raise GateError("instruction", f"bug-fix wording is out of scope: {bug.group(0)!r}")
    missing = sorted({leaf(s) for s in symbols
                      if not re.search(rf"(?<![A-Za-z0-9_]){re.escape(leaf(s))}(?![A-Za-z0-9_])", instruction)})
    if missing:
        raise GateError("instruction", f"new public names not specified: {missing}")
    # Leakage: three consecutive reference-solution lines must never appear.
    flat = "\n".join(l.strip() for l in instruction.splitlines() if l.strip())
    for old, new in files.values():
        added = [l.strip() for l in new.splitlines() if l.strip() and l not in set(old.splitlines())]
        for i in range(len(added) - 2):
            if "\n".join(added[i : i + 3]) in flat:
                raise GateError("leakage", f"instruction contains solution code: {added[i]!r}")


def _strings(tree: ast.AST) -> list[str]:
    docs = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)}
    return [n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


def message_contract(instruction: str, files: dict, tests: str) -> None:
    """If a test asserts on a new user-facing message, the instruction must state it."""
    new_msgs: set[str] = set()
    for old, new in files.values():
        new_msgs |= set(_strings(ast.parse(new))) - set(_strings(ast.parse(old)))
    fragments = {f.strip(" '\".:") for m in new_msgs for f in re.split(r"\{[^{}]*\}", m)}
    fragments = {f for f in fragments if len(f) >= 8 and " " in f}
    asserted = [s for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.Assert) for s in _strings(n)]
    flat = " ".join(instruction.split())
    # pytest.raises(match=...) is an assertion on message text too.
    matches = {k.value.value for n in ast.walk(ast.parse(tests)) if isinstance(n, ast.Call)
               for k in n.keywords if k.arg == "match" and isinstance(k.value, ast.Constant)}
    unstated = sorted(m for m in matches if f"message contains `{m}`" not in flat and f"'{m}'" not in flat)
    if unstated:
        raise GateError("instruction", f"tests match on error text the instruction never promises: {unstated}")
    missing = sorted(f for f in fragments if any(f in a for a in asserted) and f not in flat)
    if missing:
        raise GateError("instruction", f"tests assert on messages the instruction never states: {missing}")


def test_hygiene(tests: str) -> list[str]:
    try:
        tree = ast.parse(tests)
    except SyntaxError as err:
        raise GateError("test-hygiene", f"tests do not parse: {err}") from None
    banned = {"socket", "requests", "urllib", "http", "subprocess", "time", "random"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            bad = [m for m in mods if m.split(".")[0] in banned or any(p.startswith("_") and p != "__future__" for p in m.split("."))]
            if bad:
                raise GateError("test-hygiene", f"forbidden import: {bad}")
        if isinstance(n, ast.Attribute) and n.attr.startswith("_") and not n.attr.startswith("__"):
            raise GateError("test-hygiene", f"tests touch private API: .{n.attr}")
    names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")]
    if len(names) < 6:
        raise GateError("test-hygiene", f"only {len(names)} tests; need at least 6")
    return names


def shingles(text: str, k: int = 5) -> set:
    w = re.findall(r"[a-z0-9_]+", text.lower())
    return {tuple(w[i : i + k]) for i in range(len(w) - k + 1)}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def diversity(fingerprint: dict, accepted: list[dict]) -> dict:
    """Behavioural variation: distinct axis, new API surface, wording and test calls."""
    worst = {"text": 0.0, "surface": 0.0}
    for other in accepted:
        if fingerprint["axis"] == other["axis"]:
            raise GateError("diversity", f"axis '{fingerprint['axis']}' already used by {other['slug']}")
        text = jaccard(fingerprint["shingles"], other["shingles"])
        surface = jaccard(fingerprint["surface"], other["surface"])
        if text > 0.20 or surface > 0.30:
            raise GateError("diversity", f"too similar to {other['slug']} (text {text:.2f}, new-API {surface:.2f})")
        worst = {"text": max(worst["text"], text), "surface": max(worst["surface"], surface)}
    return {k: round(v, 3) for k, v in worst.items()}
