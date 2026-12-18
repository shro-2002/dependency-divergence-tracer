"""Guard value identity and observer transparency at installed CLI boundaries."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from divergence_tracer.cli import run_worker
from divergence_tracer.values import observed
from test_cli import AFTER, BEFORE, run_cli


class RemediationTests(unittest.TestCase):
    def compare(self, source, before=BEFORE, after=AFTER):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            (root / "workload.py").write_text(source, encoding="utf-8")
            result = run_cli(root, "workload:run", root / "comparison.json", before, after)
            self.assertFalse((root / "observer-calls.txt").exists())
            return result

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_surrogate_values_and_keys_are_incomplete_on_the_wire(self):
        for expression in (
            r'"\U0001f600" if old else "\ud83d\ude00"',
            r'{"\U0001f600": 9, "\ud83d\ude00": 1 if old else 2}',
            r'("nested", [{"key": "\ud800"}])',
        ):
            with self.subTest(expression=expression):
                process, report = self.compare(
                    "import numpy as np\nold = np.__version__ == '1.26.4'\n"
                    f"def run(): return {expression}\n"
                )
                self.assertEqual(process.returncode, 3, process.stdout)
                self.assertIsNone(report["output_changed"])
                self.assertTrue(any("surrogate" in issue.get("unsupported", "")
                                    for issue in report["diagnostics"]))

    def test_valid_unicode_is_preserved_in_nested_mappings(self):
        process, report = self.compare(
            r'def run(): return {"\U0001f600": ["\u00e9", "e\u0301", "\\ud83d\\ude00"]}',
            before=sys.executable, after=sys.executable,
        )
        self.assertEqual(process.returncode, 0, process.stdout)
        items = report["environments"]["before"]["runs"]["plain"]["output"]["snapshot"]["items"]
        self.assertEqual(list(items), ["😀"])
        self.assertEqual([item["value"] for item in items["😀"]["items"]],
                         ["é", "e\u0301", r"\ud83d\ude00"])

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_normalization_differences_remain_observable(self):
        process, report = self.compare(
            "import numpy as np\n"
            r'def run(): return {"\u00e9": 1} if np.__version__ == "1.26.4" else {"e\u0301": 1}'
        )
        self.assertEqual(process.returncode, 1, process.stdout)
        self.assertIs(report["output_changed"], True)

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_dictionary_order_does_not_affect_equality(self):
        process, report = self.compare(
            'import numpy as np\n'
            'def run(): return {"a": 1, "b": 2} if np.__version__ == "1.26.4" else {"b": 2, "a": 1}'
        )
        self.assertEqual(process.returncode, 0, process.stdout)
        self.assertIs(report["output_changed"], False)

    def test_duplicate_worker_members_are_protocol_errors(self):
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            result_file = root / "result.json"
            result_file.write_text('{"output":{"snapshot":{"type":"dict","items":{"key":1,"key":2}}}}')
            with patch("divergence_tracer.cli.subprocess.run") as run:
                run.return_value.returncode = 0
                result = run_worker(sys.executable, root, "workload:run", "plain", 1, 10, result_file)
        self.assertEqual(result["error"]["stage"], "read worker result")

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_equal_width_numpy_scalars_retain_class_identity(self):
        source = ("import numpy as np\n"
                  'def run(): return {"nested": [(np.int64 if np.__version__ == "1.26.4" '
                  "else np.longlong)(42)]}")
        for before, after, status in ((BEFORE, AFTER, 1), (BEFORE, BEFORE, 0), (AFTER, AFTER, 0)):
            with self.subTest(before=before, after=after):
                process, report = self.compare(source, before, after)
                self.assertEqual(process.returncode, status, process.stdout)
                self.assertTrue(all(side["parity"] for side in report["environments"].values()))
                snapshots = [
                    side["runs"]["plain"]["output"]["snapshot"]["items"]["nested"]["items"][0]
                    for side in report["environments"].values()
                ]
                self.assertEqual([value["data"] for value in snapshots], [[42], [42]])
                self.assertEqual(snapshots[0]["dtype"], snapshots[1]["dtype"])
                self.assertEqual(snapshots[0]["scalar_class"] != snapshots[1]["scalar_class"], bool(status))

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_numpy_boolean_alias_remains_equal_across_versions(self):
        process, report = self.compare("import numpy as np\ndef run(): return np.bool_(True)")
        self.assertEqual(process.returncode, 0, process.stdout)
        self.assertIs(report["output_changed"], False)

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_numpy_dtype_metadata_is_unsupported(self):
        process, report = self.compare(
            'import numpy as np\ndef run(): return np.array([42], dtype=np.dtype("i8", metadata={"unit": "m"}))'
        )
        self.assertEqual(process.returncode, 3, process.stdout)
        self.assertIsNone(report["output_changed"])

    @unittest.skipUnless(BEFORE and AFTER, "requires the pinned NumPy environments")
    def test_python_and_numpy_scalars_remain_distinct(self):
        for expression in ("42", "np.int32(42)", "np.int64(43)"):
            with self.subTest(expression=expression):
                process, report = self.compare(
                    "import numpy as np\n"
                    f'def run(): return [np.int64(42) if np.__version__ == "1.26.4" else {expression}]'
                )
                self.assertEqual(process.returncode, 1, process.stdout)
                self.assertIs(report["output_changed"], True)

    def test_unsupported_type_metadata_does_not_call_descriptors(self):
        calls = []

        class ApplicationType(type):
            @property
            def __name__(cls):
                calls.append("name")
                return "ApplicationValue"

        class ApplicationValue(metaclass=ApplicationType):
            pass

        self.assertIn("unsupported", observed(ApplicationValue()))
        self.assertEqual(calls, [])

    def test_unsupported_class_name_can_be_a_string_subclass(self):
        class Label(str):
            def __getitem__(self, index):
                return self

            def isascii(self):
                raise AssertionError("unexpected application string inspection")

        class ApplicationValue:
            pass

        ApplicationValue.__name__ = Label("ApplicationValue")
        self.assertIn("unsupported", observed(ApplicationValue()))

    def test_plain_and_traced_paths_leave_unsupported_values_alone(self):
        process, report = self.compare(
            """\
