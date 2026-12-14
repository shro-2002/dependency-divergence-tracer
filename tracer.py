"""Capture consumer function exits in CPython 3.12."""

import json
import sys
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
CONSUMER = ROOT / "consumer"
MONITOR_ID = 3  # An unreserved CPython monitoring ID in the dedicated worker.


def snapshot(value):
    """Copy small, finite results into a version-stable JSON representation."""
    if isinstance(value, np.generic) or type(value) is np.ndarray:
        if value.dtype.kind not in "biuf" or value.dtype.itemsize > 8:
            raise TypeError(f"unsupported NumPy dtype: {value.dtype}")
        return {
            "kind": "array" if type(value) is np.ndarray else "scalar",
            "dtype": value.dtype.str,
            "shape": list(value.shape),
            "value": value.tolist(),
        }
    if type(value) is dict and all(type(key) is str for key in value):
        return {key: snapshot(item) for key, item in value.items()}
    if value is None or type(value) in (bool, int, float, str):
        return value
    raise TypeError(f"unsupported value type: {type(value).__qualname__}")


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


@contextmanager
def capture():
    """Record results and escaping exceptions without rewriting consumer code."""
    monitor = sys.monitoring
    returned = monitor.events.PY_RETURN
    unwound = monitor.events.PY_UNWIND
    events = []
    capture_errors = []
    source_paths = {}

    def record(code, offset, kind, value):
        filename = code.co_filename
        if filename not in source_paths:
            # Imported consumer code has an absolute filename in this harness.
            path = Path(filename)
            source_paths[filename] = (
                path.relative_to(ROOT).as_posix()
                if path.is_relative_to(CONSUMER)
                else None
            )
        relative_path = source_paths[filename]
        if relative_path is None:
            return
        line = next((line for start, end, line in code.co_lines() if start <= offset < end), None)
        try:
            if line is None:
                raise ValueError(f"missing source line for bytecode offset {offset}")
            if kind == "raise":
                error_type = type(value)
                payload = f"{error_type.__module__}.{error_type.__qualname__}"
            else:
                payload = snapshot(value)
            event = {"file": relative_path, "function": code.co_qualname,
                     "line": line, "kind": kind, "value": payload}
            canonical(event)  # Reject nonfinite results without throwing into the application.
            events.append(event)
        except (ValueError, TypeError) as error:
            capture_errors.append(f"{relative_path}:{line}: {error}")

    def on_return(code, offset, value):
        record(code, offset, "return", value)

    def on_unwind(code, offset, exception):
        record(code, offset, "raise", exception)

    monitor.use_tool_id(MONITOR_ID, "dependency-divergence")
    try:
        monitor.register_callback(MONITOR_ID, returned, on_return)
        monitor.register_callback(MONITOR_ID, unwound, on_unwind)
        monitor.set_events(MONITOR_ID, returned | unwound)
        yield events
    finally:
        monitor.set_events(MONITOR_ID, 0)
        monitor.register_callback(MONITOR_ID, returned, None)
        monitor.register_callback(MONITOR_ID, unwound, None)
        monitor.free_tool_id(MONITOR_ID)
    if capture_errors:
        raise ValueError("incomplete trace: " + "; ".join(capture_errors))
