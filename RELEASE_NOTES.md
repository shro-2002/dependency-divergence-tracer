# 0.1.1rc2

- Convert a saved schema v1 comparison to a self-contained HTML report with `divergence-tracer report --json report.json --html report.html`. Imported snapshots use a shared projection budget before formatting.
- Reduce monitoring work on supported scalar returns, reuse the canonical JSON encoder and count trace bytes without sorting keys. The trace byte quota, value types and report schema are unchanged.
- Validate the installed wheel with pinned NumPy, pandas and GeoPandas replays, deterministic HTML generation and a paired monitoring benchmark on Linux. See the [acceptance envelope](validation/PERFORMANCE.md) and [release skill](.agents/skills/validate-divergence-release/SKILL.md).

Use this candidate for bounded offline verification of trusted synchronous workloads. High-frequency Python calls can see large relative overhead. Unsupported pandas and GeoPandas objects can produce incomplete captures, and application exits do not expose the native call stack. Review JSON and HTML values before sharing. See the [CLI guide](README.md) for expected statuses and limits.

# 0.1.1rc1

This release candidate requires CPython 3.12. It is distributed as a pure-Python wheel and has no runtime dependencies.

- Reports preserve Unicode source names in JSON when terminal encoding requires escapes.
- CLI summaries show worker failures before per-event capture diagnostics.
- The pinned pandas and GeoPandas replays cover changed, unchanged, incomplete and failed comparisons. See the [predictions](validation/PREDICTIONS.md) and [validation results](validation/RESULTS.md).
- The [Linux workflow](.github/workflows/linux-validation.yml) builds the wheel, installs it in a fresh environment, runs the NumPy oracle and regression suite, and retains reports and logs.

The report schema remains version 1. The CLI exit statuses are 0 for unchanged, 1 for changed, 2 for failed and 3 for incomplete. Workloads must be trusted, deterministic and synchronous. Unsupported returns, capture limits and sequence drift can restrict localization. See the [CLI guide](README.md) for the support boundary and replay commands.
