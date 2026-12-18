"""Contract tests for the installed CLI's offline presentation of schema v1."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from divergence_tracer.comparison import compare
from divergence_tracer.html_report import MAX_DIAGNOSTICS, MAX_REPORT_BYTES, MAX_VALUE_CHARS, render_report
from divergence_tracer.values import MAX_TEXT, snapshot


def runs(before, after):
    return {
        side: {
            "plain": {"python": "3.12.13", "output": observation},
            "traced": {"python": "3.12.13", "output": observation,
                       "trace": {"events": [], "issues": []}},
        }
        for side, observation in (("before", before), ("after", after))
    }


def exit_event(payload, *, function="compute", kind="return"):
    return {
        "file": "consumer/run.py", "line": 7, "definition_line": 4, "function": function,
        "caller": ["consumer/run.py", "run", 15], "kind": kind, "payload": payload,
    }


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.contents = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.contents.append(data)

    @property
    def text(self):
        return " ".join(self.contents)


class RenderTests(unittest.TestCase):
    def test_changed_output_and_aligned_exception(self):
        before = {"snapshot": {"type": "ndarray", "shape": [1], "dtype": "<f8", "data": [2.0]}}
        after = {"snapshot": snapshot("fallback")}
        observations = runs(before, after)
        observations["before"]["traced"]["trace"]["events"] = [exit_event(before)]
        observations["after"]["traced"]["trace"]["events"] = [
            exit_event({"exception": "builtins.ValueError"}, kind="raise")
        ]
        document = Document(render_report(compare("checks:replay", observations)))
        self.assertIn(("p", {"class": "status changed"}), document.elements)
        for label in ("First difference among comparable exits", "Captured workload output differed",
                      "checks:replay", "consumer/run.py", "compute", "builtins.ValueError",
                      "ndarray", "<f8", "[1]", "fallback", "Monitoring parity", "3.12.13",
                      "In-scope caller", "Trace index", "Establishing a root cause"):
            with self.subTest(label=label):
                self.assertIn(label, document.text)

    def test_sequence_missing_exit_and_unchanged_output(self):
        output = {"snapshot": snapshot(5)}
        observations = runs(output, output)
        observations["after"]["traced"]["trace"]["events"] = [exit_event(output)]
        document = Document(render_report(compare("checks:replay", observations)))
        self.assertIn(("p", {"class": "status changed"}), document.elements)
        self.assertIn("Exit sequence diverged", document.text)
        self.assertIn("No exit available at this position", document.text)
        self.assertIn("Captured workload output matched", document.text)

    def test_unchanged(self):
        output = {"snapshot": snapshot(None)}
        document = Document(render_report(compare("checks:replay", runs(output, output))))
        self.assertIn(("p", {"class": "status unchanged"}), document.elements)
        self.assertIn("Recorded application exits matched", document.text)

    def test_failed_prioritizes_execution_failure(self):
        output = {"unsupported": "unsupported value type Example"}
        observations = runs(output, output)
        observations["after"] = {"plain": {"error": {
            "stage": "execute workload", "exception": "builtins.TypeError",
            "location": {"file": "consumer/run.py", "line": 7, "function": "compute"},
        }}}
        document = Document(render_report(compare("checks:replay", observations)))
        self.assertIn(("p", {"class": "status failed"}), document.elements)
        self.assertLess(document.text.index("Execution failures"), document.text.index("Workload output"))
        self.assertEqual(document.text.count("builtins.TypeError"), 1)
        self.assertIn("Output comparison unavailable", document.text)

    def test_incomplete_with_matching_output_and_incomplete_with_failed_parity(self):
        output = {"snapshot": snapshot(7)}
        observations = runs(output, output)
        observations["before"]["traced"]["trace"]["issues"] = ["trace byte limit reached"]
        observations["after"]["traced"]["trace"]["events"] = [
            exit_event({"unsupported": "unsupported value type Example"})
        ]
        document = Document(render_report(compare("checks:replay", observations)))
        self.assertIn(("p", {"class": "status incomplete"}), document.elements)
        self.assertNotIn(("p", {"class": "status unchanged"}), document.elements)
        self.assertIn("Captured workload output matched", document.text)
        self.assertIn("trace byte limit reached", document.text)
        self.assertIn("unsupported value type Example", document.text)
        observations["after"]["traced"]["output"] = {"snapshot": snapshot(8)}
        document = Document(render_report(compare("checks:replay", observations)))
        self.assertIn("Mismatch", document.text)
        self.assertIn("workload output differs with monitoring enabled", document.text)

    def test_missing_fields_unsupported_output_and_unknown_metadata(self):
        report = {"schema_version": 1, "status": "incomplete", "environments": {
            "before": {"runs": {"plain": {"output": {"unsupported": "unsupported dtype"}}}},
            "after": {"runs": {"plain": {
                "output": {"snapshot": {"type": "dict", "items": {
                    "data": {"type": "str", "value": "visible", "locals": "private nested"}}
                }}, "env": "private environment",
            }}},
        }, "arguments": "private arguments", "diagnostics": [None, {"hint": "partial diagnostic"}]}
        document = Document(render_report(report))
        self.assertIn("Unsupported value. unsupported dtype", document.text)
        self.assertIn("Output comparison unavailable", document.text)
        self.assertIn("visible", document.text)
        self.assertIn("partial diagnostic", document.text)
        self.assertNotIn("private", document.text)
        self.assertIn("Unavailable", Document(render_report({"schema_version": 1,
                                                             "status": "incomplete"})).text)

    def test_large_bounded_values_and_diagnostic_preview(self):
        output = {"snapshot": snapshot(["😃" * 1024] + [0] * 130)}
        report = compare("checks:replay", runs(output, output))
        report["status"] = "incomplete"
        report["diagnostics"] = [{"message": "bounded diagnostic"}] * (MAX_DIAGNOSTICS + 1)
        html = render_report(report)
        self.assertIn('"type":"list"', Document(html).text)
        self.assertIn("1 additional entries", html)
        self.assertEqual(html.count("bounded diagnostic"), MAX_DIAGNOSTICS)
        self.assertLess(len(html), 50_000)

    def test_compact_preview_preserves_difference_after_indented_limit(self):
        def nested(last):
            value = ["😃" * 800, *range(190), last]
            for _ in range(5):
                value = [value]
            return {"snapshot": snapshot(value)}

        observations = runs(nested("final-before"), nested("final-after"))
        html = render_report(compare("checks:replay", observations))
        self.assertIn("final-before", html)
        self.assertIn("final-after", html)
        self.assertNotIn("Preview shortened", html)

    def test_paired_previews_use_one_format_at_the_pretty_size_boundary(self):
        # One additional character pushes the indented preview over the limit.
        before = snapshot(["😃" * 907, *range(104)])
        after = snapshot(["😃" * 908, *range(104)])
        self.assertLess(len(json.dumps(before, sort_keys=True, indent=2)), MAX_VALUE_CHARS)
        self.assertGreater(len(json.dumps(after, sort_keys=True, indent=2)), MAX_VALUE_CHARS)
        report = compare("checks:replay", runs({"snapshot": before}, {"snapshot": after}))
        document = Document(render_report(report))
        previews = [part for part in document.contents if part.startswith('{"items":')]
        self.assertEqual(len(previews), 2)
        self.assertTrue(all("\n" not in preview for preview in previews))

    def test_workload_capture_diagnostic_precedes_noisy_exit_diagnostics(self):
        output = {"snapshot": snapshot(7)}
        observations = runs(output, output)
        observations["before"]["traced"]["trace"]["events"] = [
            exit_event({"unsupported": "noisy exit"})
        ] * (MAX_DIAGNOSTICS + 1)
        observations["after"]["traced"]["output"] = {"unsupported": "unsupported monitored output"}
        html = render_report(compare("checks:replay", observations))
        diagnostics = html.split("<h2>Capture and comparison diagnostics</h2>", 1)[1]
        self.assertLess(diagnostics.index("unsupported monitored output"), diagnostics.index("noisy exit"))
        self.assertEqual(diagnostics.count("noisy exit"), MAX_DIAGNOSTICS - 1)

    def test_imported_snapshot_shares_budget_across_branches(self):
        child = {"type": "list", "items": [{"type": "int", "value": 1}] * 128}
        array = {"type": "ndarray", "dtype": ">" * 128, "shape": [1], "data": [1]}
        for data in ({"type": "list", "items": [child] * 4},
                     {"type": "list", "items": [array] * 8},
                     {"type": "str", "value": ">" * 100_000}):
            with self.subTest(kind=data["type"]):
                output = {"snapshot": data}
                html = render_report(compare("checks:replay", runs(output, output)))
                self.assertIn("Captured value exceeds the preview budget", html)
                self.assertNotIn("View captured value", html)

    def test_untrusted_content_is_text_and_never_an_attribute(self):
        markup = '</pre><script>window.reportProbe = true</script><img src=x onerror="reportProbe()">'
        output = {"snapshot": snapshot({markup: markup + "&"})}
        observations = runs(output, output)
        event = exit_event(output, function=markup)
        event.update(file=markup, caller=[markup, markup, 4])
        observations["after"]["traced"]["trace"]["events"] = [event]
        report = compare(markup, observations)
        report["diagnostics"] = [{"environment": markup, "message": markup + "\u202e\ud800",
                                  "location": event}]
        html = render_report(report)
        document = Document(html)
        self.assertIn(markup, document.text)
        self.assertIn(r"\u202e\ud800", document.text)
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)
        self.assertFalse(any(tag in {"script", "img", "iframe", "link"}
                             or any(attr.startswith("on") for attr in attrs)
                             for tag, attrs in document.elements))
        self.assertIn("default-src 'none'", html)
        self.assertIn("Sensitive data", document.text)

    def test_deterministic_rendering_ignores_object_key_order(self):
        output = {"snapshot": snapshot({"b": 1, "a": 2})}
        report = compare("checks:replay", runs(output, output))
        self.assertEqual(render_report(report), render_report(json.loads(json.dumps(report, sort_keys=True))))


class ReportCommandTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name)
        self.source = self.base / "report.json"
        self.destination = self.base / "report.html"
        cli = os.getenv("C1_CLI")
        self.cli = [cli] if cli else [sys.executable, "-m", "divergence_tracer.cli"]

    def invoke(self, *args):
        return subprocess.run([*self.cli, *map(str, args)], capture_output=True, text=True, timeout=20)

    def convert(self, destination=None):
        return self.invoke("report", "--json", self.source, "--html", destination or self.destination)

    def test_compare_cli_compatibility_and_offline_conversion(self):
        (self.base / "workload.py").write_text("def run(): return 1\n")
        args = ("compare", "--before", sys.executable, "--after", sys.executable,
                "--app-root", self.base, "--workload", "workload:run")
        original = self.invoke(*args)
        with_json = self.invoke(*args, "--json", self.source)
        self.assertEqual((original.returncode, with_json.returncode), (0, 0))
        self.assertEqual(original.stdout, with_json.stdout)
        self.assertIn("UNCHANGED", original.stdout)
        saved = self.source.read_bytes()
        self.assertEqual(json.loads(saved)["schema_version"], 1)
        (self.base / "workload.py").unlink()
        for status in ("unchanged", "changed", "failed", "incomplete"):
            with self.subTest(status=status):
                report = json.loads(saved)
                report["status"] = status
                self.source.write_text(json.dumps(report))
                current = self.source.read_bytes()
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 0, outcome.stderr)
                html = self.destination.read_bytes()
                self.assertIn(f"status {status}".encode(), html)
                self.assertEqual(self.convert().returncode, 0)
                self.assertEqual(self.destination.read_bytes(), html)
                self.assertEqual(self.source.read_bytes(), current)

    def test_imported_contradiction_gets_a_warning(self):
        self.source.write_text('{"schema_version":1,"status":"unchanged","output_changed":true}')
        outcome = self.convert()
        self.assertEqual(outcome.returncode, 0, outcome.stderr)
        document = Document(self.destination.read_text())
        self.assertIn(("p", {"class": "notice", "role": "alert"}), document.elements)
        self.assertIn("Inconsistent report", document.text)
        self.assertNotIn("Supported output and recorded application exits matched", document.text)
        self.assertNotIn("Recorded application exits matched", document.text)

    def test_conflicting_exit_is_withheld_from_the_html(self):
        for status in ("failed", "unchanged"):
            with self.subTest(status=status):
                self.source.write_text(json.dumps({
                    "schema_version": 1, "status": status,
                    "first_exit_difference": {
                        "kind": "aligned_exit", "index": 0, "before": exit_event({"snapshot": snapshot(1)}),
                        "after": exit_event({"snapshot": snapshot(2)}),
                    },
                }))
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 0, outcome.stderr)
                document = Document(self.destination.read_text())
                self.assertIn("Inconsistent report", document.text)
                self.assertIn("No comparable exit difference is available", document.text)
                self.assertNotIn("First difference among comparable exits", document.text)

    def test_exit_evidence_requires_observations_and_a_comparable_trace(self):
        event = exit_event({"snapshot": snapshot(1)})
        other = exit_event({"snapshot": snapshot(2)})
        difference = {"kind": "aligned_exit", "index": 1, "before": event, "after": other}
        for fields in (
            {"first_exit_difference": {"kind": "aligned_exit"}},
            {"first_exit_difference": {"kind": "sequence", "index": 1, "before": None, "after": None}},
            {"environments": {"before": {"parity": False}}},
            {"environments": {"before": {"runs": {"traced": {"trace": {"issues": ["event limit reached"]}}}}}},
        ):
            with self.subTest(fields=fields):
                self.source.write_text(json.dumps({
                    "schema_version": 1, "status": "incomplete", "output_changed": False,
                    "first_exit_difference": difference, **fields,
                }))
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 0, outcome.stderr)
                document = Document(self.destination.read_text())
                self.assertIn("Inconsistent report", document.text)
                self.assertIn("No comparable exit difference is available", document.text)
                self.assertIn("Captured workload output matched", document.text)

    def test_complete_status_requires_consistent_observations(self):
        event = exit_event({"snapshot": snapshot(1)})
        another_invocation = exit_event({"snapshot": snapshot(2)}, function="other")
        different_value = exit_event({"snapshot": snapshot(2)})
        for fields in (
            {"status": "unchanged", "environments": {
                "before": {"runs": {"traced": {"trace": {"issues": ["event limit reached"]}}}},
            }},
            {"status": "changed", "first_exit_difference": {
                "kind": "aligned_exit", "index": 0, "before": event, "after": event,
            }},
            {"status": "changed", "first_exit_difference": {
                "kind": "aligned_exit", "index": 0, "before": event, "after": another_invocation,
            }},
            {"status": "changed", "first_exit_difference": {
                "kind": "sequence", "index": 0, "before": event, "after": different_value,
            }},
            {"status": "unchanged", "environments": compare("checks:run", runs(
                {"snapshot": snapshot(1)}, {"snapshot": snapshot(2)},
            ))["environments"]},
        ):
            with self.subTest(fields=fields):
                self.source.write_text(json.dumps({
                    "schema_version": 1, "output_changed": False, "first_exit_difference": None, **fields,
                }))
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 0, outcome.stderr)
                document = Document(self.destination.read_text())
                self.assertIn("Inconsistent report", document.text)
                self.assertIn("No comparable exit difference is available", document.text)

    def test_unknown_observation_fields_do_not_affect_evidence(self):
        before = {"snapshot": snapshot([1])}
        after = {"snapshot": snapshot([1])}
        after["snapshot"]["items"][0]["annotation"] = "extra metadata"
        observations = runs(before, after)
        report = compare("checks:run", observations)
        report.update(status="unchanged", output_changed=False)
        document = Document(render_report(report))
        self.assertIn("Captured workload output matched", document.text)
        self.assertNotIn("Inconsistent report", document.text)

        report["status"] = "changed"
        report["first_exit_difference"] = {
            "kind": "aligned_exit", "index": 0, "before": exit_event(before), "after": exit_event(after),
        }
        document = Document(render_report(report))
        self.assertIn("Inconsistent report", document.text)
        self.assertNotIn("First difference among comparable exits", document.text)

    def test_conflicting_output_flag_preserves_independent_exit_evidence(self):
        before, after = {"snapshot": snapshot(1)}, {"snapshot": snapshot(2)}
        observations = runs(before, after)
        observations["before"]["traced"]["trace"]["events"] = [exit_event(before)]
        observations["after"]["traced"]["trace"]["events"] = [exit_event(after)]
        report = compare("checks:run", observations)
        report["output_changed"] = False
        document = Document(render_report(report))
        self.assertIn("Inconsistent report", document.text)
        self.assertIn("Output comparison unavailable", document.text)
        self.assertIn("First difference among comparable exits", document.text)

    def test_imported_unsupported_output_conflicts_with_boolean_claim(self):
        unsupported = {"unsupported": "unsupported value type Example"}
        supported = {"snapshot": snapshot(1)}
        mixed_claim = {**supported, **unsupported}
        for changed, status in ((False, "unchanged"), (True, "changed")):
            for before, after in (
                (unsupported, unsupported),
                (unsupported, supported),
                (supported, unsupported),
                (mixed_claim, supported),
            ):
                with self.subTest(changed=changed, before=before, after=after):
                    report = compare("checks:run", runs(before, after))
                    report.update(status=status, output_changed=changed, first_exit_difference=None)
                    document = Document(render_report(report))
                    self.assertIn("Inconsistent report", document.text)
                    self.assertIn("Output comparison unavailable", document.text)
                    self.assertNotIn("Captured workload output matched", document.text)
                    self.assertNotIn("Captured workload output differed", document.text)

    def test_summary_only_import_preserves_boolean_output_claim(self):
        for changed, status, claim in (
            (False, "unchanged", "Captured workload output matched"),
            (True, "changed", "Captured workload output differed"),
        ):
            with self.subTest(status=status):
                document = Document(render_report({
                    "schema_version": 1, "status": status, "output_changed": changed,
                    "first_exit_difference": None,
                }))
                self.assertIn(claim, document.text)
                self.assertNotIn("Inconsistent report", document.text)

    def test_values_over_preview_budget_do_not_establish_output_equality(self):
        before = {"snapshot": {"type": "str", "value": "x" * (MAX_TEXT + 1)}}
        after = {"snapshot": {"type": "str", "value": "y" * (MAX_TEXT + 1)}}
        report = compare("checks:run", runs(before, after))
        report.update(status="unchanged", output_changed=False)
        document = Document(render_report(report))
        self.assertIn("Output comparison unavailable within the preview budget", document.text)
        self.assertNotIn("Captured workload output matched", document.text)
        self.assertNotIn("Supported output and recorded application exits matched", document.text)

    def test_exit_metadata_remains_comparable_when_payload_preview_is_too_large(self):
        output = {"snapshot": snapshot(1)}
        old = exit_event({"snapshot": {"type": "str", "value": "x" * (MAX_TEXT + 1)}})
        afters = ({**old, "line": 8}, {**old, "kind": "raise", "payload": {"exception": "builtins.TypeError"}})
        for after in afters:
            with self.subTest(kind=after["kind"]):
                observations = runs(output, output)
                observations["before"]["traced"]["trace"]["events"] = [old]
                observations["after"]["traced"]["trace"]["events"] = [after]
                report = compare("checks:run", observations)
                document = Document(render_report(report))
                self.assertIn("First difference among comparable exits", document.text)
                self.assertIn("Captured value exceeds the preview budget", document.text)
                self.assertNotIn("Inconsistent report", document.text)

    def test_changed_exit_metadata_does_not_validate_a_malformed_payload(self):
        output = {"snapshot": snapshot(1)}
        before = exit_event({"snapshot": {"type": "unrecognized", "value": 1}})
        after = {**exit_event(output), "line": 8}
        observations = runs(output, output)
        observations["before"]["traced"]["trace"]["events"] = [before]
        observations["after"]["traced"]["trace"]["events"] = [after]
        document = Document(render_report(compare("checks:run", observations)))
        self.assertIn("Inconsistent report", document.text)
        self.assertNotIn("First difference among comparable exits", document.text)

    def test_ambiguous_exception_payloads_cannot_establish_an_exit_difference(self):
        output = {"snapshot": snapshot(1)}
        after = exit_event({"exception": "builtins.TypeError"}, kind="raise")
        for payload in (
            {"exception": "", "snapshot": snapshot(1)},
            {"exception": "", "snapshot": snapshot(2)},
            {"exception": "builtins.IndexError", "snapshot": snapshot(1)},
            {"snapshot": snapshot(1)},
        ):
            with self.subTest(payload=payload):
                observations = runs(output, output)
                observations["before"]["traced"]["trace"]["events"] = [exit_event(payload, kind="raise")]
                observations["after"]["traced"]["trace"]["events"] = [after]
                document = Document(render_report(compare("checks:run", observations)))
                self.assertIn("Inconsistent report", document.text)
                self.assertNotIn("First difference among comparable exits", document.text)

    def test_partial_unchanged_report_does_not_infer_exit_equality(self):
        for fields in ({}, {"output_changed": None, "first_exit_difference": None}):
            with self.subTest(fields=fields):
                self.source.write_text(json.dumps({"schema_version": 1, "status": "unchanged", **fields}))
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 0, outcome.stderr)
                document = Document(self.destination.read_text())
                self.assertIn("Output comparison unavailable", document.text)
                self.assertNotIn("Recorded application exits matched", document.text)

    def test_invalid_input_and_conflicting_paths_preserve_files(self):
        self.destination.write_text("existing")
        for raw, detail in (("{broken", "valid comparison JSON"), ("[]", "schema_version 1"),
                            ('{"schema_version":2}', "schema version 1"),
                            ('{"schema_version":1,"status":"unknown"}', "expected status")):
            with self.subTest(raw=raw):
                self.source.write_text(raw, encoding="utf-8")
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 2)
                self.assertIn(detail, outcome.stderr)
                self.assertEqual(self.destination.read_text(), "existing")
        self.source.write_text('{"schema_version":1,"status":"incomplete"}')
        original = self.source.read_bytes()
        hardlink = self.base / "same-inode.html"
        hardlink.hardlink_to(self.source)
        for destination, detail in ((self.source, "distinct"), (hardlink, "distinct"),
                                    (self.base / "missing" / "file.html", "Could not render")):
            outcome = self.convert(destination)
            self.assertEqual(outcome.returncode, 2)
            self.assertIn(detail, outcome.stderr)
            self.assertEqual(self.source.read_bytes(), original)

    def test_invalid_numeric_constants_leave_existing_html_intact(self):
        self.destination.write_text("existing")
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                self.source.write_text(
                    '{"schema_version":1,"status":"incomplete","workload":' + token + '}'
                )
                outcome = self.convert()
                self.assertEqual(outcome.returncode, 2)
                self.assertIn("valid comparison JSON", outcome.stderr)
                self.assertEqual(self.destination.read_text(), "existing")

    def test_oversized_json(self):
        with self.source.open("wb") as stream:
            stream.truncate(MAX_REPORT_BYTES + 1)
        outcome = self.convert()
        self.assertEqual(outcome.returncode, 2)
        self.assertIn("16 MiB input limit", outcome.stderr)
        self.assertFalse(self.destination.exists())
