import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent

import divergence_tracer
from divergence_tracer.comparison import compare, first_exit_difference
from divergence_tracer.values import snapshot, UnsupportedValue

ROOT = Path(__file__).resolve().parents[1]
CLI = os.getenv("C1_CLI")
BEFORE = os.getenv("C1_BEFORE")
AFTER = os.getenv("C1_AFTER")
ARTIFACT_DIR = os.getenv("C1_ARTIFACT_DIR")


def retain_report(destination, name, process):
    if ARTIFACT_DIR:
        output = Path(ARTIFACT_DIR)
        if destination.is_file():
            shutil.copyfile(destination, output / f"{name}.json")
        (output / f"{name}.log").write_text(
            f"Exit code: {process.returncode}\n{process.stdout}{process.stderr}", encoding="utf-8"
        )


def run_cli(root, entry, destination, before=sys.executable, after=sys.executable, options=(), env=None):
    tool = [CLI] if CLI else [sys.executable, "-m", "divergence_tracer.cli"]
    process = subprocess.run(
        [*tool, "compare", "--before", before, "--after", after, "--app-root", str(root),
         "--workload", entry, "--json", str(destination), *options],
        capture_output=True, text=True, timeout=20, env=env,
    )
    report = json.loads(destination.read_text()) if destination.exists() else None
    return process, report


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "application"
        self.root.mkdir()
        self.destination = self.base / "report.json"

    def workload(self, source, name="run", **kwargs):
        (self.root / "workload.py").write_text(dedent(source), encoding="utf-8")
        process, report = run_cli(self.root, f"workload:{name}", self.destination, **kwargs)
        self.assertIsNotNone(report, process.stderr)
        return process, report

    def test_clean_external_consumer_and_deterministic_report(self):
        outside = self.base / "application-neighbor"
        outside.mkdir()
        (outside / "dependency.py").write_text("def get():\n    return object()\n")
        (self.root / "dependency.py").symlink_to(outside / "dependency.py")
        source = '''
            from dependency import get
            def helper():
                sensitive = 'secret-local-value'
                get()
                return {'b': (True, 3.0), 'a': [1, None]}
            def run():
                print('secret-stdout-value')
                return helper()
        '''
        process, report = self.workload(source)
        self.assertEqual(process.returncode, 0, process)
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["status"], "unchanged")
        for environment in report["environments"].values():
            self.assertIs(environment["parity"], True)
            events = environment["runs"]["traced"]["trace"]["events"]
            self.assertEqual([event["function"] for event in events], ["helper", "run"])
            self.assertEqual(events[0]["caller"], ["workload.py", "run", 9])
        first = self.destination.read_bytes()
        self.assertNotIn(b"secret-", first + process.stdout.encode())
        self.workload(source)
        self.assertEqual(first, self.destination.read_bytes())

    def test_invalid_environment_and_uncaught_failure(self):
        process, report = self.workload("def run(): return 1\n", before=str(self.base / "missing"))
        self.assertEqual(process.returncode, 2)
        self.assertEqual(report["diagnostics"][0]["stage"], "start interpreter")
        process, report = self.workload("def run():\n    raise ValueError('secret-error-message')\n")
        self.assertEqual(process.returncode, 2)
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["diagnostics"][0]["exception"], "builtins.ValueError")
        self.assertIn("workload.py:2 (run)", process.stdout)
        self.assertNotIn(b"secret-error-message", self.destination.read_bytes() + process.stdout.encode())

    def test_non_ascii_scoped_failure_can_report_to_ascii_terminal(self):
        package = self.root / "nested space"
        package.mkdir()
        (package / "consumer.py").write_text(
            "def exécuter(): raise TypeError('secret-error-message')\n", encoding="utf-8"
        )
        process, report = self.workload(
            "import sys\nsys.path.insert(0, 'nested space')\nfrom consumer import exécuter as run\n",
            env={**os.environ, "PYTHONIOENCODING": "ascii"},
        )
        self.assertEqual(process.returncode, 2, process)
        diagnostic = report["diagnostics"][0]
        self.assertEqual(diagnostic["exception"], "builtins.TypeError")
        self.assertEqual(diagnostic["location"], {
            "file": "nested space/consumer.py", "function": "exécuter", "line": 1,
        })
        self.assertIn(r"ex\xe9cuter", process.stdout)
        self.assertNotIn("secret-error-message", process.stdout + self.destination.read_text())

    def test_worker_timeout_and_early_exit(self):
        process, report = self.workload("def run():\n    while True: pass\n", options=("--timeout", "0.3"))
        self.assertEqual(process.returncode, 2)
        self.assertIn("exceeded 0.3 seconds", process.stdout)
        process, report = self.workload("import os\ndef run(): os._exit(0)\n")
        self.assertEqual(process.returncode, 2)
        self.assertIn("missing or invalid worker result", process.stdout)

    def test_unsupported_value_and_missing_exits(self):
        process, report = self.workload("def helper(): return object()\ndef run():\n    helper()\n    return 1\n")
        retain_report(self.destination, "incomplete", process)
        self.assertEqual(process.returncode, 3)
        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(all(item["stage"] == "capture exit" for item in report["diagnostics"]))
        self.assertIn("unsupported value type object", process.stdout)
        process, report = self.workload("run = dict\n")
        self.assertEqual(process.returncode, 3)
        self.assertIn("no scoped Python exits captured", process.stdout)

    def test_event_limit_and_trace_byte_limit(self):
        source = "def helper(): return 1\ndef run():\n    return helper()\n"
        process, report = self.workload(source, options=("--max-events", "1"))
        self.assertEqual(process.returncode, 3)
        self.assertIn("event limit reached", process.stdout)
        process, report = self.workload(source, options=("--max-events", "2"))
        self.assertEqual(process.returncode, 0)
        process, report = self.workload('''
            def helper(): return '\\U0010ffff' * 1024
            def run():
                for _ in range(500):
                    helper()
                return 1
        ''')
        self.assertEqual(process.returncode, 3)
        self.assertIn("trace byte limit reached", process.stdout)
        from divergence_tracer.recording import MAX_TRACE_BYTES
        from divergence_tracer.values import canonical

        for environment in report["environments"].values():
            events = environment["runs"]["traced"]["trace"]["events"]
            total = sum(len(canonical(event)) for event in events)
            self.assertLessEqual(total, MAX_TRACE_BYTES)
            self.assertGreater(total + len(canonical(events[-1])), MAX_TRACE_BYTES)


    def test_exception_snapshot_does_not_invoke_class_descriptors(self):
        process, report = self.workload("""
            calls = []
            class Trap:
                def __get__(self, *args):
                    calls.append(True)
                    return 'unexpected'
            class Error(Exception):
                __module__ = Trap()
            def helper():
                raise Error()
            def run():
                try:
                    helper()
                except Error:
                    return len(calls)
        """)
        self.assertEqual(process.returncode, 3)
        self.assertIn("exception type has invalid or oversized metadata", process.stdout)
        self.assertTrue(all(environment["parity"] for environment in report["environments"].values()))

    def test_parity_failure_and_unsupported_output(self):
        process, report = self.workload("import sys\ndef run(): return sys.monitoring.get_events(3)\n")
        self.assertEqual(process.returncode, 3)
        self.assertIn("check parity", process.stdout)
        self.assertIsNone(report["first_exit_difference"])
        process, report = self.workload("def run(): return float('nan')\n")
        self.assertEqual(process.returncode, 3)
        self.assertIsNone(report["output_changed"])
        self.assertIsNone(report["environments"]["before"]["parity"])