from pathlib import Path
class ApplicationValue:
    @property
    def __class__(self):
        Path("observer-calls.txt").write_text("class")
        raise AssertionError("unexpected class inspection")
def helper():
    return ApplicationValue()
def run():
    helper()
    return ApplicationValue()
""",
            before=sys.executable, after=sys.executable,
        )
        self.assertEqual(process.returncode, 3, process.stdout)
        self.assertEqual({issue["stage"] for issue in report["diagnostics"]},
                         {"capture output", "capture exit"})
        self.assertTrue(all(side["parity"] is None for side in report["environments"].values()))

    def test_code_location_labels_do_not_invoke_string_hooks(self):
        process, report = self.compare(
            """\
class Label(str):
    def __hash__(self):
        raise AssertionError("unexpected location hashing")
    def __len__(self):
        raise AssertionError("unexpected location length inspection")
    def __str__(self):
        raise AssertionError("unexpected location conversion")
def helper():
    return 1
def run():
    return helper()
for fn in (helper, run):
    fn.__code__ = fn.__code__.replace(
        co_filename=Label(fn.__code__.co_filename),
        co_qualname=Label(fn.__code__.co_qualname),
    )
""",
            before=sys.executable, after=sys.executable,
        )
        self.assertEqual(process.returncode, 0, process.stdout)
        self.assertTrue(all(side["parity"] for side in report["environments"].values()))

    def test_genuine_suspended_results_still_report_synchronous_contract(self):
        for result in ("async_result()", "async_generator()", "generator()"):
            with self.subTest(result=result):
                process, report = self.compare(
                    "async def async_result(): return 1\n"
                    "async def async_generator(): yield 1\n"
                    "def generator(): yield 1\n"
                    f"def run(): return {result}\n",
                    before=sys.executable, after=sys.executable,
                )
                self.assertEqual(process.returncode, 2, process.stdout)
                self.assertEqual(report["diagnostics"][0]["message"],
                                 "entry point must return synchronously")
