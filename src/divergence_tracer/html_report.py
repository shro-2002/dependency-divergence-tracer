"""Present schema v1 comparison data as an offline, script-free report."""

import json
from html import escape

from .comparison import identity, same
from .values import MAX_DEPTH, MAX_NODES, MAX_TEXT

MAX_REPORT_BYTES = 16 * 1024 * 1024
MAX_DIAGNOSTICS = 50
MAX_VALUE_CHARS = 16_384
SIDES = ("before", "after")
STATUSES = {
    "unchanged": ("Unchanged", "Supported output and recorded application exits matched."),
    "changed": ("Changed", "The comparison observed a difference in output, an exit, or exit order."),
    "failed": ("Failed", "A worker did not finish successfully. Overall comparison results are unavailable."),
    "incomplete": ("Incomplete", "The available evidence cannot establish a complete comparison."),
}
STYLES = """
:root {
  color-scheme: light;
  font: 100%/1.55 system-ui, sans-serif;
  color: #17233a;
  background: #edf2f8;
}
* { box-sizing: border-box; }
body { margin: 0; }
main { max-width: 72rem; margin: auto; padding: clamp(1rem, 4vw, 3rem); }
header, section {
  background: #fff; padding: clamp(1rem, 3vw, 1.75rem);
  border: 1px solid #c8d3e2; border-radius: .8rem; margin-bottom: 1rem;
}
header { border-top: .35rem solid #243d61; }
h1, h2, h3, p { margin: 0; }
h1 { font-size: clamp(1.75rem, 4vw, 2.5rem); letter-spacing: -.035em; line-height: 1.15; }
h2 { font-size: 1.25rem; line-height: 1.3; }
h3 { font-size: 1rem; }
p { margin-top: .5rem; }
.meta { color: #435674; }
.eyebrow { font-size: .875rem; font-weight: 700; color: #435674; margin-bottom: .5rem; }
.status {
  display: inline-block; margin-top: 1rem; padding: .2rem .75rem;
  border-radius: 1rem; font-weight: 700; border: 1px solid currentColor;
}
.unchanged { color: #145435; background: #e6f6eb; }
.changed { color: #25468d; background: #eaf0ff; }
.failed { color: #922536; background: #fff0f2; }
.incomplete { color: #734604; background: #fff3d6; }
.notice { color: #435674; border-top: 1px solid #d5dfeb; padding-top: .7rem; margin-top: 1rem; }
.grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .75rem; margin-top: .9rem; }
.card { min-width: 0; border-radius: .55rem; padding: .85rem 1rem; background: #f3f6fa; }
dl { margin: .5rem 0 0; }
dt { color: #435674; font-size: .875rem; font-weight: 650; margin-top: .4rem; }
dd { margin: 0; }
code, pre { font-family: ui-monospace, SFMono-Regular, Consolas, monospace; }
main, pre { overflow-wrap: anywhere; }
pre {
  white-space: pre-wrap; background: #fff; border: 1px solid #c8d3e2;
  padding: .75rem; border-radius: .4rem; margin: .5rem 0 0;
}
details { margin-top: .75rem; }
summary { cursor: pointer; font-weight: 650; color: #234983; }
summary:focus-visible { outline: .15rem solid #234983; outline-offset: .2rem; }
ul { padding-left: 1.2rem; }
li + li { margin-top: .65rem; }
@media (max-width: 42rem) { .grid { grid-template-columns: 1fr; } }
"""


def validate_report(report):
    if not isinstance(report, dict) or type(report.get("schema_version")) is not int:
        raise ValueError("expected a comparison report with schema_version 1")
    if report["schema_version"] != 1:
        raise ValueError("HTML rendering supports comparison schema version 1")
    if not isinstance(report.get("status"), str) or report["status"] not in STATUSES:
        raise ValueError("expected status unchanged, changed, failed or incomplete")
    return report


def reject_constant(value):
    raise ValueError(f"Invalid JSON numeric constant: {value}")


def read_report(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_REPORT_BYTES + 1)
    if len(raw) > MAX_REPORT_BYTES:
        raise ValueError("JSON report exceeds the 16 MiB input limit")
    try:
        report = json.loads(raw, parse_constant=reject_constant)
    except (ValueError, RecursionError):
        raise ValueError("expected readable, valid comparison JSON") from None
    return validate_report(report)


def mapping(value):
    return value if isinstance(value, dict) else {}


