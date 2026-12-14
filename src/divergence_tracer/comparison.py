"""Compare ordered observations without guessing how to realign changed traces."""

from collections import Counter
from itertools import zip_longest

from .values import canonical


def same(before, after):
    return canonical(before) == canonical(after)


def identity(event):
    caller = event["caller"]
    return event["file"], event["function"], event["definition_line"], tuple(caller or ())


def first_exit_difference(before, after):
    old_keys, new_keys = [identity(event) for event in before], [identity(event) for event in after]
    same_sequence = old_keys == new_keys
    old_counts, new_counts = Counter(old_keys), Counter(new_keys)
    for index, (old, new) in enumerate(zip_longest(before, after)):
        if old is None or new is None or old_keys[index] != new_keys[index]:
            return {"kind": "sequence", "index": index, "before": old, "after": new}
        key = old_keys[index]
        if not same_sequence and (old_counts[key] != 1 or new_counts[key] != 1):
            continue
        if "unsupported" in old["payload"] or "unsupported" in new["payload"]:
            continue
        if not same(old, new):
            return {"kind": "aligned_exit", "index": index, "before": old, "after": new}
    return None


def compare(entry, runs):
    report = {"schema_version": 1, "workload": entry, "environments": {}, "diagnostics": []}
    diagnostics = report["diagnostics"]
    failure = False
    for label, modes in runs.items():
        environment = report["environments"][label] = {"runs": modes, "parity": None}
        for mode, result in modes.items():
            if "error" in result:
                failure = True
                diagnostics.append({"environment": label, "mode": mode, **result["error"]})
                continue
            if "unsupported" in result["output"]:
                diagnostics.append({"environment": label, "mode": mode, "stage": "capture output",
                                    **result["output"]})
            if mode == "traced":
                for issue in result["trace"]["issues"]:
                    diagnostics.append({"environment": label, "mode": mode, "stage": "record trace",
                                        "message": issue})
                for event in result["trace"]["events"]:
                    if "unsupported" in event["payload"]:
                        diagnostics.append({"environment": label, "mode": mode, "stage": "capture exit",
                                            "location": {key: event[key] for key in ("file", "line", "function")},
                                            **event["payload"]})
        plain = modes["plain"].get("output")
        traced = modes.get("traced", {}).get("output")
        if plain is not None and traced is not None and "snapshot" in plain and "snapshot" in traced:
            environment["parity"] = same(plain, traced)
            if not environment["parity"]:
                diagnostics.append({"environment": label, "stage": "check parity",
                                    "message": "workload output differs with monitoring enabled"})
    report.update(status="failed" if failure else "incomplete", output_changed=None, first_exit_difference=None)
    if failure:
        return report
    old, new = runs["before"], runs["after"]
    if all("snapshot" in run["plain"]["output"] for run in (old, new)):
        report["output_changed"] = not same(old["plain"]["output"], new["plain"]["output"])
    traces = [run["traced"]["trace"] for run in (old, new)]
    parity_failed = any(environment["parity"] is False for environment in report["environments"].values())
    if not parity_failed and not any(trace["issues"] for trace in traces):
        report["first_exit_difference"] = first_exit_difference(traces[0]["events"], traces[1]["events"])
    if not diagnostics:
        changed = report["output_changed"] or report["first_exit_difference"] is not None
        report["status"] = "changed" if changed else "unchanged"
    return report
