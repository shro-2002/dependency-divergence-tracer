"""Run and report a dependency comparison from the command line."""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .comparison import compare
from .recording import MAX_TRACE_BYTES
from .values import MAX_PAYLOAD, canonical

# Load just the tracer package. Adding the tool's entire site-packages directory
# would leak unrelated packages into the dependency environment being compared.
WORKER_BOOTSTRAP = """\
import importlib.util
import sys

spec = importlib.util.spec_from_file_location(
    "divergence_tracer", sys.argv.pop(1), submodule_search_locations=[]
)
package = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = package
spec.loader.exec_module(package)
from divergence_tracer.worker import main
main()
"""
EXIT_CODES = {"unchanged": 0, "changed": 1, "failed": 2, "incomplete": 3}
PACKAGE_INIT = str(Path(__file__).resolve().with_name("__init__.py"))
WORKER_RESULT_LIMIT = MAX_TRACE_BYTES + MAX_PAYLOAD + 65_536


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate JSON object member")
        result[name] = value
    return result


def run_worker(python, root, entry, mode, timeout, max_events, destination):
    def error(stage, message):
        return {"error": {"stage": stage, "message": message}}

    # Preserve the venv path even if its Python is a symlink to the base interpreter.
    command = [os.path.abspath(python), "-I", "-B", "-c", WORKER_BOOTSTRAP, PACKAGE_INIT,
               str(root), entry, mode, str(max_events), str(destination)]
    try:
        process = subprocess.run(command, cwd=root, timeout=timeout, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        return error("start interpreter", f"{python}: {exc.strerror or type(exc).__name__}")
    except subprocess.TimeoutExpired:
        return error("run worker", f"exceeded {timeout:g} seconds; check the workload or increase --timeout")
    if process.returncode:
        return error("run worker", f"interpreter exited with code {process.returncode}; check the workload directly")
    try:
        with destination.open("rb") as stream:
            raw = stream.read(WORKER_RESULT_LIMIT + 1)
        if len(raw) > WORKER_RESULT_LIMIT:
            return error("read worker result", "worker result exceeded the protocol size limit")
        result = json.loads(raw, object_pairs_hook=unique_object)
        if not isinstance(result, dict) or not {"error", "output"}.intersection(result):
            return error("read worker result", "unexpected worker result")
        return result
    except (OSError, ValueError, RecursionError):
        return error("read worker result", "missing or invalid worker result; check the workload for early termination")


def print_safe(text, *, file=None):
    stream = sys.stdout if file is None else file
    escaped = "".join(character if character.isprintable() else ascii(character)[1:-1] for character in text)
    encoding = getattr(stream, "encoding", None)
    if encoding:
        escaped = escaped.encode(encoding, errors="backslashreplace").decode(encoding)
    print(escaped, file=stream)


def exit_summary(event):
    payload = event["payload"]
    if "exception" in payload:
        return f"raised {payload['exception']}"
    if "unsupported" in payload:
        return "unsupported payload"
    value = payload["snapshot"]
    if "dtype" in value:
        return f"returned {value['type']} dtype={value['dtype']} shape={tuple(value['shape'])}"
    return f"returned {value['type']}"


def location(event):
    if event is None:
        return "no exit at this position"
    return f"{event['file']}:{event['line']} ({event['function']})"


def describe(report):
    print_safe(f"{report['status'].upper()}  {report['workload']}")
    if report["output_changed"] is not None:
        print(f"Workload output {'changed' if report['output_changed'] else 'matched'}")
    difference = report["first_exit_difference"]
    if difference is not None:
        if difference["kind"] == "aligned_exit":
            print("First observed difference among comparable exits")
        else:
            print("First unaligned exit position (sequence changed)")
        for side in ("before", "after"):
            event = difference[side]
            site = location(event)
            if event is not None:
                site += f" [{exit_summary(event)}]"
            print_safe(f"  {side}  {site}")
    # Keep execution failures and comparison-wide issues visible when capture is noisy.
    issues = sorted(report["diagnostics"], key=lambda issue: issue["stage"] in {"capture output", "capture exit"})
    for issue in issues[:10]:
        target = " ".join(part for part in (issue["environment"], issue.get("mode")) if part)
        detail = issue.get("message") or issue.get("exception") or issue.get("unsupported")
        site = f" at {location(issue['location'])}" if issue.get("location") else ""
        hint = f". {issue['hint']}" if "hint" in issue else ""
        print_safe(f"  {target} / {issue['stage']}{site} / {detail}{hint}")
    if len(issues) > 10:
        print(f"  {len(issues) - 10} more diagnostics. Use --json for the full report.")


def write_report(path, contents):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(contents)
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="divergence-tracer")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("compare", help="compare a trusted workload across CPython environments")
    command.add_argument("--before", required=True, help="path to the baseline environment's Python")
    command.add_argument("--after", required=True, help="path to the upgraded environment's Python")
    command.add_argument("--app-root", type=Path, required=True, help="application source and import root")
    command.add_argument("--workload", required=True, help="importable module:callable with no arguments")
    command.add_argument("--json", type=Path, help="write a versioned JSON report to this file")
    command.add_argument("--timeout", type=float, default=30, help="seconds per worker (default 30)")
    command.add_argument("--max-events", type=int, default=2048, help="maximum exits per trace (default 2048)")
    render = commands.add_parser("report", help="render a saved JSON comparison as offline HTML")
    render.add_argument("--json", type=Path, required=True, help="read a schema v1 comparison report")
    render.add_argument("--html", type=Path, required=True, help="write the HTML report to this file")
    args = parser.parse_args(argv)
    if args.command == "report":
        from .html_report import read_report, render_report

        try:
            if args.json.resolve() == args.html.resolve() or (
                args.html.exists() and args.json.exists() and args.json.samefile(args.html)
            ):
                raise ValueError("use distinct JSON input and HTML output paths")
            write_report(args.html, render_report(read_report(args.json)))
        except (OSError, ValueError, RuntimeError) as exc:
            print_safe(f"Could not render HTML report: {exc}", file=sys.stderr)
            return EXIT_CODES["failed"]
        return EXIT_CODES["unchanged"]

    if not args.app_root.is_dir():
        command.error("--app-root must be an existing directory")
    if not re.fullmatch(r"(?:[^\W\d]\w*\.)*[^\W\d]\w*:[^\W\d]\w*", args.workload):
        command.error("--workload must have the form module:callable")
    if not math.isfinite(args.timeout) or not 0 < args.timeout <= 600:
        command.error("--timeout must be greater than 0 and no more than 600 seconds")
    if not 1 <= args.max_events <= 10_000:
        command.error("--max-events must be between 1 and 10000")

    root = args.app_root.resolve()
    runs = {}
    with tempfile.TemporaryDirectory(prefix="divergence-tracer-") as scratch:
        for label, python in (("before", args.before), ("after", args.after)):
            modes = runs[label] = {}
            for mode in ("plain", "traced"):
                modes[mode] = run_worker(python, root, args.workload, mode, args.timeout, args.max_events,
                                         Path(scratch) / f"{label}-{mode}.json")
                if "error" in modes[mode]:
                    break
    report = compare(args.workload, runs)
    describe(report)
    if args.json is not None:
        try:
            write_report(args.json, canonical(report) + "\n")
        except OSError as exc:
            print_safe(f"Could not write report to {args.json}: {exc.strerror}", file=sys.stderr)
            return EXIT_CODES["failed"]
    return EXIT_CODES[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
