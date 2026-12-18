# 0.1.1

- Preserve Unicode code points and dictionary keys in supported values. Report surrogate-bearing text as incomplete and reject duplicate JSON names when decoding worker results.
- Record NumPy scalar class identity in the optional schema v1 `scalar_class` field. Older reports remain readable. Comparison exit codes are unchanged.
- Identify unsupported types without invoking their application metadata hooks. Use trusted Python environments and synchronous workloads.
- Warn about contradictory imported report evidence and withhold unsupported exit claims. Verify scoped GeoPandas trace evidence in the release replay.
- Use patched, hash-pinned build and validation wheels. The tracer wheel declares zero runtime dependencies.
- Snapshot bounded, exact built-in integer returns before setting up recursive traversal. The same capture bounds and typed representation apply. The paired Ubuntu measurements and limits are in the [performance notes](README.md#performance).

## Install or rebuild the wheel

Use the final wheel and its companion `SHA256SUMS` and `BUILD.txt` from the same distribution directory. Verify the checksum and confirm that the build record names the intended final source revision.

```sh
shasum -a 256 -c SHA256SUMS
uv venv --python 3.12.13 .venv-tracer
uv pip install --python .venv-tracer/bin/python --no-deps ./dependency_divergence_tracer-0.1.1-py3-none-any.whl
.venv-tracer/bin/divergence-tracer --help
```

To rebuild, check out the revision recorded in `BUILD.txt` in a clean Git clone. Use CPython 3.12.13 and the uv pin in [`.github/uv.txt`](.github/uv.txt), then run `bash validation/release.sh NEW_ARTIFACT_DIRECTORY`. The runner derives the build epoch from the commit and records the wheel checksum and build metadata.

## Historical candidates

### 0.1.1rc3

The archived M7 candidate and M7.2 optimization both use version 0.1.1rc3. Keep their distributions separate and verify each original checksum.

| Candidate | Source revision | Wheel SHA-256 |
|---|---|---|
| M7 | `8fb033a2e32d53499376ae390ddce20585f40e4c` | `17d6614aeaa341badf0eb061418f910c59cf7fe0e551b589441d869f8b4cce74` |
| M7.2 | `1b538bb8b6b711e94c0840f35ef177ef6b37e316` | `5673bfff21645875e04075a30423f3a8a5af10557e696cfb2c2f5e13ec548d4b` |

### Earlier unpublished 0.1.1 proposal

Proposed release of the CPython 3.12 CLI. Changes since the earlier candidate include the reviewed offline HTML report, lower capture overhead on supported values, and a developer guide with a hosted dependency-upgrade example. Schema v1 and the four comparison exit codes remain the report contract.

The hosted example observed a NumPy precision change after both ordinary test suites passed. The [example](examples/dependency-upgrade/README.md) shows the changed and unchanged reports and the gate's behavior. The [CLI guide](README.md) covers supported values, capture limits and conditions that produce incomplete reports. The tool is intended for bounded verification of trusted synchronous workloads.

## Install or rebuild the historical 0.1.1 wheel

The archived proposal at `150f2a989731fa3c5ed987b06dfd7a8d88d1d472` uses the same wheel filename as the final build. Identify it by its revision and archived SHA-256 `e5636d0d13bcc2d67c289a4230d6c2b7f1eb5bfe6da900c3fbd1656bac3b193f`. Obtain the proposed wheel and its accompanying `SHA256SUMS` and `BUILD.txt` from the release owner. From the artifact directory, verify before installing.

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
