"""Guard the provenance and expected failures of release checks."""

import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from validation.verify_release import verify_geopandas_failure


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
