"""Domain- and optimizer-agnostic runtime probes for NERFAudit.

Pure Python standard library with duck-typed support for Python lists/scalars, NumPy arrays,
PyTorch tensors, JAX arrays, and custom numeric containers (zero hard ML dependencies).
"""
from __future__ import annotations

import ast
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

_COPY_IGNORE = frozenset((".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache"))


def _unwrap_array_like(values: object) -> object:
    obj: Any = values
    if hasattr(obj, "detach") and callable(obj.detach):
        obj = obj.detach()
    if hasattr(obj, "cpu") and callable(obj.cpu):
        obj = obj.cpu()
    if hasattr(obj, "tolist") and callable(obj.tolist):
        obj = obj.tolist()
    return obj


def _to_flat_floats(values: object) -> list[float]:
    """Flatten a scalar, nested list/tuple, NumPy array, or framework tensor into Python floats."""
    unwrapped = _unwrap_array_like(values)
    out: list[float] = []

    def _walk(item: Any) -> None:
        if isinstance(item, bool):
            out.append(1.0 if item else 0.0)
        elif isinstance(item, (int, float)):
            out.append(float(item))
        elif isinstance(item, (list, tuple)):
            for elem in item:
                _walk(elem)
        elif hasattr(item, "item") and callable(item.item):
            _walk(item.item())
        else:
            raise TypeError(f"Unsupported non-numeric element of type {type(item).__name__}")

    _walk(unwrapped)
    return out


def _canonical_fingerprint(value: Any) -> tuple[str, bool, bool]:
    """Return (stable_signature, is_empty_container, has_non_finite_number)."""
    unwrapped = _unwrap_array_like(value)
    has_non_finite = False

    def _normalize(obj: Any) -> Any:
        nonlocal has_non_finite
        if obj is None or isinstance(obj, (bool, str)):
            return obj
        if isinstance(obj, int):
            return obj
        if isinstance(obj, float):
            if not math.isfinite(obj):
                has_non_finite = True
                return "NaN" if math.isnan(obj) else ("+Inf" if obj > 0 else "-Inf")
            return obj
        if isinstance(obj, dict):
            return {str(k): _normalize(v) for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))}
        if isinstance(obj, (list, tuple)):
            return [_normalize(v) for v in obj]
        if isinstance(obj, (set, frozenset)):
            return sorted((_normalize(v) for v in obj), key=repr)
        if hasattr(obj, "item") and callable(obj.item):
            return _normalize(obj.item())
        return repr(obj)

    norm = _normalize(unwrapped)
    is_empty = isinstance(norm, (str, list, dict)) and len(norm) == 0
    sig = json.dumps(norm, sort_keys=True, default=repr)
    return sig, is_empty, has_non_finite


def check_output_non_degeneracy(fn: Callable[[Any], Any], distinct_inputs: list[Any]) -> dict[str, Any]:
    """Probe a general function across distinct inputs to catch constant, None, empty, or NaN stubs."""
    if len(distinct_inputs) < 2:
        raise ValueError("distinct_inputs must contain at least 2 distinct inputs")

    outputs = [fn(inp) for inp in distinct_inputs]
    sigs: list[str] = []
    all_none = True
    all_empty = True
    any_non_finite = False

    for out in outputs:
        if out is not None:
            all_none = False
        sig, is_empty, has_nf = _canonical_fingerprint(out)
        sigs.append(sig)
        if not is_empty:
            all_empty = False
        if has_nf:
            any_non_finite = True

    unique_count = len(set(sigs))
    reasons: list[str] = []
    if all_none:
        reasons.append("all_outputs_none")
    if all_empty and not all_none:
        reasons.append("all_outputs_empty")
    if any_non_finite:
        reasons.append("non_finite_output")
    if unique_count == 1:
        reasons.append("constant_across_distinct_inputs")

    degenerate = bool(reasons)
    return {
        "passed": not degenerate,
        "degenerate": degenerate,
        "reasons": reasons,
        "n_inputs": len(distinct_inputs),
        "unique_outputs": unique_count,
    }


def _find_target_function(tree: ast.AST, func_name: str) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    parts = [p for p in func_name.split(".") if p]
    if len(parts) == 1:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == parts[0]:
                return node
        return None
    cls_name, meth_name = parts[-2], parts[-1]
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls_name:
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name == meth_name:
                    return item
    return None


