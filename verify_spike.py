"""Check the report against the predictions committed in CASES.md."""

import json
import sys
from pathlib import Path


def require(condition, detail):
    if not condition:
        raise SystemExit(f"FAIL: {detail}")


def typed(kind, dtype, shape, value, byte_order):
    return {"kind": kind, "dtype": byte_order + dtype, "shape": shape, "value": value}


def verify(report):
    runs = report["environments"]
    require(runs["before"]["numpy"] == "1.26.4", "baseline NumPy version")
    require(runs["after"]["numpy"] == "2.0.2", "upgrade NumPy version")
    require(all(run["python"] == "3.12.13" for run in runs.values()), "Python version")
    require(runs["before"]["platform"] == runs["after"]["platform"], "same platform")
    require(report["smoke_tests_passed"] == {"before": True, "after": True}, "smoke tests")

    # The paired wheels run on the same host. NumPy dtypes record its byte order.
    order = "<" if sys.byteorder == "little" else ">"
    count64 = typed("scalar", "f8", [], 16_777_217.0, order)
    count32 = typed("scalar", "f4", [], 16_777_216.0, order)
    vectors = typed("array", "f8", [2, 2], [[4.0, 4.0], [4.0, 4.0]], order)
    matrices = typed("array", "f8", [2, 2, 2],
                     [[[4.0, 8.0], [4.0, 8.0]], [[2.0, 4.0], [2.0, 4.0]]], order)
    vector = typed("array", "f8", [2], [4.0, 4.0], order)
    readings = typed("array", "i8", [3], [2, 4, 8], order)
    requested = {"route": "requested", "readings": readings}
    fallback = {"route": "fallback", "readings": readings}
    expected = {
        "promotion": (count64, count32, "calibration.py", "calibrate", "return"),
        "solve": (vectors, matrices, "solver.py", "solve_signals", "return"),
        "copy": (requested, fallback, "ingestion.py", "materialize", "raise"),
        "promotion-control": (count64, count64, None, None, None),
        "solve-control": (vector, vector, None, None, None),
        "copy-control": (requested, requested, None, None, None),
    }
    require(report["cases"].keys() == expected.keys(), "six planned cases")
    for name, (baseline, upgrade, source, function, kind) in expected.items():
        case = report["cases"][name]
        require(case["outputs"] == {"before": baseline, "after": upgrade}, f"{name} outputs")
        require(case["output_changed"] is (source is not None), f"{name} output change")
        require(case["parity"] == {"before": True, "after": True}, f"{name} trace parity")
        delta = case["first_difference"]
        if source is None:
            require(delta is None and case["traces"]["before"] == case["traces"]["after"],
                    f"{name} false alarm")
            continue
        require(delta is not None, f"{name} missing divergence")
        for label, event_kind in (("before", "return"), ("after", kind)):
            event = delta[label]
            require(event is not None, f"{name} missing {label} exit")
            observed_site = (event["file"], event["line"], event["function"], event["kind"])
            require(observed_site == (f"consumer/{source}", 7, function, event_kind),
                    f"{name} {label} exit location or kind")
            require(event == case["traces"][label][0], f"{name} {label} exit order")
        if kind == "raise":
            require(delta["after"]["value"] == "builtins.ValueError", "copy exception type")
    print("PASS: 3/3 detections and localizations, 0/3 control alarms, 12/12 parity checks")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_spike.py REPORT.json")
    verify(json.loads(Path(sys.argv[1]).read_text()))
