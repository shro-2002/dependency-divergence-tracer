"""Screen benchmark timing and enforce parity and resource gates."""

import json
import sys
from pathlib import Path

BUDGETS = {"scalar_batch": (15, None), "json_ingestion": (15, None), "numpy_solver": (5, 35)}


def evaluate(report):
    assert report["pairs"] >= 15 and set(report["cases"]) == set(BUDGETS)
    limits = {}
    for name, (absolute, relative) in BUDGETS.items():
        row = report["cases"][name]
        assert len(row["samples"]) == report["pairs"]
        for pair in row["samples"]:
            assert pair["on"]["output"] == pair["off"]["output"]
            assert pair["on"]["events"] == row["expected_events"]
            assert 0 < pair["on"]["trace_event_bytes"] <= 2 * 1024 * 1024
        limits[name] = {
            "added_ms": row["paired_median_added_ms"] <= absolute,
            "relative": relative is None or row["paired_median_overhead_pct"] <= relative,
            "peak_rss": row["peak_rss_mib"]["on"]["max"] <= 128,
            "peak_rss_increase": row["paired_median_rss_increase_mib"] <= 16,
        }
    return {
        "workloads": limits,
        "timing_screen_passed": all(row["added_ms"] and row["relative"] for row in limits.values()),
        "resource_gate_passed": all(row["peak_rss"] and row["peak_rss_increase"] for row in limits.values()),
    }


if __name__ == "__main__":
    result = evaluate(json.loads(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(result, indent=2))
    if not result["resource_gate_passed"]:
        sys.exit(1)