class ComparisonTests(unittest.TestCase):
    def event(self, name, value):
        return {"file": "work.py", "definition_line": 1, "function": name, "line": 2,
                "caller": None, "kind": "return", "payload": {"snapshot": snapshot(value)}}

    def test_changed_sequence_does_not_pair_repeated_exits(self):
        before = [self.event("repeat", 1), self.event("repeat", 2), self.event("end", 0)]
        after = [self.event("repeat", 2), self.event("end", 0)]
        difference = first_exit_difference(before, after)
        self.assertEqual((difference["kind"], difference["index"]), ("sequence", 1))
        self.assertEqual(difference["after"]["function"], "end")
        extra = first_exit_difference(before, before + [self.event("extra", 0)])
        self.assertEqual(extra["kind"], "sequence")
        self.assertIsNone(extra["before"])

    def test_truncated_trace_does_not_imply_a_sequence_change(self):
        result = {"snapshot": snapshot(0)}
        event = self.event("run", 0)
        runs = {
            "before": {"plain": {"output": result}, "traced": {"output": result,
                       "trace": {"events": [event], "issues": ["trace byte limit reached"]}}},
            "after": {"plain": {"output": result}, "traced": {"output": result,
                      "trace": {"events": [event, event], "issues": []}}},
        }
        report = compare("work:run", runs)
        self.assertEqual(report["status"], "incomplete")
        self.assertIsNone(report["first_exit_difference"])

    def test_preserve_exact_types_and_float_sign(self):
        for old, new in [(True, 1), (1, 1.0), ([-0.0], [0.0]), ((1,), [1])]:
            with self.subTest(old=old, new=new):
                difference = first_exit_difference([self.event("run", old)], [self.event("run", new)])
                self.assertEqual(difference["kind"], "aligned_exit")

    def test_snapshot_limits_and_no_custom_value_access(self):
        class Trap:
            def __repr__(self):
                raise AssertionError("must not call repr")

        cycle = []
        cycle.append(cycle)
        for value in (Trap(), cycle, 2**256, {1: 2}, "x" * 1025, [0] * 256):
            with self.subTest(kind=type(value).__name__), self.assertRaises(UnsupportedValue):
                snapshot(value)