def _mutate_function_to_return_none(src: str, func_name: str) -> str:
    tree = ast.parse(src)
    node = _find_target_function(tree, func_name)
    if node is None:
        raise ValueError(f"Function `{func_name}` not found")
    if not node.body or node.end_lineno is None:
        raise ValueError(f"Function `{func_name}` has no replaceable body lines")

    lines = src.splitlines(keepends=True)
    first_body_line = node.body[0].lineno
    end_line = node.end_lineno
    body_raw = lines[first_body_line - 1]
    indent_len = len(body_raw) - len(body_raw.lstrip(" \t"))
    indent = body_raw[:indent_len] if indent_len > 0 else "    "

    mutated_lines = (
        lines[: first_body_line - 1]
        + [f"{indent}return None\n"]
        + lines[end_line:]
    )
    mutated_src = "".join(mutated_lines)
    ast.parse(mutated_src)
    return mutated_src


def _copy_isolated_workspace(src_dir: Path, dst_dir: Path) -> None:
    def _ignore_fn(_cur: str, names: list[str]) -> set[str]:
        return {n for n in names if n in _COPY_IGNORE or n.endswith(".egg-info")}

    shutil.copytree(src_dir, dst_dir, ignore=_ignore_fn, dirs_exist_ok=True)


def probe_test_mutation_kill(
    target_file: Path,
    func_name: str,
    test_cmd: list[str],
    cwd: Path | None = None,
    timeout_s: int = 30,
) -> dict[str, Any]:
    """Replace ONLY `func_name` body with `return None` in an isolated temp copy and verify tests fail.

    Never mutates the user's real file on disk. If `test_cmd` still exits 0 on the gutted mutant,
    flags a Potemkin / zero-signal test suite.
    """
    if not test_cmd:
        raise ValueError("test_cmd must be a non-empty command list")
    target = Path(target_file).resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Target file not found: {target}")

    base_cwd = Path(cwd).resolve() if cwd is not None else target.parent
    orig_src = target.read_text(encoding="utf-8")
    mutated_src = _mutate_function_to_return_none(orig_src, func_name)

    with tempfile.TemporaryDirectory(prefix="nerfaudit_mut_") as tmp_dir:
        tmp_root = Path(tmp_dir) / "workspace"
        _copy_isolated_workspace(base_cwd, tmp_root)

        try:
            rel_target = target.relative_to(base_cwd)
            mut_target = tmp_root / rel_target
        except ValueError:
            mut_target = tmp_root / target.name

        mut_target.parent.mkdir(parents=True, exist_ok=True)
        mut_target.write_text(mutated_src, encoding="utf-8")

        base_str = str(base_cwd)
        tmp_str = str(tmp_root)
        rewritten_cmd = [arg.replace(base_str, tmp_str) for arg in test_cmd]

        env = dict(os.environ)
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{tmp_str}{os.pathsep}{existing_pp}" if existing_pp else tmp_str

        timed_out = False
        rc = -1
        try:
            proc = subprocess.run(
                rewritten_cmd,
                cwd=str(tmp_root),
                env=env,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout_s,
                check=False,
            )
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            rc = -1

    mutant_killed = (not timed_out) and (rc != 0)
    potemkin = (not timed_out) and (rc == 0)
    return {
        "passed": mutant_killed,
        "mutant_killed": mutant_killed,
        "potemkin_suspected": potemkin,
        "timed_out": timed_out,
        "returncode": rc,
        "target_file": str(target),
        "func_name": func_name,
    }


def probe_executed_lines(
    callable_fn: Callable[[], Any],
    target_file: Path,
    changed_lines: set[int],
) -> dict[str, Any]:
    """Trace line execution via stdlib `sys.settrace` to verify changed production lines actually execute."""
    target_real = os.path.realpath(str(Path(target_file).resolve()))
    executed: set[int] = set()

    def _tracer(frame: Any, event: str, _arg: Any) -> Any:
        if event == "call":
            if os.path.realpath(frame.f_code.co_filename) == target_real:
                return _tracer
            return None
        if event == "line":
            if os.path.realpath(frame.f_code.co_filename) == target_real:
                executed.add(int(frame.f_lineno))
        return _tracer

    prev_trace = sys.gettrace()
    sys.settrace(_tracer)
    try:
        callable_fn()
    finally:
        sys.settrace(prev_trace)

    changed_sorted = sorted(int(ln) for ln in changed_lines)
    changed_set = set(changed_sorted)
    hit_lines = sorted(changed_set & executed)
    missed_lines = sorted(changed_set - executed)
    hit_rate = (len(hit_lines) / len(changed_set)) if changed_set else 1.0
    passed = (len(changed_set) == 0) or (len(hit_lines) > 0)

    return {
        "passed": passed,
        "target_file": str(Path(target_file).resolve()),
        "changed_lines": changed_sorted,
        "hit_lines": hit_lines,
        "missed_lines": missed_lines,
        "hit_rate": round(hit_rate, 4),
    }