def safe(value):
    if not isinstance(value, (str, int, float)):
        return "Unavailable"
    # Make control and format characters visible, including bidi overrides and surrogates.
    value = str(value)
    preview = "".join(char if char.isprintable() else ascii(char)[1:-1] for char in value[:2048])
    return escape(preview) + ("… See source JSON." if len(value) > 2048 else "")


def field(label, value):
    return f"<dt>{label}</dt><dd>{value}</dd>"


def code(value):
    return f"<code>{safe(value)}</code>"


def card(side, body):
    return f'<article class="card"><h3>{side.title()}</h3>{body}</article>'


def grid(cards):
    return '<div class="grid">' + "".join(cards) + "</div>"


def location(site):
    site = mapping(site)
    return f"<dl>{field('File', code(site.get('file')))}{field('Line', safe(site.get('line')))}" \
           f"{field('Function', code(site.get('function')))}</dl>"


class PreviewLimit(ValueError):
    """An imported snapshot exceeds the recorder's preview budget."""


def snapshot_data(value, *, complete=False):
    """Project documented fields within a shared node and text budget."""
    nodes = MAX_NODES
    text = MAX_TEXT
    # Recorder dtypes are compact (for example, "<f8"). Give their metadata
    # a shared allowance without taking text capacity away from captured values.
    dtype_text = 3 * MAX_NODES

    def bounded_text(value):
        nonlocal text
        text -= len(value)
        if text < 0:
            raise PreviewLimit
        return value

    def visit(value, depth):
        nonlocal nodes, dtype_text
        nodes -= 1
        if nodes < 0 or depth > MAX_DEPTH:
            raise PreviewLimit
        if not isinstance(value, dict):
            return None
        kind = value.get("type")
        if kind not in ("none", "bool", "int", "float", "str", "ndarray", "numpy_scalar", "tuple", "list", "dict"):
            return None
        result = {"type": kind}
        if kind in ("bool", "int", "float", "str"):
            scalar = value.get("value")
            if complete and type(scalar) is not {"bool": bool, "int": int, "float": float, "str": str}[kind]:
                return None
            if isinstance(scalar, str):
                result["value"] = bounded_text(scalar)
            elif isinstance(scalar, int) and scalar.bit_length() > 256:
                raise PreviewLimit
            elif isinstance(scalar, (bool, int, float)):
                result["value"] = scalar
        elif kind in ("ndarray", "numpy_scalar"):
            if isinstance(value.get("dtype"), str):
                dtype_text -= len(value["dtype"])
                if dtype_text < 0:
                    raise PreviewLimit
                result["dtype"] = value["dtype"]
            scalar_class = value.get("scalar_class")
            if complete and kind == "numpy_scalar" and "scalar_class" in value and not (
                isinstance(scalar_class, str) and len(scalar_class) <= 16
            ):
                return None
            if kind == "numpy_scalar" and isinstance(scalar_class, str) and len(scalar_class) <= 16:
                result["scalar_class"] = scalar_class
            for key, limit in (("shape", MAX_DEPTH), ("data", nodes)):
                items = value.get(key)
                if isinstance(items, list):
                    if len(items) > limit:
                        raise PreviewLimit
                    if any(isinstance(item, int) and item.bit_length() > 64 for item in items):
                        raise PreviewLimit
                    result[key] = [item for item in items if isinstance(item, (int, float))]
                    if complete and (
                        len(result[key]) != len(items)
                        or (key == "shape" and any(type(item) is not int or item < 0 for item in items))
                    ):
                        return None
            if complete and not all(key in result for key in ("dtype", "shape", "data")):
                return None
            nodes -= len(result.get("data", ()))
        elif kind in ("tuple", "list"):
            if isinstance(value.get("items"), list):
                result["items"] = [visit(item, depth + 1) for item in value["items"]]
            if complete and ("items" not in result or any(item is None for item in result["items"])):
                return None
        elif kind == "dict":
            if complete and not isinstance(value.get("items"), dict):
                return None
            items = mapping(value.get("items"))
            if len(items) > nodes:
                raise PreviewLimit
            result["items"] = {bounded_text(key): visit(items[key], depth + 1) for key in sorted(items)}
            if complete and any(item is None for item in result["items"].values()):
                return None
        return result

    return visit(value, 0)


