"""Compile reviewed scalar discrete equations into a bounded, non-code model.

This is a controller step interpreter, not a plant solver or paper parser.
A compiled model retains exact source anchors but does not prove that its
transcription, assumptions, or numerical parameters are scientifically correct.
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import keyword
import math
import operator
import re

from oeal.paper_source import validate_anchors, verify_source

Spec = dict
Dimension = tuple[int, int, int]  # A, V, s (scale is one, no unit conversion)
_DIMENSIONLESS = (0, 0, 0)
_BASE_UNITS = {
    "A": (1, 0, 0),
    "V": (0, 1, 0),
    "s": (0, 0, 1),
}
_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub,
           ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow}
_MAX_SYMBOLS = 128
_MAX_EXPR = 2048
_MAX_AST = 128
_MAX_DEPTH = 24
_MAX_POWER = 8
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z")
_SCHEMA = "oeal.algorithm-spec/1"


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
        .encode("utf-8")
    ).hexdigest()


def _fields(value, fields, label):
    if type(value) is not dict or set(value) != set(fields):
        raise ValueError(f"{label}: unexpected or missing fields")


def _mapping(value, label):
    if type(value) is not dict or len(value) > _MAX_SYMBOLS:
        raise ValueError(f"{label}: expected bounded mapping")
    return value


def _name(value):
    if not isinstance(value, str) or not _NAME.fullmatch(value) or keyword.iskeyword(value):
        raise ValueError(f"invalid identifier: {value!r}")
    return value


def _number(value):
    if type(value) not in (int, float):
        raise ValueError("expected a real numeric scalar")
    try:
        value = float(value)
    except OverflowError as exc:
        raise ValueError("nonfinite scalar") from exc
    if not math.isfinite(value):
        raise ValueError("nonfinite scalar")
    return value


def _string(value, label, max_len=1024):
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        raise ValueError(f"{label}: expected bounded nonempty string")
    return value


def _parse(text, label):
    _string(text, label, _MAX_EXPR)
    if not text.isascii():
        raise ValueError(f"{label}: expressions require ASCII symbols")
    try:
        node = ast.parse(text, mode="eval").body
    except (SyntaxError, RecursionError, ValueError) as exc:
        raise ValueError(f"{label}: invalid expression") from exc
    if sum(1 for _ in ast.walk(node)) > _MAX_AST:
        raise ValueError(f"{label}: expression too large")
    return node


def _power(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        sign = -1 if isinstance(node.op, ast.USub) else 1
        node = node.operand
    else:
        sign = 1
    if not isinstance(node, ast.Constant) or type(node.value) is not int:
        raise ValueError("power requires a literal integer exponent")
    exponent = sign * node.value
    if abs(exponent) > _MAX_POWER:
        raise ValueError("power exponent outside supported range")
    return exponent


def _dims(node, names, *, unit=False, depth=0):
    if depth > _MAX_DEPTH:
        raise ValueError("expression too deep")

    def visit(child):
        return _dims(child, names, unit=unit, depth=depth + 1)

    if isinstance(node, ast.Name):
        if node.id not in names:
            raise ValueError(f"unknown symbol: {node.id}")
        return names[node.id]
    if isinstance(node, ast.Constant):
        if unit and (type(node.value) is not int or node.value != 1):
            raise ValueError("only literal 1 is allowed in units")
        _number(node.value)
        return _DIMENSIONLESS
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)) and not unit:
        return visit(node.operand)
    if isinstance(node, ast.BinOp):
        left = visit(node.left)
        if isinstance(node.op, ast.Pow):
            exponent = _power(node.right)
            result = tuple(value * exponent for value in left)
        else:
            right = visit(node.right)
            if isinstance(node.op, (ast.Add, ast.Sub)) and not unit:
                if left != right:
                    raise ValueError("addition/subtraction dimensions differ")
                result = left
            elif isinstance(node.op, (ast.Div, ast.Mult)):
                sign = -1 if isinstance(node.op, ast.Div) else 1
                result = tuple(a + sign * b for a, b in zip(left, right, strict=True))
            else:
                raise ValueError("unsupported arithmetic")
        if any(abs(value) > 32 for value in result):
            raise ValueError("dimension exponent outside supported range")
        return result
    raise ValueError(f"unsupported expression syntax: {type(node).__name__}")


def _unit(text):
    return _dims(_parse(text, "unit"), _BASE_UNITS, unit=True)


def _dependencies(node):
    return tuple(sorted({item.id for item in ast.walk(node) if isinstance(item, ast.Name)}))


def _sort(equations, known):
    names = set(equations)
    for name, (_, dependencies) in equations.items():
        unknown = set(dependencies) - known - names
        if unknown:
            raise ValueError(f"{name}: unknown dependencies {sorted(unknown)}")
    ordered = []
    ready = set(known)
    while names:
        batch = sorted(name for name in names if set(equations[name][1]) <= ready)
        if not batch:
            raise ValueError(f"cyclic equation dependencies: {sorted(names)}")
        ordered.extend(batch)
        ready.update(batch)
        names.difference_update(batch)
    return ordered


def _interpret(node, env):
    if isinstance(node, ast.Name):
        return env[node.id]
    if isinstance(node, ast.Constant):
        return _number(node.value)
    if isinstance(node, ast.UnaryOp):
        result = _interpret(node.operand, env)
        return result if isinstance(node.op, ast.UAdd) else -result
    if isinstance(node, ast.BinOp):
        left = _interpret(node.left, env)
        right = _power(node.right) if isinstance(node.op, ast.Pow) else _interpret(node.right, env)
        try:
            return _number(_BINARY[type(node.op)](left, right))
        except (ZeroDivisionError, OverflowError) as exc:
            raise ValueError("singular or overflowing equation") from exc
    raise ValueError("unvalidated equation")


class CompiledAlgorithm:
    """A validated equation DAG; state is caller-owned and never mutated."""

    def __init__(self, description, inputs, parameters, initial, equations, outputs, updates):
        self._description = copy.deepcopy(description)
        self._inputs = frozenset(inputs)
        self._parameters = dict(parameters)
        self._initial = dict(initial)
        self._equations = tuple(equations)
        self._outputs = dict(outputs)
        self._updates = dict(updates)

    @property
    def description(self):
        return copy.deepcopy(self._description)

    @property
    def initial_state(self):
        return dict(self._initial)

    def step(self, inputs, state=None):
        """Evaluate one complete sample from old state; return a new state."""
        state = self.initial_state if state is None else state
        _fields(inputs, self._inputs, "step inputs")
        _fields(state, self._initial, "step state")
        env = {
            **self._parameters,
            **{name: _number(value) for name, value in inputs.items()},
            **{name: _number(value) for name, value in state.items()},
        }
        signals = {}
        for name, expr in self._equations:
            env[name] = signals[name] = _interpret(expr, env)
        return {
            "outputs": {name: env[signal] for name, signal in self._outputs.items()},
            "state": {name: env[signal] for name, signal in self._updates.items()},
            "signals": signals,
        }


def compile_model(spec: Spec, source: dict) -> CompiledAlgorithm:
    """Validate exact source binding, dimensions, and dependencies before interpretation."""
    verify_source(source)
    _fields(spec, ("schema", "id", "source_sha256", "period_s", "assumptions",
                   "inputs", "parameters", "states", "equations", "outputs", "updates"),
            "algorithm specification")
    if spec["schema"] != _SCHEMA or spec["source_sha256"] != source["source_sha256"]:
        raise ValueError("algorithm schema or source digest mismatch")
    if not isinstance(spec["id"], str) or not _ID.fullmatch(spec["id"]):
        raise ValueError("invalid model ID")
    period = _number(spec["period_s"])
    if period <= 0:
        raise ValueError("sample period must be positive")
    assumptions = spec["assumptions"]
    if type(assumptions) is not list or not assumptions or len(assumptions) > _MAX_SYMBOLS:
        raise ValueError("explicit assumptions required")
    for assumption in assumptions:
        _string(assumption, "assumption")

    dimensions = {}
    declarations = {}
    parameters = {}
    initial = {}

    def declare(name, unit):
        _name(name)
        if name in declarations:
            raise ValueError(f"duplicate variable: {name}")
        declarations[name] = unit
        dimensions[name] = _unit(unit)

    for name, unit in _mapping(spec["inputs"], "inputs").items():
        declare(name, unit)
    for name, item in _mapping(spec["parameters"], "parameters").items():
        _fields(item, ("unit", "value"), "parameter")
        declare(name, item["unit"])
        parameters[name] = _number(item["value"])
        if name == "period_s" and (item["unit"] != "s" or parameters[name] != period):
            raise ValueError("period_s parameter differs from the model clock")
    for name, item in _mapping(spec["states"], "states").items():
        _fields(item, ("unit", "initial"), "state")
        declare(name, item["unit"])
        initial[name] = _number(item["initial"])

    equations = {}
    records = {}
    known = set(dimensions)
    items = spec["equations"]
    if type(items) is not list or not items or len(items) > _MAX_SYMBOLS:
        raise ValueError("expected bounded nonempty equations")
    for item in items:
        _fields(item, ("name", "unit", "expr", "anchor"), "equation")
        name = item["name"]
        declare(name, item["unit"])
        expr = _parse(item["expr"], name)
        equations[name] = (expr, _dependencies(expr))
        records[name] = copy.deepcopy(item)
    validate_anchors(source, (item["anchor"] for item in items))
    if len(declarations) > _MAX_SYMBOLS:
        raise ValueError("too many declared variables")
    ordered = _sort(equations, known)
    for name in ordered:
        expr, deps = equations[name]
        if _dims(expr, dimensions) != dimensions[name]:
            raise ValueError(f"{name}: expression unit differs from declared unit")
        records[name]["dependencies"] = list(deps)

    outputs = _mapping(spec["outputs"], "outputs")
    if not outputs:
        raise ValueError("at least one output is required")
    for name, signal in outputs.items():
        _name(name)
        _name(signal)
        if signal not in equations or (name in declarations and name != signal):
            raise ValueError(f"invalid output binding: {name}")
    updates = _mapping(spec["updates"], "updates")
    if set(updates) != set(initial):
        raise ValueError("expected exactly one update per old-state variable")
    for state_name, signal in updates.items():
        _name(signal)
        if signal not in equations or dimensions[signal] != dimensions[state_name]:
            raise ValueError(f"invalid next-state binding: {state_name}")

    description = {
        "schema": "oeal.generated-algorithm/1",
        "id": spec["id"],
        "spec_sha256": _digest(spec),
        "source_sha256": source["source_sha256"],
        "source_manifest_sha256": _digest(source),
        "source_kind": source["source_kind"],
        "citation": source["citation"],
        "period_s": period,
        "assumptions": assumptions,
        "inputs": spec["inputs"],
        "parameters": spec["parameters"],
        "states": spec["states"],
        "equations": [records[name] for name in ordered],
        "outputs": outputs,
        "updates": updates,
        "state_update": "simultaneous_from_old_state",
        "scientific_validation": "not_independently_validated",
    }
    return CompiledAlgorithm(description, spec["inputs"], parameters, initial,
                             [(name, equations[name][0]) for name in ordered], outputs, updates)