def check_parameter_update_liveness(
    params_before: dict[str, object],
    params_after: dict[str, object],
    atol: float = 0.0,
) -> dict[str, Any]:
    """Framework- and optimizer-agnostic parameter-delta liveness check.

    Works identically for pure Python lists/floats, NumPy arrays, PyTorch tensors, JAX arrays,
    and any optimizer or custom update rule (SGD, Adam, AdamW, Muon, Lion, RMSprop, etc.).
    """
    frozen_params: list[str] = []
    non_finite_params: list[str] = []
    missing_params: list[str] = []
    shape_mismatch_params: list[str] = []
    per_param: dict[str, dict[str, Any]] = {}

    for name in sorted(params_before.keys()):
        if name not in params_after:
            missing_params.append(name)
            continue
        before_vals = _to_flat_floats(params_before[name])
        after_vals = _to_flat_floats(params_after[name])
        if len(before_vals) != len(after_vals):
            shape_mismatch_params.append(name)
            per_param[name] = {
                "count_before": len(before_vals),
                "count_after": len(after_vals),
                "shape_mismatch": True,
                "frozen": False,
                "non_finite": False,
            }
            continue

        has_nf = any((not math.isfinite(v)) for v in before_vals) or any((not math.isfinite(v)) for v in after_vals)
        if has_nf:
            non_finite_params.append(name)
            per_param[name] = {
                "count": len(after_vals),
                "max_abs_delta": None,
                "l2_delta": None,
                "frozen": False,
                "non_finite": True,
            }
            continue

        deltas = [abs(a - b) for a, b in zip(after_vals, before_vals)]
        max_abs_delta = max(deltas) if deltas else 0.0
        l2_delta = math.sqrt(sum(d * d for d in deltas))
        is_frozen = (len(after_vals) == 0) or (max_abs_delta <= atol)
        if is_frozen:
            frozen_params.append(name)
        per_param[name] = {
            "count": len(after_vals),
            "max_abs_delta": max_abs_delta,
            "l2_delta": l2_delta,
            "frozen": is_frozen,
            "non_finite": False,
        }

    passed = not (frozen_params or non_finite_params or missing_params or shape_mismatch_params)
    return {
        "passed": passed,
        "checked_params": len(params_before),
        "atol": atol,
        "frozen_params": frozen_params,
        "non_finite_params": non_finite_params,
        "missing_params": missing_params,
        "shape_mismatch_params": shape_mismatch_params,
        "per_param": per_param,
    }


def check_array_non_degeneracy(name: str, values: object) -> dict[str, Any]:
    """Framework-agnostic check flagging empty, all-zero, zero-variance constant, or NaN/Inf arrays."""
    vals = _to_flat_floats(values)
    reasons: list[str] = []
    if not vals:
        reasons.append("empty")
        return {
            "passed": False,
            "name": name,
            "count": 0,
            "reasons": reasons,
            "min": None,
            "max": None,
            "variance": None,
        }

    if any(not math.isfinite(v) for v in vals):
        reasons.append("non_finite")
        return {
            "passed": False,
            "name": name,
            "count": len(vals),
            "reasons": reasons,
            "min": None,
            "max": None,
            "variance": None,
        }

    min_v = min(vals)
    max_v = max(vals)
    mean_v = sum(vals) / len(vals)
    var_v = sum((v - mean_v) ** 2 for v in vals) / len(vals)

    if all(v == 0.0 for v in vals):
        reasons.append("all_zero")
    if len(vals) >= 2 and min_v == max_v:
        reasons.append("constant_zero_variance")

    return {
        "passed": len(reasons) == 0,
        "name": name,
        "count": len(vals),
        "reasons": reasons,
        "min": min_v,
        "max": max_v,
        "variance": var_v,
    }
