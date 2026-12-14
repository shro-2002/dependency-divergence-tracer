"""Compare results and report the first differing consumer exit per workload."""

import json
import subprocess
import sys
from itertools import zip_longest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def encoded(result):
    return json.dumps(result, sort_keys=True, allow_nan=False)


def first_difference(before, after):
    for old, new in zip_longest(before, after):
        if encoded(old) != encoded(new):
            return {"before": old, "after": new}
    return None


def replay(python, version):
    subprocess.run(
        [python, "-m", "unittest", "-v", "test_consumer"],
        cwd=ROOT, stdout=sys.stderr, stderr=sys.stderr, check=True,
    )
    plain = json.loads(subprocess.check_output([python, "worker.py"], cwd=ROOT))
    traced = json.loads(subprocess.check_output([python, "worker.py", "--trace"], cwd=ROOT))
    expected_python = (ROOT / ".python-version").read_text().strip()
    for run in (plain, traced):
        if run["numpy"] != version or run["python"] != expected_python:
            raise RuntimeError(f"unexpected versions: NumPy {run['numpy']}, Python {run['python']}")
    if plain["cases"].keys() != traced["cases"].keys():
        raise RuntimeError("different workload sets between tracing modes")
    return plain, traced


def compare(old, new):
    old_plain, old_trace = old
    new_plain, new_trace = new
    if old_plain["cases"].keys() != new_plain["cases"].keys():
        raise RuntimeError("different workload sets between dependency versions")

    cases = {}
    for name, old_case in old_plain["cases"].items():
        new_case = new_plain["cases"][name]
        old_observed = old_trace["cases"][name]
        new_observed = new_trace["cases"][name]
        before, after = old_case["result"], new_case["result"]
        cases[name] = {
            "outputs": {"before": before, "after": after},
            "output_changed": encoded(before) != encoded(after),
            "parity": {"before": encoded(before) == encoded(old_observed["result"]),
                       "after": encoded(after) == encoded(new_observed["result"])},
            "first_difference": first_difference(old_observed["events"], new_observed["events"]),
            "traces": {"before": old_observed["events"], "after": new_observed["events"]},
        }
    return {
        "environments": {
            label: {key: run[key] for key in ("python", "numpy", "platform")}
            for label, run in (("before", old_plain), ("after", new_plain))
        },
        "smoke_tests_passed": {"before": True, "after": True},
        "cases": cases,
    }


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: compare.py BASELINE_PYTHON UPGRADED_PYTHON")

    old = replay(sys.argv[1], "1.26.4")
    new = replay(sys.argv[2], "2.0.2")
    report = compare(old, new)
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    if not all(all(case["parity"].values()) for case in report["cases"].values()):
        raise SystemExit("application results changed under monitoring")


if __name__ == "__main__":
    main()
