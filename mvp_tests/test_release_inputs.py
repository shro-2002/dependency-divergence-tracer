"""Guard the provenance and expected failures of release checks."""

from copy import deepcopy
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from validation.verify_release import verify_geopandas_control, verify_geopandas_failure


ROOT = Path(__file__).resolve().parents[1]


class ReleaseInputTests(unittest.TestCase):
    def test_standalone_runners_require_explicit_prebuilt_wheel(self):
        with TemporaryDirectory() as scratch:
            bin_dir = Path(scratch, "bin")
            bin_dir.mkdir()
            uv = bin_dir / "uv"
            uv.write_text("""#!/bin/bash
[[ $1 == --version ]] && exit 0
case "$2" in
    venv) exit 0 ;;
    build) echo "build from checkout"; exit 45 ;;
    pip) printf 'install %s\n' "${!#}"; exit 46 ;;
esac
exit 47
""", encoding="utf-8")
            uv.chmod(0o700)
            environment = {
                **os.environ,
                "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                "C1_WHEEL": "/unexpected/inherited.whl",
            }
            for command in (
                [str(ROOT / "run-mvp-tests.sh")],
                [str(ROOT / "validation/replay.sh"), str(Path(scratch, "reports"))],
            ):
                for args, status, expected in (
                    ([], 45, "build from checkout"),
                    (["--wheel", "/selected/prebuilt.whl"], 46, "/selected/prebuilt.whl"),
                ):
                    with self.subTest(command=command[0], args=args):
                        result = subprocess.run(
                            [*command, *args], cwd=scratch, env=environment,
                            text=True, capture_output=True, timeout=10, check=False,
                        )
                        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                        self.assertIn(expected, result.stdout)
                        self.assertNotIn("/unexpected/inherited.whl", result.stdout)

    def test_geopandas_upgrade_error_cannot_mask_baseline_trace_failure(self):
        unsupported = {"output": {"unsupported": "unsupported value type GeoSeries"}}
        before = {"plain": unsupported, "traced": unsupported}
        report = {
            "status": "failed",
            "output_changed": None,
            "first_exit_difference": None,
            "environments": {
                "before": {"runs": before},
                "after": {"runs": {"plain": {"error": {
                    "stage": "execute workload",
                    "exception": "builtins.TypeError",
                    "location": {"file": "geopandas/array.py", "line": 222, "function": "from_wkb"},
                }}}},
            },
        }
        verify_geopandas_failure(report)

        before["traced"] = {"error": {"stage": "run worker"}}

        with self.assertRaisesRegex(AssertionError, "baseline GeoPandas worker"):
            verify_geopandas_failure(report)


    def test_incomplete_geopandas_control_requires_both_expected_traces(self):
        case = "reported_hex_control"
        expected = {"type": "tuple", "items": [{"type": "bool", "value": False}]}
        events = {
            side: {
                "file": f"{side}.py", "function": "run", "definition_line": 1, "caller": None,
                "payload": {"unsupported": "unsupported value type GeoSeries"},
            }
            for side in ("before", "after")
        }
        report = {
            "status": "incomplete", "output_changed": False,
            "first_exit_difference": {"kind": "sequence", "index": 0, **events},
            "environments": {
                side: {"parity": True, "runs": {
                    "plain": {"output": {"snapshot": expected}},
                    "traced": {"trace": {"events": [event], "issues": []}},
                }}
                for side, event in events.items()
            },
        }
        verify_geopandas_control(report, case)
        for events_present, issues in (([], []), ([], ["no scoped Python exits captured"]),
                                       ([{"payload": {"unsupported": "other"}}], [])):
            report_copy = deepcopy(report)
            report_copy["environments"]["before"]["runs"]["traced"]["trace"] = {
                "events": events_present, "issues": issues,
            }
            with self.assertRaises(AssertionError):
                verify_geopandas_control(report_copy, case)
        invalid_difference = {"kind": "sequence", "index": 100, "before": None, "after": None}
        for difference in (None, invalid_difference):
            report["first_exit_difference"] = difference
            with self.assertRaises(AssertionError):
                verify_geopandas_control(report, case)
        report["environments"]["after"]["runs"]["traced"]["trace"]["events"] = [events["before"]]
        report["first_exit_difference"] = {"kind": "sequence", "index": 0, "before": events["before"],
                                           "after": events["before"]}
        with self.assertRaises(AssertionError):
            verify_geopandas_control(report, case)
