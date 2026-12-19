"""Safe AST-based calculator tool for AgentOS."""

import ast
import math
import operator
from typing import Any


_BINARY_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS = {
    "abs": abs,
    "round": round,
    "min": min,
    "max": max,
    "sum": sum,
    "sqrt": math.sqrt,
}


def _eval_node(node: ast.AST) -> float | int:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        raise ValueError(f"Unsupported constant: {node.value!r}")
    if isinstance(node, ast.BinOp):
        op_type = type(node.op)
        if op_type not in _BINARY_OPS:
            raise ValueError(f"Unsupported operator: {op_type.__name__}")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if op_type is ast.Pow and abs(right) > 1000:
            raise ValueError("Exponent too large (max 1000)")
        return _BINARY_OPS[op_type](left, right)
    if isinstance(node, ast.UnaryOp):
        op_type = type(node.op)
        if op_type not in _UNARY_OPS:
            raise ValueError(f"Unsupported unary operator: {op_type.__name__}")
        return _UNARY_OPS[op_type](_eval_node(node.operand))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in _SAFE_FUNCS:
            raise ValueError("Only basic math functions (abs, round, min, max, sum, sqrt) are allowed.")
        if node.keywords:
            raise ValueError("Keyword arguments are not supported.")
        args = [_eval_node(arg) for arg in node.args]
        if node.func.id == "sum":
            return sum(args)
        return _SAFE_FUNCS[node.func.id](*args)
    if isinstance(node, (ast.List, ast.Tuple)):
        # Only valid inside sum([...]) etc.; handled by ast.Call if needed
        raise ValueError("Pass numbers directly as function arguments, e.g. sum(10, 20, 30).")
    raise ValueError(f"Unsupported expression element: {type(node).__name__}")


def calculate(expression: str) -> dict[str, Any]:
    """Safely evaluate a mathematical expression and return structured output."""
    if not isinstance(expression, str) or not expression.strip():
        return {
            "ok": False,
            "expression": expression,
            "result": None,
            "error": "Expression must be a non-empty string.",
        }

    expr = expression.strip()
    if len(expr) > 300:
        return {
            "ok": False,
            "expression": expr[:50] + "...",
            "result": None,
            "error": "Expression exceeds maximum length of 300 characters.",
        }

    try:
        tree = ast.parse(expr, mode="eval")
        result = _eval_node(tree)
        if isinstance(result, float) and result.is_integer():
            result = int(result)
        return {
            "ok": True,
            "expression": expr,
            "result": result,
            "error": None,
        }
    except ZeroDivisionError:
        return {
            "ok": False,
            "expression": expr,
            "result": None,
            "error": "Division by zero is not allowed.",
        }
    except Exception as exc:
        return {
            "ok": False,
            "expression": expr,
            "result": None,
            "error": f"Invalid mathematical expression: {exc}",
        }
