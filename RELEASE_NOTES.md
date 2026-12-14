# 0.1.1rc1

This release candidate requires CPython 3.12. It is distributed as a pure-Python wheel and has no runtime dependencies.

- Reports preserve Unicode source names in JSON when terminal encoding requires escapes.
- CLI summaries show worker failures before per-event capture diagnostics.
- The pinned pandas and GeoPandas replays cover changed, unchanged, incomplete and failed comparisons. See the [predictions](validation/PREDICTIONS.md) and [validation results](validation/RESULTS.md).
- The [Linux workflow](.github/workflows/linux-validation.yml) builds the wheel, installs it in a fresh environment, runs the NumPy oracle and regression suite, and retains reports and logs.

The report schema remains version 1. The CLI exit statuses are 0 for unchanged, 1 for changed, 2 for failed and 3 for incomplete. Workloads must be trusted, deterministic and synchronous. Unsupported returns, capture limits and sequence drift can restrict localization. See the [CLI guide](README.md) for the support boundary and replay commands.