def prepare_payload(value):
    value = mapping(value)
    if isinstance(value.get("exception"), str):
        return f"<p>Exception type {code(value['exception'])}</p>", None
    if isinstance(value.get("unsupported"), str):
        return f"<p>Unsupported value. {safe(value['unsupported'])}</p>", None
    try:
        snapshot = snapshot_data(value.get("snapshot"))
    except PreviewLimit:
        return "<p>Captured value exceeds the preview budget. See the source JSON.</p>", None
    if not snapshot or "type" not in snapshot:
        return '<p class="meta">No captured value available.</p>', None
    metadata = field("Type", code(snapshot["type"]))
    if "scalar_class" in snapshot:
        metadata += field("Scalar class", code(snapshot["scalar_class"]))
    if "dtype" in snapshot:
        metadata += field("Dtype", code(snapshot["dtype"]))
    if "shape" in snapshot:
        metadata += field("Shape", code(json.dumps(snapshot["shape"])))
    data = next((snapshot[key] for key in ("value", "data") if key in snapshot), None)
    if data is not None:
        inline = json.dumps(data, ensure_ascii=True)
        if len(inline) <= 120:
            metadata += field("Value", code(inline))
    return f"<dl>{metadata}</dl>", snapshot


def paired_payloads(values):
    results = {side: prepare_payload(values[side]) for side in SIDES}
    snapshots = {side: snapshot for side, (_, snapshot) in results.items() if snapshot is not None}
    previews = {side: json.dumps(snapshot, indent=2, sort_keys=True) for side, snapshot in snapshots.items()}
    # If indentation hides a captured difference on either side, format both
    # previews compactly so they remain directly comparable.
    if any(len(preview) > MAX_VALUE_CHARS for preview in previews.values()):
        previews = {
            side: json.dumps(snapshot, sort_keys=True, separators=(",", ":"))
            for side, snapshot in snapshots.items()
        }
    rendered = {}
    for side, (body, _) in results.items():
        if side in previews:
            preview = previews[side]
            if len(preview) > MAX_VALUE_CHARS:
                preview = preview[:MAX_VALUE_CHARS] + "\n… Preview shortened. See the source JSON for the full snapshot."
            body += f"<details><summary>View captured value</summary><pre>{escape(preview)}</pre></details>"
        rendered[side] = body
    return rendered


def exit_observation(event, rendered_payload):
    if not isinstance(event, dict):
        return '<p class="meta">No exit available at this position.</p>'
    caller = event.get("caller")
    context = field("Exit kind", code(event.get("kind")))
    context += field("Function definition line", safe(event.get("definition_line")))
    if isinstance(caller, list) and len(caller) == 3:
        file, function, line = caller
        context += field("In-scope caller", f"{code(file)} · line {safe(line)} · {code(function)}")
    return (f"{location(event)}{rendered_payload}"
            f"<details><summary>View exit context</summary><dl>{context}</dl></details>")


def observed_exit(difference, status):
    difference = mapping(difference)
    kind = difference.get("kind")
    if kind == "aligned_exit":
        heading = "First difference among comparable exits"
        explanation = "The comparison paired these observations by exit identity."
    elif kind == "sequence":
        heading = "Exit sequence diverged"
        explanation = "Pairing stopped at this position. The two sides can represent different calls."
    else:
        message = {
            "unchanged": "Recorded application exits matched.",
            "changed": "The report contains no exit difference.",
        }.get(status, "No comparable exit difference is available.")
        return f"<section><h2>Application exits</h2><p>{message}</p></section>"
    index = difference.get("index")
    position = f' <span class="meta">Trace index {safe(index)} (zero-based).</span>' if type(index) is int else ""
    payloads = paired_payloads({side: mapping(difference.get(side)).get("payload") for side in SIDES})
    observations = grid(card(side, exit_observation(difference.get(side), payloads[side])) for side in SIDES)
    return f"<section><h2>{heading}</h2><p>{explanation}{position}</p>{observations}</section>"


def run(environment, mode):
    return mapping(mapping(environment.get("runs")).get(mode))


def environment_info(environment):
    plain, traced = (run(environment, mode) for mode in ("plain", "traced"))
    parity = environment.get("parity")
    if parity is True:
        parity_text = "Matched"
    elif parity is False:
        parity_text = "Mismatch"
    else:
        parity_text = "Unavailable"
    python = field("Python · monitoring off", code(plain.get("python")))
    python += field("Python · monitoring on", code(traced.get("python")))
    return f"<dl>{field('Monitoring parity', parity_text)}{python}</dl>"


