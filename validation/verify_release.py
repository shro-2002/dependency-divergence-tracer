"""Verify the migration oracles and render each retained comparison twice."""

import json
import subprocess
import sys
from pathlib import Path

PANDAS = {
    "inferred_dtype": ("object", "str", 7),
    "explicit_dtype": ("object", "object", None),
    "missing_after_cast": (False, True, 16),
    "missing_without_cast": (True, True, None),
    "shallow_copy_mutation": (99, 10, 28),
    "deep_copy_mutation": (10, 10, None),
}


def read(path):
    return json.loads(path.read_bytes())


def verify_migrations(directory):
    for case, (before, after, line) in PANDAS.items():
        report = read(directory / f"pandas-{case}.json")
        assert report["status"] == ("changed" if line else "unchanged"), case
        assert report["output_changed"] is bool(line), case
        assert_parity(report)
        for side, expected in (("before", before), ("after", after)):
            snapshot = report["environments"][side]["runs"]["plain"]["output"]["snapshot"]
            assert type(snapshot["value"]) is type(expected) and snapshot["value"] == expected, case
        difference = report["first_exit_difference"]
        if line:
            assert difference["kind"] == "aligned_exit", case
            for side in ("before", "after"):
                exit_site = difference[side]
                assert (exit_site["file"], exit_site["line"], exit_site["function"]) == ("workloads.py", line, case)
        else:
            assert difference is None, case

    raw = read(directory / "pandas-raw_nullable_series.json")
    assert raw["status"] == "incomplete" and raw["output_changed"] is None
    for environment in raw["environments"].values():
        assert environment["parity"] is None
        for mode in ("plain", "traced"):
            assert "Series" in environment["runs"][mode]["output"]["unsupported"]

    for case in ("wkb_with_missing", "wkb_without_missing", "reported_hex_control"):
        report = read(directory / f"geopandas-{case}.json")
        verify_geopandas_control(report, case)

    verify_geopandas_failure(read(directory / "geopandas-reported_hex_with_missing.json"))


def verify_geopandas_control(report, case):
    assert report["status"] == "incomplete" and report["output_changed"] is False, case
    assert set(report["environments"]) == {"before", "after"}, case
    assert_parity(report)
    expected = ({"type": "tuple", "items": [{"type": "bool", "value": False}]}
                if case == "reported_hex_control" else {"type": "none"})
    for side, environment in report["environments"].items():
        runs = environment["runs"]
        assert runs["plain"]["output"]["snapshot"] == expected, (case, side)
        trace = runs["traced"]["trace"]
        assert trace["events"] and not trace["issues"], (case, side, "missing or degraded trace")
        assert any(
            event["payload"].get("unsupported") == "unsupported value type GeoSeries"
            for event in trace["events"]
        ), (case, side, "expected a scoped GeoSeries return")
    difference = report["first_exit_difference"]
    assert difference is not None and difference["kind"] == "sequence", case
    index = difference["index"]
    assert type(index) is int and index >= 0, case
    identities = {}
    for side, environment in report["environments"].items():
        events = environment["runs"]["traced"]["trace"]["events"]
        assert difference[side] == (events[index] if index < len(events) else None), (case, side)
        identities[side] = [
            (event["file"], event["function"], event["definition_line"], event["caller"])
            for event in events[:index + 1]
        ]
    assert identities["before"][:index] == identities["after"][:index], case
    assert identities["before"] != identities["after"], (case, "missing sequence difference")


def verify_geopandas_failure(failure):
    assert failure["status"] == "failed" and failure["output_changed"] is None
    assert failure["first_exit_difference"] is None
    before = failure["environments"]["before"]["runs"]
    for mode in ("plain", "traced"):
        assert "error" not in before[mode], f"Unexpected {mode} error in the baseline GeoPandas worker"
        assert "GeoSeries" in before[mode]["output"]["unsupported"]
    error = failure["environments"]["after"]["runs"]["plain"]["error"]
    assert error["stage"] == "execute workload" and error["exception"] == "builtins.TypeError"
    assert error["location"] == {"file": "geopandas/array.py", "line": 222, "function": "from_wkb"}


def assert_parity(report):
    assert all(side["parity"] is True for side in report["environments"].values()), report["workload"]


def main(root, cli):
    verify_migrations(root / "migrations")
    files = sorted((*root.glob("numpy/*.json"), *root.glob("migrations/*.json")))
    assert len(files) == 18, f"Expected 18 comparisons, found {len(files)}"
    statuses = set()
    for source in files:
        status = read(source)["status"]
        statuses.add(status)
        output = source.with_suffix(".html")
        command = [cli, "report", "--json", source, "--html", output]
        original = source.read_bytes()
        subprocess.run(command, check=True, timeout=10)
        html = output.read_bytes()
        assert f'class="status {status}"'.encode() in html
        subprocess.run(command, check=True, timeout=10)
        assert output.read_bytes() == html and source.read_bytes() == original
    assert statuses == {"changed", "unchanged", "incomplete", "failed"}
    summary = {"comparisons": len(files), "statuses": sorted(statuses),
               "migration_oracles": 11, "deterministic_html": len(files)}
    (root / "release-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main(Path(sys.argv[1]), sys.argv[2])
