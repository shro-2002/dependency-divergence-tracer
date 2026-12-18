"""Check release-runner preconditions without building or installing dependencies."""

import os
import shlex
import shutil
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest


RUNNER = Path(__file__).resolve().parents[1] / "validation" / "release.sh"


class ReleaseRunnerTests(unittest.TestCase):
    def setUp(self):
        self.scratch = Path(self.enterContext(TemporaryDirectory()))
        self.bin_dir = self.scratch / "bin"
        self.bin_dir.mkdir()
        self.artifacts = self.scratch / "artifacts"
        self.env = {
            **os.environ,
            "PATH": f"{self.bin_dir}{os.pathsep}{os.environ['PATH']}",
            "RELEASE_TEST_ARTIFACTS": str(self.artifacts),
        }

    def stub(self, name, body):
        script = self.bin_dir / name
        script.write_text(f"#!/bin/bash\nset -eu\n{body}\n", encoding="utf-8")
        script.chmod(0o700)

    def run_release(self, runner=RUNNER):
        return subprocess.run(
            ["bash", str(runner), str(self.artifacts)],
            capture_output=True,
            text=True,
            env=self.env,
            timeout=10,
            check=False,
        )

    def test_rejects_directory_created_before_atomic_reservation(self):
        self.stub("mkdir", """
if [[ ${!#} == "$RELEASE_TEST_ARTIFACTS" ]]; then
    /bin/mkdir "$RELEASE_TEST_ARTIFACTS"
    printf 'other run\n' > "$RELEASE_TEST_ARTIFACTS/owner"
fi
exec /bin/mkdir "$@"
""")
        self.stub("uv", 'echo "unexpected uv invocation"; exit 45')

        result = self.run_release()

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("Cannot reserve a new artifact directory", result.stderr)
        self.assertEqual(list(self.artifacts.iterdir()), [self.artifacts / "owner"])
        self.assertEqual((self.artifacts / "owner").read_text(encoding="utf-8"), "other run\n")

    def test_unsets_python_optimization_before_tools_run(self):
        self.env["PYTHONOPTIMIZE"] = "1"
        real_git = shlex.quote(shutil.which("git"))
        self.stub("git", f'[[ $1 == status ]] && exit 0\nexec {real_git} "$@"')
        self.stub("uv", """
printf 'PYTHONOPTIMIZE=%s\n' "${PYTHONOPTIMIZE-unset}"
exit 45
""")

        result = self.run_release()

        self.assertEqual(result.returncode, 45, result.stdout + result.stderr)
        self.assertIn("PYTHONOPTIMIZE=unset", result.stdout)


    def test_dirty_source_is_rejected_before_building(self):
        real_git = shlex.quote(shutil.which("git"))
        self.stub("git", f'''if [[ $1 == status ]]; then
    echo " M pyproject.toml"
    exit 0
fi
exec {real_git} "$@"''')
        self.stub("uv", 'echo "unexpected uv invocation"; exit 45')

        result = self.run_release()

        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("requires a clean source checkout", result.stderr)
        self.assertEqual(list(self.artifacts.iterdir()), [])


    def test_git_status_error_stops_release_verification(self):
        real_git = shlex.quote(shutil.which("git"))
        self.stub("git", f'[[ $1 == status ]] && exit 128\nexec {real_git} "$@"')
        self.stub("uv", '[[ $1 == --version ]] && exit 0; exit 45')

        result = self.run_release()

        self.assertNotEqual(result.returncode, 45, result.stdout + result.stderr)
        self.assertEqual(list(self.artifacts.iterdir()), [])
        self.assertEqual(result.returncode, 128, result.stdout + result.stderr)

    def test_build_uses_a_fresh_export_of_the_recorded_commit(self):
        self.stub("uv", """
[[ $1 == --version ]] && exit 0
source_dir=${!#}
[[ "$source_dir" != "$PWD" && -f "$source_dir/pyproject.toml" ]] || exit 46
[[ ! -d "$source_dir/build" ]] || exit 47
cmp "$source_dir/pyproject.toml" <(git show "$C1_SOURCE_REVISION:pyproject.toml")
echo "export verified"
exit 45
""")
        checkout = self.scratch / "checkout"
        runner = checkout / "validation" / "release.sh"
        runner.parent.mkdir(parents=True)
        shutil.copyfile(RUNNER, runner)
        for filename in (".python-version", "pyproject.toml"):
            shutil.copyfile(RUNNER.parents[1] / filename, checkout / filename)
        for command in (
            ["git", "init", "-q"], ["git", "add", "."],
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture"],
        ):
            subprocess.run(command, cwd=checkout, check=True, capture_output=True, timeout=10)

        result = self.run_release(runner)
        self.assertEqual(result.returncode, 45, result.stdout + result.stderr)
        self.assertIn("export verified", result.stdout)