def diagnostic(issue):
    heading = " · ".join(safe(issue[key]) for key in ("environment", "mode", "stage") if key in issue)
    parts = [f"<strong>{heading or 'Diagnostic'}</strong>"]
    for key in ("exception", "message", "unsupported", "hint"):
        if isinstance(issue.get(key), str):
            parts.append(f"<p>{safe(issue[key])}</p>")
    if isinstance(issue.get("location"), dict):
        parts.append(location(issue["location"]))
    return "<li>" + "".join(parts) + "</li>"


def diagnostic_list(issues):
    body = "<ul>" + "".join(diagnostic(issue) for issue in issues[:MAX_DIAGNOSTICS]) + "</ul>"
    remaining = len(issues) - MAX_DIAGNOSTICS
    if remaining > 0:
        body += f"<p>{remaining} additional entries are available in the source JSON.</p>"
    return body


def issues_sections(report, environments):
    records = report.get("diagnostics")
    issues = [issue for issue in records if isinstance(issue, dict)] if isinstance(records, list) else []
    # Worker errors also appear in diagnostics. Use the run records to identify failures
    # without treating an unknown diagnostic stage as an execution failure.
    failures = []
    for side in SIDES:
        for mode in ("plain", "traced"):
            error = run(environments[side], mode).get("error")
            if isinstance(error, dict):
                failures.append({**error, "environment": side, "mode": mode})
    remaining = [issue for issue in issues if issue not in failures]
    failure_section = ""
    if failures or report["status"] == "failed":
        body = diagnostic_list(failures) if failures else "<p>Worker failure details are unavailable.</p>"
        failure_section = f"<section><h2>Execution failures</h2>{body}</section>"
    # Put comparison-wide issues ahead of repetitive unsupported exit diagnostics.
    def priority(issue):
        stage = issue.get("stage")
        if stage == "capture exit":
            return 2
        return 1 if stage == "capture output" else 0

    remaining.sort(key=priority)
    if remaining:
        body = diagnostic_list(remaining)
        diagnostics = f"<details open><summary>View diagnostic entries</summary>{body}</details>"
    else:
        diagnostics = '<p class="meta">No diagnostic entries available.</p>'
    return failure_section, f"<section><h2>Capture and comparison diagnostics</h2>{diagnostics}</section>"


def observation_fields(payload, kind):
    if "unsupported" in payload:
        return None
    if kind == "raise":
        label = payload.get("exception")
        if "snapshot" not in payload and isinstance(label, str) and label.strip():
            return {"exception": label}
        return None
    if "exception" in payload:
        return None
    snapshot = snapshot_data(payload.get("snapshot"), complete=True)
    return {"snapshot": snapshot} if snapshot is not None else None


def has_exit_evidence(difference):
    difference = mapping(difference)
    index = difference.get("index")
    if type(index) is not int or index < 0:
        return False
    events = []
    for side in SIDES:
        event = difference.get(side)
        if event is None:
            continue
        event = mapping(event)
        caller = event.get("caller")
        if (not isinstance(event.get("file"), str) or not isinstance(event.get("function"), str)
                or type(event.get("line")) is not int or type(event.get("definition_line")) is not int
                or "caller" not in event
                or event.get("kind") not in ("return", "raise") or not mapping(event.get("payload"))):
            return False
        if caller is not None and (not isinstance(caller, list) or len(caller) != 3
                                   or not all(isinstance(label, str) for label in caller[:2])
                                   or type(caller[2]) is not int):
            return False
        events.append(event)
    kind = difference.get("kind")
    if kind == "sequence":
        return len(events) == 1 or (len(events) == 2 and identity(events[0]) != identity(events[1]))
    if kind != "aligned_exit" or len(events) != 2 or identity(events[0]) != identity(events[1]):
        return False
    before, after = events
    metadata_changed = before["line"] != after["line"] or before["kind"] != after["kind"]
    observations = []
    for event in events:
        payload = event["payload"]
        try:
            fields = observation_fields(payload, event["kind"])
        except PreviewLimit:
            if metadata_changed:
                continue
            return False
        if fields is None:
            return False
        observations.append(fields)
    try:
        return metadata_changed or not same(*observations)
    except (ValueError, RecursionError):
        return False


def output_fields_conflict(changed, outputs):
    if changed is None:
        return False
    if type(changed) is not bool:
        return True
    if any("unsupported" in mapping(outputs[side]) for side in SIDES):
        return True
    snapshots = [mapping(outputs[side]).get("snapshot") for side in SIDES]
    if not all(isinstance(snapshot, dict) for snapshot in snapshots):
        return False
    try:
        before, after = (snapshot_data(snapshot, complete=True) for snapshot in snapshots)
        return before is None or after is None or changed != (not same(before, after))
    except PreviewLimit:
        # A claimed output result cannot be verified within the import budget.
        return None
    except (ValueError, RecursionError):
        return True


