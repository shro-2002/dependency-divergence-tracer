"""Run one trusted workload once, in the selected dependency environment."""

import importlib
import platform
import sys
from pathlib import Path
from types import AsyncGeneratorType, CoroutineType, GeneratorType

from .recording import Scope, capture
from .values import canonical, contains_surrogate, exception_type, observed


def failure(stage, error, scope):
    location = None
    traceback = BaseException.__traceback__.__get__(error)
    while traceback is not None:
        code = traceback.tb_frame.f_code
        path = scope.source(str.__str__(code.co_filename))
        name = str.__str__(code.co_qualname)
        if (path is not None and len(path) + len(name) <= 1024
                and not contains_surrogate(path) and not contains_surrogate(name)):
            location = {"file": path, "line": traceback.tb_lineno, "function": name}
        traceback = traceback.tb_next
    return {"stage": stage, "location": location, **exception_type(error)}


def run(root, entry, traced, max_events):
    scope = Scope(root)
    sys.path.insert(0, root)
    module, name = entry.split(":")
    try:
        workload = getattr(importlib.import_module(module), name)
        if not callable(workload):
            return {"error": {"stage": "load workload", "message": "entry point must be callable"}}
    except BaseException as error:
        diagnostic = failure("load workload", error, scope)
        diagnostic["hint"] = "check --workload and the environment's installed dependencies"
        return {"error": diagnostic}

    def invoke():
        try:
            return {"value": workload()}
        except BaseException as error:
            return {"error": failure("execute workload", error, scope)}

    if traced:
        with capture(scope, max_events) as trace:
            result = invoke()
    else:
        result = invoke()
        trace = None
    if "error" in result:
        return result
    value = result["value"]
    kind = type(value)
    if kind is CoroutineType or kind is AsyncGeneratorType or kind is GeneratorType:
        return {"error": {"stage": "execute workload", "message": "entry point must return synchronously"}}
    return {"output": observed(value), "trace": trace}


def main():
    root, entry, mode, max_events, destination = sys.argv[1:]
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 12):
        result = {"error": {"stage": "validate interpreter", "message": "CPython 3.12 is required"}}
    else:
        result = run(root, entry, mode == "traced", int(max_events))
    result["python"] = platform.python_version()
    Path(destination).write_text(canonical(result), encoding="utf-8")
