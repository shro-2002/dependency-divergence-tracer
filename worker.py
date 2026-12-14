"""Replay deterministic fixtures once in one dependency environment."""

import argparse
import platform

import numpy as np

from fixtures import CASES
from tracer import canonical, capture, snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trace", action="store_true")
    args = parser.parse_args()

    cases = {}
    for name, workload in CASES.items():
        events = []
        if args.trace:
            with capture() as events:
                result = workload()
            if not events:
                raise RuntimeError(f"{name}: no consumer exits captured")
        else:
            result = workload()
        cases[name] = {"result": snapshot(result), "events": events}

    print(canonical({
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": f"{platform.system()}-{platform.machine()}",
        "cases": cases,
    }))


if __name__ == "__main__":
    main()