@unittest.skipUnless(BEFORE and AFTER, "use ./run-mvp-tests.sh for the two pinned NumPy environments")
class SpikeCliTests(unittest.TestCase):
    def test_changed_exit_sequence_can_leave_workload_output_equal(self):
        before_prefix = subprocess.check_output(
            [BEFORE, "-I", "-c", "import sys; print(sys.prefix)"], text=True
        ).strip()
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "workload.py").write_text(dedent(f"""
                import sys
                def old_path(): return 1
                def new_path(): return 1
                def run():
                    if sys.prefix == {before_prefix!r}:
                        return old_path()
                    return new_path()
            """))
            process, report = run_cli(root, "workload:run", root / "report.json", BEFORE, AFTER)
        self.assertEqual(process.returncode, 1, process)
        self.assertIs(report["output_changed"], False)
        difference = report["first_exit_difference"]
        self.assertEqual(difference["kind"], "sequence")
        self.assertEqual(difference["before"]["function"], "old_path")
        self.assertEqual(difference["after"]["function"], "new_path")

    def test_failure_summary_prioritizes_failure_over_unsupported_exits(self):
        before_prefix = subprocess.check_output(
            [BEFORE, "-I", "-c", "import sys; print(sys.prefix)"], text=True
        ).strip()
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "workload.py").write_text(dedent(f"""\
                import sys
                def helper(): return object()
                def run():
                    if sys.prefix != {before_prefix!r}:
                        raise TypeError("secret-error-message")
                    for _ in range(12):
                        helper()
                    return 1
            """))
            process, report = run_cli(root, "workload:run", root / "report.json", BEFORE, AFTER)
        self.assertEqual(process.returncode, 2, process)
        self.assertEqual(report["status"], "failed")
        self.assertGreater(len(report["diagnostics"]), 10)
        self.assertIn("after plain / execute workload at workload.py:5 (run) / builtins.TypeError",
                      process.stdout)
        self.assertNotIn("secret-error-message", process.stdout)

    def test_tool_library_directory_is_absent_from_worker_import_paths(self):
        tool_parent = str(Path(divergence_tracer.__file__).resolve().parent.parent)
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "workload.py").write_text(f"import sys\ndef run(): return {tool_parent!r} in sys.path\n")
            process, report = run_cli(root, "workload:run", root / "report.json", BEFORE, AFTER)
        self.assertEqual(process.returncode, 0, process)
        for environment in report["environments"].values():
            self.assertEqual(environment["runs"]["plain"]["output"], {"snapshot": snapshot(False)})

    def test_all_six_cases_match_original_oracle(self):
        order = "<" if sys.byteorder == "little" else ">"

        def numpy(kind, dtype, shape, data):
            result = {"type": kind, "dtype": order + dtype, "shape": shape, "data": data}
            if kind == "numpy_scalar":
                result["scalar_class"] = {"f4": "float32", "f8": "float64"}[dtype]
            return result

        count64 = numpy("numpy_scalar", "f8", [], [16_777_217.0])
        count32 = numpy("numpy_scalar", "f4", [], [16_777_216.0])
        vectors = numpy("ndarray", "f8", [2, 2], [4., 4., 4., 4.])
        matrices = numpy("ndarray", "f8", [2, 2, 2], [4., 8., 4., 8., 2., 4., 2., 4.])
        vector = numpy("ndarray", "f8", [2], [4., 4.])
        readings = numpy("ndarray", "i8", [3], [2, 4, 8])

        def ingest(route):
            return {"type": "dict", "items": {"route": snapshot(route), "readings": readings}}

        cases = {
            "promotion": (count64, count32, "calibration.py", "calibrate", "return"),
            "promotion_control": (count64, count64, None, None, None),
            "solve": (vectors, matrices, "solver.py", "solve_signals", "return"),
            "solve_control": (vector, vector, None, None, None),
            "copy": (ingest("requested"), ingest("fallback"), "ingestion.py", "materialize", "raise"),
            "copy_control": (ingest("requested"), ingest("requested"), None, None, None),
        }
        with tempfile.TemporaryDirectory() as scratch:
            for case, (old, new, file, function, kind) in cases.items():
                with self.subTest(case=case):
                    destination = Path(scratch, f"{case}.json")
                    process, report = run_cli(ROOT, f"mvp_tests.fixture_workloads:{case}",
                                              destination, BEFORE, AFTER)
                    retain_report(destination, case, process)
                    positive = file is not None
                    self.assertEqual(process.returncode, int(positive), process)
                    self.assertEqual(report["diagnostics"], [])
                    self.assertIs(report["output_changed"], positive)
                    for label, expected in (("before", old), ("after", new)):
                        environment = report["environments"][label]
                        self.assertIs(environment["parity"], True)
                        self.assertEqual(environment["runs"]["plain"]["output"]["snapshot"], expected)
                    delta = report["first_exit_difference"]
                    if positive:
                        self.assertEqual(delta["kind"], "aligned_exit")
                        self.assertEqual(delta["index"], 0)
                        for label, expected_kind in (("before", "return"), ("after", kind)):
                            event = delta[label]
                            self.assertEqual((event["file"], event["line"], event["function"], event["kind"]),
                                             (f"consumer/{file}", 7, function, expected_kind))
                        if kind == "raise":
                            self.assertEqual(delta["after"]["payload"], {"exception": "builtins.ValueError"})
                    else:
                        self.assertIsNone(delta)
