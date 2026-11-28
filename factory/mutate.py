"""AST mutation testing restricted to the lines the reference patch added."""
from __future__ import annotations

import ast
import copy

SWAP = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE,
        ast.GtE: ast.Gt, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.In: ast.NotIn, ast.NotIn: ast.In}


def _skip_ids(tree: ast.AST) -> set[int]:
    """Annotations, docstrings and TYPE_CHECKING code cannot change behaviour."""
    skip: set[int] = set()
    for n in ast.walk(tree):
        subs = []
        if isinstance(n, ast.arg) and n.annotation:
            subs.append(n.annotation)
        if isinstance(n, ast.AnnAssign):
            subs.append(n.annotation)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.returns:
            subs.append(n.returns)
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            subs.append(n)
        if isinstance(n, ast.If) and "TYPE_CHECKING" in ast.dump(n.test):
            subs.append(n)
        for s in subs:
            skip.update(id(x) for x in ast.walk(s))
    return skip


def _sites(tree: ast.AST, lines: set[int]):
    skip = _skip_ids(tree)
    for index, node in enumerate(ast.walk(tree)):
        if id(node) in skip or getattr(node, "lineno", None) not in lines:
            continue
        if isinstance(node, ast.Compare) and type(node.ops[0]) in SWAP:
            yield index, "flip-comparison"
        if isinstance(node, ast.BoolOp):
            yield index, "swap-and-or"
        if isinstance(node, (ast.If, ast.IfExp)):
            yield index, "negate-condition"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield index, "drop-not"
        if isinstance(node, (ast.Raise, ast.Continue, ast.Break)):
            yield index, "delete-statement"
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            yield index, "delete-call"
        if isinstance(node, ast.Constant) and type(node.value) in (bool, int):
            yield index, "change-constant"
        if isinstance(node, ast.Return) and node.value is not None:
            yield index, "return-none"


class _Replace(ast.NodeTransformer):
    def __init__(self, target: ast.AST, op: str):
        self.target, self.op = target, op

    def visit(self, node):
        if node is not self.target:
            return self.generic_visit(node)
        op = self.op
        if op == "flip-comparison":
            node.ops[0] = SWAP[type(node.ops[0])]()
        elif op == "swap-and-or":
            node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
        elif op == "negate-condition":
            node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
        elif op == "drop-not":
            return node.operand
        elif op == "delete-statement":
            return ast.Pass()
        elif op == "delete-call":
            return ast.Pass()
        elif op == "change-constant":
            node.value = (not node.value) if isinstance(node.value, bool) else node.value + 1
        elif op == "return-none":
            node.value = ast.Constant(None)
        return node


def mutants(source: str, lines: set[int]):
    """Yield (description, mutated_source), one mutation each."""
    base = ast.parse(source)
    for index, op in list(_sites(base, lines)):
        tree = copy.deepcopy(base)
        target = list(ast.walk(tree))[index]
        line = target.lineno
        tree = _Replace(target, op).visit(tree)
        yield f"line {line}: {op}", ast.unparse(ast.fix_missing_locations(tree))
