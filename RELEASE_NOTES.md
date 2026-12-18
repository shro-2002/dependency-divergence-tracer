# 0.1.1rc3

This candidate replaces the proposed 0.1.1 build. The final patch version remains 0.1.1 after approval.

- Preserve supported Unicode code points and dictionary keys. Capture reports surrogate-bearing text as incomplete and rejects duplicate JSON names in worker results.
- Distinguish NumPy scalar classes with the optional schema v1 `scalar_class` field. Older reports remain readable. Compare exit codes are unchanged.
- Inspect unsupported object types without invoking their metadata hooks. Unsupported values produce incomplete capture. Running Python code still requires a trusted workload and trusted environments.
- Flag contradictory imported reports, verify expected GeoPandas trace evidence and pin patched build and validation wheels.

## Install or rebuild the wheel

From the directory containing the candidate wheel and checksum, run these commands.

```sh
shasum -a 256 -c SHA256SUMS
uv venv --python 3.12.13 .venv-tracer
uv pip install --python .venv-tracer/bin/python --no-deps dependency_divergence_tracer-0.1.1rc3-py3-none-any.whl
.venv-tracer/bin/divergence-tracer --help
```

To rebuild from its exact clean checkout, use CPython 3.12.13 and the uv pin in `.github/uv.txt`, then run `bash validation/release.sh NEW_ARTIFACT_DIRECTORY`. The runner derives the build epoch from the commit and records the wheel checksum and build metadata.

## Historical releases

### 0.1.1 proposed

Proposed release of the CPython 3.12 CLI. Changes since the earlier candidate include the reviewed offline HTML report, lower capture overhead on supported values, and a developer guide with a hosted dependency-upgrade example. Schema v1 and the four comparison exit codes remain the report contract.

The hosted example observed a NumPy precision change after both ordinary test suites passed. The [example](examples/dependency-upgrade/README.md) shows the changed and unchanged reports and the gate's behavior. The [CLI guide](README.md) covers supported values, capture limits and conditions that produce incomplete reports. The tool is intended for bounded verification of trusted synchronous workloads.

## Install or rebuild the historical 0.1.1 wheel

Obtain the proposed wheel and its accompanying `SHA256SUMS` and `BUILD.txt` from the release owner. From the artifact directory, verify before installing.

```sh
shasum -a 256 -c SHA256SUMS
uv venv --python 3.12.13 .venv-tracer
uv pip install --python .venv-tracer/bin/python --no-deps ./dependency_divergence_tracer-0.1.1-py3-none-any.whl
.venv-tracer/bin/divergence-tracer --help
```

To rebuild, check out the exact revision in `BUILD.txt` in a clean clone. Use CPython 3.12.13 and uv 0.11.21. The build configuration pins setuptools. Run the following from the repository root, using an empty output directory outside the checkout.

```sh
export SOURCE_DATE_EPOCH=$(git log -1 --format=%ct)
uv --no-config build --python 3.12.13 --wheel --out-dir /path/to/empty-artifact-dir
```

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
