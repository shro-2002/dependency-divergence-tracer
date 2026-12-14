"""Run paired worker samples using the installed tracer. Requires NumPy 2.0.2."""

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = {
    "scalar_batch": {"size": 1500, "unit": "scalar calls", "expected_events": 1501},
    "json_ingestion": {"size": 512, "unit": "JSON records", "expected_events": 513},
    "numpy_solver": {"size": 48, "unit": "192 x 192 float64 solves", "expected_events": 49},
}


def sample(case, mode, profile=False):
    from divergence_tracer import recording, values
    from divergence_tracer.recording import MAX_TRACE_BYTES
    from divergence_tracer.values import canonical
    from divergence_tracer.worker import run

    if case == "numpy_solver":
        import numpy  # Load the dependency outside the timed worker call.

    import workloads  # Load the fixture outside the timed worker call.

    timings = {}
    if profile:
        # cProfile suppresses tracing inside sys.monitoring callbacks on 3.12.
        # Time the actual helper calls in separately instrumented processes.
        def instrument(module, name, label):
            original = getattr(module, name)
            counter = {"calls": 0, "total_ns": 0}
            timings[label] = counter

            def measured(*args):
                start = time.perf_counter_ns()
                try:
                    return original(*args)
                finally:
                    counter["total_ns"] += time.perf_counter_ns() - start
                    counter["calls"] += 1

            setattr(module, name, measured)

        if hasattr(recording, "_EVENT_SIZE_ENCODER"):
            instrument(recording._EVENT_SIZE_ENCODER, "encode", "event_serialization")
        else:
            instrument(recording, "canonical", "event_serialization")
        instrument(recording, "observed", "event_snapshot_including_serialization")
        instrument(values, "canonical", "snapshot_serialization")
    start = time.perf_counter_ns()
    result = run(str(ROOT), f"workloads:{case}", mode == "on", 2048)
    elapsed = time.perf_counter_ns() - start
    peak_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        peak_rss /= 1024
    trace = result["trace"]
    assert "snapshot" in result["output"], result["output"]
    if trace is not None:
        assert not trace["issues"], trace["issues"]
        assert len(trace["events"]) == CASES[case]["expected_events"], len(trace["events"])
    event_bytes = 0 if trace is None else sum(len(canonical(event)) for event in trace["events"])
    assert event_bytes <= MAX_TRACE_BYTES
    observation = {
        "wall_ms": elapsed / 1e6, "peak_rss_mib": peak_rss / 1024, "output": result["output"],
        "trace_event_bytes": event_bytes, "events": 0 if trace is None else len(trace["events"]),
        "trace_sha256": None if trace is None else hashlib.sha256(canonical(trace).encode()).hexdigest(),
    }
    if profile:
        observation["helper_timings"] = timings
    return observation


def stats(values):
    median = statistics.median(values)
    return {"median": median, "min": min(values), "max": max(values),
            "mad": statistics.median(abs(value - median) for value in values)}


def collect(profiles):
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    report = {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "architecture": platform.machine(),
        "logical_cpus": os.cpu_count(),
        "tracer": version("dependency-divergence-tracer"),
        "numpy": version("numpy"),
        "source_revision": os.getenv("C1_SOURCE_REVISION"),
        "runner_image": os.getenv("ImageVersion"),
        "pairs": 15,
        "discarded_warmup_pairs": 1,
        "cases": {},
    }
    if sys.platform == "darwin":
        report["cpu"] = subprocess.check_output(
            ["sysctl", "-n", "machdep.cpu.brand_string"], text=True
        ).strip()
    for case, details in CASES.items():
        pairs = []
        for index in range(report["pairs"] + report["discarded_warmup_pairs"]):
            order = ("off", "on") if index % 2 == 0 else ("on", "off")
            pair = {}
            for mode in order:
                command = [sys.executable, __file__, "--sample", case, mode]
                pair[mode] = json.loads(subprocess.check_output(command, env=env, timeout=20))
            assert pair["off"]["output"] == pair["on"]["output"], (case, index)
            if index:
                pairs.append(pair)
        off = [pair["off"]["wall_ms"] for pair in pairs]
        on = [pair["on"]["wall_ms"] for pair in pairs]
        traced_hashes = {pair["on"]["trace_sha256"] for pair in pairs}
        assert len(traced_hashes) == 1, (case, "nondeterministic trace")
        rss = {mode: [pair[mode]["peak_rss_mib"] for pair in pairs] for mode in ("off", "on")}
        report["cases"][case] = {
            **details,
            "samples": pairs,
            "off_ms": stats(off),
            "on_ms": stats(on),
            "paired_median_overhead_pct": statistics.median(
                (traced / plain - 1) * 100 for plain, traced in zip(off, on, strict=True)
            ),
            "paired_median_added_ms": statistics.median(
                traced - plain for plain, traced in zip(off, on, strict=True)
            ),
            "peak_rss_mib": {mode: stats(samples) for mode, samples in rss.items()},
            "paired_median_rss_increase_mib": statistics.median(
                on_rss - off_rss for off_rss, on_rss in zip(rss["off"], rss["on"], strict=True)
            ),
            "trace_event_bytes": pairs[0]["on"]["trace_event_bytes"],
            "trace_sha256": traced_hashes.pop(),
        }
        if profiles:
            command = [sys.executable, __file__, "--sample", case, "on", "--profile"]
            report["cases"][case]["profile"] = json.loads(
                subprocess.check_output(command, env=env, timeout=20)
            )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", nargs=2, metavar=("CASE", "MODE"))
    parser.add_argument("--profile", action="store_true", help="also collect a separate monitored profile")
    args = parser.parse_args()
    print(json.dumps(sample(*args.sample, profile=args.profile) if args.sample
                     else collect(args.profile), indent=2, allow_nan=False))