def render_report(report):
    validate_report(report)
    status = report["status"]
    title, description = STATUSES[status]
    entries = mapping(report.get("environments"))
    environments = {side: mapping(entries.get(side)) for side in SIDES}
    failures, diagnostics = issues_sections(report, environments)
    changed = report.get("output_changed")
    outputs = {side: run(environments[side], "plain").get("output") for side in SIDES}
    output_check = output_fields_conflict(changed, outputs)
    output_conflict = output_check is True
    output_unverified = output_check is None
    difference = report.get("first_exit_difference")
    has_difference = has_exit_evidence(difference)
    has_failed_parity = any(environment.get("parity") is False for environment in environments.values())
    has_trace_issues = any(
        mapping(run(environment, "traced").get("trace")).get("issues")
        for environment in environments.values()
    )
    has_worker_error = any(
        "error" in run(environment, mode)
        for environment in environments.values() for mode in ("plain", "traced")
    )
    incomplete_details = (
        (status == "unchanged" and (changed is not False or "first_exit_difference" not in report))
        or (status in ("unchanged", "changed") and output_unverified and not has_difference)
    )
    output_inconsistent = (
        output_conflict or has_worker_error or (status == "unchanged" and changed is True)
        or (status == "failed" and type(changed) is bool)
    )
    trace_conflict = has_failed_parity or has_trace_issues
    exit_conflict = (
        (difference is not None and not has_difference)
        or (has_difference and (trace_conflict or has_worker_error or status in ("unchanged", "failed")))
        or (status in ("changed", "unchanged") and trace_conflict)
    )
    inconsistent = (
        exit_conflict or output_conflict
        or (status != "failed" and has_worker_error)
        or (status == "unchanged" and changed is True)
        or (status == "changed" and changed is False and "first_exit_difference" in report and difference is None)
        or (status == "failed" and type(changed) is bool)
    )
    notice = ""
    exit_status = status
    if inconsistent:
        description = "The imported report contains conflicting comparison fields."
        notice = '<p class="notice" role="alert"><strong>Inconsistent report.</strong> Verify the source JSON before relying on this outcome.</p>'
    elif incomplete_details:
        description = f"The source lists this comparison as {status}. Comparison details are incomplete."
    if inconsistent or incomplete_details or "first_exit_difference" not in report:
        exit_status = "incomplete"
    if output_unverified:
        output_text = "Output comparison unavailable within the preview budget."
    elif output_inconsistent:
        output_text = "Output comparison unavailable."
    elif changed is True:
        output_text = "Captured workload output differed."
    elif changed is False:
        output_text = "Captured workload output matched."
    else:
        output_text = "Output comparison unavailable."
    payloads = paired_payloads(outputs)
    values = grid(card(side, payloads[side]) for side in SIDES)
    metadata = grid(card(side, environment_info(environments[side])) for side in SIDES)
    exits = observed_exit(None if exit_conflict else difference, exit_status)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Dependency comparison</title>
<style>{STYLES}</style>
</head>
<body>
<main>
<header>
<p class="eyebrow">Divergence Tracer</p>
<h1>Dependency comparison</h1>
<p>Workload {code(report.get('workload'))}</p>
<p class="status {status}">{title}</p>
<p>{description}</p>
{notice}<p class="notice"><strong>Sensitive data.</strong> Captured values and diagnostic paths may be sensitive. Review before sharing.</p>
</header>
{failures}
{exits}
<section>
<h2>Workload output</h2><p>{output_text} Values come from runs with monitoring off.</p>
{values}
</section>
<section>
<h2>Environments and monitoring parity</h2>
<p class="meta">Parity compares supported workload output with monitoring off and on in the same environment.</p>
{metadata}
</section>
{diagnostics}
<section>
<h2>How to read observations</h2>
<p>Reported locations show where the tracer observed application behavior. Establishing a root cause requires investigating the code and dependency behavior leading to that point.</p>
<details><summary>View report scope</summary>
<p>The source JSON uses schema version 1 and contains the full recorded events. Python versions appear when recorded. Dependency versions and environment settings are outside this schema.</p>
</details>
</section>
</main>
</body>
</html>
"""
