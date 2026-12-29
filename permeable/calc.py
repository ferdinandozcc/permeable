"""Arithmetic on the figures a map records. Every number the tool shows that the map does not hold comes from here.

A calculation is a line of plain arithmetic over names, such as `(start + expansion - churned) / start * 100`.
Nothing else is run: no calls, no attributes, no other names.
"""
from __future__ import annotations

import ast
import operator

STEP = 0.1                                  # the last decimal a value is written to
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _tree(expression: str) -> ast.expr:
    try:
        tree = ast.parse(expression, mode="eval").body
    except SyntaxError as problem:
        raise ValueError(f"not arithmetic: {expression}") from problem
    for node in ast.walk(tree):
        plain = isinstance(node, (ast.BinOp, ast.UnaryOp, ast.Name, ast.Load, ast.USub, ast.UAdd, *OPS)) or (
            isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool))
        if not plain:
            raise ValueError(f"only + - * / and names are allowed: {expression}")
    return tree


def names_in(expression: str) -> set[str]:
    """The names a calculation uses. Raises ValueError when it is anything but plain arithmetic."""
    return {node.id for node in ast.walk(_tree(expression)) if isinstance(node, ast.Name)}


def evaluate(expression: str, values: dict[str, float]) -> float:
    def run(node: ast.expr) -> float:
        if isinstance(node, ast.Constant):
            return float(node.value)
        if isinstance(node, ast.Name):
            return float(values[node.id])
        if isinstance(node, ast.UnaryOp):
            return run(node.operand) if isinstance(node.op, ast.UAdd) else -run(node.operand)
        if isinstance(node, ast.BinOp):
            return OPS[type(node.op)](run(node.left), run(node.right))
        raise ValueError(f"only + - * / and names are allowed: {expression}")

    return run(_tree(expression))


def agrees(a: float, b: float) -> bool:
    """Two values are the same number when they are no more than half of the last written decimal apart.

    A value is written to one decimal, so the room is 0.05. Rounding each one first would call 74.64 and 74.66
    different numbers, and would depend on how a float happens to be stored.
    """
    return abs(a - b) <= STEP / 2 + 1e-9


def show(value: float | None, unit: str = "") -> str:
    """A value as a person would write it: one decimal for a percentage, whole numbers with commas otherwise."""
    if value is None:
        return "not set"
    if unit == "%":
        return f"{value:.1f} %"
    whole = abs(value - round(value)) < 1e-9
    text = f"{value:,.0f}" if whole else f"{value:,.1f}"
    return f"{text} {unit}".strip()


def span(days: float) -> str:
    """A number of days as a person would say it. Rounded to whole days first, then days up to two weeks, weeks up to
    two months, and months of thirty days after that. A rough way of saying it, never a measure."""
    if not 0 <= days < float("inf"):
        raise ValueError("a time to show is a number of days from 0 up")
    days = round(days)
    if days < 14:
        return "less than a day" if days < 1 else f"{days} day" + ("" if days == 1 else "s")
    if days < 60:
        return f"about {round(days / 7)} weeks"
    return f"about {round(days / 30)} months"


def way(baseline: float, target: float, now: float) -> int | None:
    """How much of the road from the baseline to the target is behind, as a whole percentage."""
    if None in (baseline, target, now) or target == baseline:
        return None
    return round((now - baseline) / (target - baseline) * 100)
