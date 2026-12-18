"""Record Python returns and unwinds under a resolved application directory."""

import json
import sys
import sysconfig
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from .values import contains_surrogate, exception_type, observed

MAX_TRACE_BYTES = 2 * 1024 * 1024
MAX_LOCATION_TEXT = 1024
TOOL_ID = 3
# Key order cannot affect byte length. Worker serialization still uses canonical order.
_EVENT_SIZE_ENCODER = json.JSONEncoder(allow_nan=False, separators=(",", ":"))


class Scope:
    def __init__(self, root):
        self.root = Path(root)
        paths = sysconfig.get_paths()
        self.excluded = {Path(paths[key]).resolve() for key in ("stdlib", "platstdlib", "purelib", "platlib")}
        self.excluded.add(Path(__file__).resolve().parent)
        self.source = lru_cache(maxsize=1024)(self._source)

    def _source(self, filename):
        if not Path(filename).is_absolute():
            return None
        path = Path(filename).resolve()
        if path.is_relative_to(self.root) and not any(path.is_relative_to(base) for base in self.excluded):
            return path.relative_to(self.root).as_posix()
        return None


@contextmanager
def capture(scope, max_events):
    monitor = sys.monitoring
    returned, unwound = monitor.events.PY_RETURN, monitor.events.PY_UNWIND
    trace = {"events": [], "issues": []}
    remaining_bytes = MAX_TRACE_BYTES
    stopped = False

    def stop(reason):
        nonlocal stopped
        trace["issues"].append(reason)
        stopped = True

    def record(frame, code, offset, kind, value):
        nonlocal remaining_bytes
        if stopped:
            return
        try:
            filename = code.co_filename
            path = scope.source(filename if type(filename) is str else str.__str__(filename))
            if path is None:
                return
            if len(trace["events"]) == max_events:
                stop("event limit reached")
                return
            line = next((line for start, end, line in code.co_lines() if start <= offset < end), None)
            if line is None:
                stop("missing source line for a scoped exit")
                return
            name = code.co_qualname
            if type(name) is not str:
                name = str.__str__(name)
            caller = frame.f_back
            caller_site = None
            if caller is not None:
                caller_code = caller.f_code
                caller_filename = caller_code.co_filename
                if type(caller_filename) is not str:
                    caller_filename = str.__str__(caller_filename)
                caller_path = scope.source(caller_filename)
                if caller_path is not None:
                    caller_name = caller_code.co_qualname
                    if type(caller_name) is not str:
                        caller_name = str.__str__(caller_name)
                    caller_site = [caller_path, caller_name, caller.f_lineno]
            location_text = len(path) + len(name)
            if caller_site is not None:
                location_text += len(caller_site[0]) + len(caller_site[1])
            if location_text > MAX_LOCATION_TEXT:
                stop("exit location exceeds capture limit")
                return
            event = {
                "file": path, "line": line, "function": name,
                "definition_line": code.co_firstlineno, "caller": caller_site, "kind": kind,
                "payload": exception_type(value) if kind == "raise" else observed(value),
            }
            encoded = _EVENT_SIZE_ENCODER.encode(event)
            # ASCII JSON always emits surrogate code points as lower-case escapes.
            # Only events with a possible escape need a location text scan.
            if r"\ud" in encoded and (
                contains_surrogate(path) or contains_surrogate(name)
                or (caller_site is not None and
                    (contains_surrogate(caller_site[0]) or contains_surrogate(caller_site[1])))
            ):
                stop("exit location contains a surrogate code point")
                return
            remaining_bytes -= len(encoded)
            if remaining_bytes < 0:
                stop("trace byte limit reached")
                return
            trace["events"].append(event)
        except Exception:
            # A recorder error should not propagate into the workload under observation.
            stop("recorder failed while snapshotting a scoped exit")

    def on_return(code, offset, value):
        record(sys._getframe(1), code, offset, "return", value)

    def on_unwind(code, offset, exception):
        record(sys._getframe(1), code, offset, "raise", exception)

    monitor.use_tool_id(TOOL_ID, "dependency-divergence-tracer")
    try:
        monitor.register_callback(TOOL_ID, returned, on_return)
        monitor.register_callback(TOOL_ID, unwound, on_unwind)
        monitor.set_events(TOOL_ID, returned | unwound)
        yield trace
        if monitor.get_events(TOOL_ID) != returned | unwound:
            trace["issues"].append("workload changed the tracer's monitoring events")
    finally:
        monitor.set_events(TOOL_ID, 0)
        monitor.register_callback(TOOL_ID, returned, None)
        monitor.register_callback(TOOL_ID, unwound, None)
        monitor.free_tool_id(TOOL_ID)
    if not trace["events"]:
        trace["issues"].append("no scoped Python exits captured; check --app-root and the workload")
