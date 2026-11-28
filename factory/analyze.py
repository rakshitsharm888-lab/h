"""Static analysis of the target repository and of candidate patches (stdlib only)."""
from __future__ import annotations

import ast
import subprocess
from pathlib import Path


def git(repo: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if check and p.returncode:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


def resolve_commit(repo: Path, ref: str) -> str:
    return git(repo, "rev-parse", f"{ref}^{{commit}}").strip()


def public_surface(source: str) -> set[str]:
    """Names a user of the library can see: classes, functions, keyword names,
    module constants and attributes assigned on self."""
    out: set[str] = set()

    def public(name: str) -> bool:
        return not name.startswith("_")

    def walk(node: ast.AST, scope: str) -> None:
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef) and public(child.name):
                out.add(f"{scope}{child.name}")
                walk(child, f"{scope}{child.name}.")
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not (public(child.name) or child.name == "__init__"):
                    continue
                if public(child.name):
                    out.add(f"{scope}{child.name}")
                a = child.args
                for arg in [*a.posonlyargs, *a.args, *a.kwonlyargs]:
                    if public(arg.arg) and arg.arg not in {"self", "cls"}:
                        out.add(f"{scope}{child.name}({arg.arg})")
                if child.name == "__init__":
                    for n in ast.walk(child):
                        if (isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store)
                                and isinstance(n.value, ast.Name) and n.value.id == "self"
                                and public(n.attr)):
                            out.add(f"{scope}{n.attr}")
            elif isinstance(child, (ast.Assign, ast.AnnAssign)) and not scope:
                targets = child.targets if isinstance(child, ast.Assign) else [child.target]
                out.update(t.id for t in targets if isinstance(t, ast.Name) and public(t.id))
            elif isinstance(child, (ast.If, ast.Try)):
                walk(child, scope)

    walk(ast.parse(source), "")
    return out


def leaf(symbol: str) -> str:
    """'Option.__init__(help_panel)' -> 'help_panel'."""
    if symbol.endswith(")"):
        return symbol[symbol.rindex("(") + 1 : -1]
    return symbol.rsplit(".", 1)[-1]


def repo_summary(repo: Path, commit: str) -> dict:
    files = [f for f in git(repo, "ls-tree", "-r", "--name-only", commit, "src").split()
             if f.endswith(".py")]
    modules = {}
    for f in files:
        src = git(repo, "show", f"{commit}:{f}")
        modules[f] = {"lines": src.count("\n"), "public": sorted(public_surface(src))}
    lic = git(repo, "show", f"{commit}:LICENSE.txt", check=False)
    return {
        "commit": commit,
        "describe": git(repo, "describe", "--tags", "--always", commit).strip(),
        "license": "BSD-3-Clause" if "Redistribution and use in source and binary" in lic else "UNKNOWN",
        "modules": modules,
    }
