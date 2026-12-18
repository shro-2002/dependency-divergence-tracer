# Dependency Upgrade Divergence Tracer

Compare a deterministic Python workload before and after a dependency upgrade. The tracer checks the workload's returned value and reports the first observed difference among comparable application exits, or where the exit sequences stop lining up. A reported location identifies an observation in application code. Establishing the root cause requires separate investigation.

## Quickstart

From a checkout, install [uv](https://docs.astral.sh/uv/getting-started/installation/) and create three CPython 3.12.13 environments. Release validation uses uv 0.13.4, pinned with wheel hashes in [`.github/uv.txt`](.github/uv.txt). The tracer has zero runtime dependencies. Building it from source uses the pinned setuptools backend. Only the application environments need NumPy. The demo installs NumPy 1.26.4 before the upgrade and 2.0.2 after it from the supplied hash-pinned files. Use a platform for which those files list a compatible wheel.

```sh
uv venv --python 3.12.13 .venv-tracer
uv pip install --python .venv-tracer/bin/python --build-constraints validation/build.txt .
uv venv --python 3.12.13 .venv-before
uv pip install --python .venv-before/bin/python --require-hashes -r examples/dependency-upgrade/before.txt
uv venv --python 3.12.13 .venv-after
uv pip install --python .venv-after/bin/python --require-hashes -r examples/dependency-upgrade/after.txt

demo=$(mktemp -d)
cp -r consumer fixtures.py examples/dependency-upgrade/checks.py "$demo/"
compare_exit=0
.venv-tracer/bin/divergence-tracer compare \
  --before .venv-before/bin/python --after .venv-after/bin/python \
  --app-root "$demo" --workload checks:meter_reading --json "$demo/comparison.json" || compare_exit=$?
printf 'Comparison exit: %s\n' "$compare_exit"
.venv-tracer/bin/divergence-tracer report --json "$demo/comparison.json" --html "$demo/comparison.html"
printf 'Open %s/comparison.html in a browser\n' "$demo"
```

Expect exit `1` and a changed NumPy scalar at `consumer/calibration.py:7`. The [GitHub Actions example](examples/dependency-upgrade/README.md) runs both ordinary test suites before comparing and shows the actual hosted upgrade and unchanged control with offline report screenshots. For a wheel installation, see the [release notes](RELEASE_NOTES.md#install-or-rebuild-the-wheel).

## Run on your application

Install the baseline and upgraded dependencies using your application's normal environment manager. Pass paths to their Python executables. The workload must be a trusted, synchronous, zero-argument callable that returns its result. Its module must be importable from `--app-root` or installed in both environments. `--app-root` is also the working directory of each run and the boundary for application sources. For a `src` layout, make the package importable in both environments or point `--app-root` at `src` if the workload can run from there.

```sh
.venv-tracer/bin/divergence-tracer compare \
  --before /path/to/baseline/bin/python \
  --after /path/to/upgraded/bin/python \
  --app-root /path/to/application \
  --workload checks.upgrade:replay \
  --json report.json
```

For example, `checks/upgrade.py` could call an application reader with a fixed string and return the parsed fields as a dictionary. Keep external state stable and make the workload safe to repeat. The CLI runs it up to four times in fresh processes, once with monitoring disabled and once enabled per environment. It checks exact equality of each pair of supported workload outputs. Files, database writes, timing, stdout and other side effects are outside that parity check. Worker stdout and stderr are discarded.

**Use trusted workload code and trusted Python environments only.** The workers execute with your permissions, inherit the ordinary process environment, and can access your files and network. Subprocesses provide independent interpreter state and do not constitute a security sandbox. Reports can contain sensitive values from both the top-level result and intermediate returns throughout the scoped call tree. Use synthetic or sanitized inputs throughout that tree, keep sensitive runs local, and inspect JSON and HTML before sharing either file.

## Read the results

| Exit | Status | Meaning |
|---:|---|---|
| 0 | `unchanged` | Supported workload outputs and recorded application exits matched. |
| 1 | `changed` | A complete comparison observed a different output, exit, or exit sequence. |
| 2 | `failed` | Invalid usage, interpreter or workload failure, timeout, or report write error. |
| 3 | `incomplete` | Capture was missing, unsupported or truncated, or parity failed. Observed changes may still appear. |

The CLI reports file, line, qualified function name and exit outcome when available. `--json` writes a report with `schema_version: 1`, `status`, `output_changed`, `first_exit_difference`, per-environment runs and parity, and diagnostic entries. Unavailable comparisons use `null`. An `aligned_exit` pairs the same exit identity. A `sequence` difference shows the two observations at the point where pairing stopped, with `null` for a missing side. Treat these positions as a starting point for inspection. CI can use the exit code directly. Validation failures from argument parsing occur before a report can be written.

Workload results and return payloads support exact built-in `None`, booleans, integers, finite floats, strings, lists, tuples and dictionaries with string keys. Optional NumPy support covers bounded, exact `ndarray` and supported scalar types with boolean, integer or finite real-float dtypes up to eight bytes. NumPy JSON payloads contain dtype, shape and C-order flattened data. New scalar payloads also record `scalar_class` in schema v1. Older reports still render with the fields they recorded. Comparisons preserve the recorded types, Unicode code points and floating-point sign of zero. Strings and dictionary keys containing surrogate code points, and NumPy dtypes with custom metadata, produce incomplete capture. A caught exception unwinding through a scoped function records its qualified type. An exception escaping the workload is an execution failure. The tracer captures return values and exception types without recording arguments, local variables, exception messages or process output.

Each snapshot is limited to 256 nodes, nesting depth 8, 1,024 total string characters, 256 bits per integer and 16 KiB of JSON. Each trace has a 2 MiB event budget plus a default 2,048-exit limit (`--max-events`). Worker timeout defaults to 30 seconds per process (`--timeout`). These limits govern tracer capture and direct workers. The workload manages its own memory, side effects and child processes.

The collector observes synchronous Python exits during the callable and excludes imports performed while loading the entry point, installed dependency directories, and symlinks that resolve outside the application. Use single-threaded workloads. Native internals, yields, asynchronous behavior, subprocess activity and changes that cancel before a Python exit are outside coverage. Repeated calls at the same sites can remain indistinguishable. [Architecture](ARCHITECTURE.md)

## Open a comparison in a browser

```sh
.venv-tracer/bin/divergence-tracer report --json report.json --html report.html
```

Open `report.html` directly in your browser. The command converts a saved schema v1 report without running the workload or changing the source JSON. It returns 0 when it writes HTML, including for a saved failed or incomplete comparison, and 2 for invalid input or a write failure. For CI gating, continue to use the exit code from `compare`.

The offline page shows the comparison status, workload output, application exit observations, monitoring parity, execution failures and capture diagnostics. Expand captured values and exit context for technical details. Python versions appear when available in the report. Dependency inventories are outside schema v1. An incomplete comparison can contain a matching workload output or an observed difference.

The renderer accepts up to 16 MiB of JSON and shortens long values and diagnostic lists for display. Use the original JSON for the complete record. **Review both files before sharing.** They may contain sensitive captured values or diagnostic paths. HTML escaping prevents captured content from being interpreted as markup. It does not redact the data.

## Performance

Use a small, deterministic workload that exercises the dependency calls you care about. Each comparison runs up to four fresh workers. The benchmark measures paired added capture time after imports and excludes process launch, dependency setup and report rendering.

The audited M7.2 candidate measured standalone scalar medians of 4.737 ms on macOS arm64 and 13.310 and 13.753 ms on two shared Ubuntu 24.04 AMD EPYC 7763 runners using CPython 3.12.13. In a separate interleaved comparison on those runners, the optimized wheel measured 13.344 and 13.743 ms for 1,500 scalar calls, 13.742 and 14.119 ms for 512 JSON records, and 2.958 and 2.809 ms for 48 NumPy solves. The scalar and JSON budgets are 15 ms each. The solver budgets are 5 ms and 35% relative overhead.

CPU model and shared-host load can affect the measurements. Earlier candidate runs exceeded the scalar budget, and the two optimized Ubuntu samples leave limited headroom for both scalar and JSON workloads. Cheap Python calls can incur substantial relative overhead. Other hardware classes, contention levels and application workloads will need their own measurements. Use these figures for bounded offline verification. [Budgets and method](validation/PERFORMANCE.md)

## Comparison with other tools

In a seven-fixture evaluation, Divergence Tracer localized the NumPy promotion change at an application exit. On that fixture, upgrade-anything 0.1.0 had no eligible call replay and the BBCFixer Python recorder at `4ec1f10` recorded no boundary calls. Upgrade-anything also detected the pandas inferred-dtype drift. Both other tools surfaced the failing GeoPandas test. The evaluation exercised selected recorder and gate components, used different GeoPandas installations to suit each tool's scope, and did not measure comparable overhead or full managed upgrade and repair workflows.

## Reproduce the tests

```sh
./run-mvp-tests.sh
```

The runner builds and installs a wheel into a fresh tool environment. It provisions CPython 3.12.13 with NumPy 1.26.4 and 2.0.2 for the dependency pair, runs both original smoke suites, runs all six cases through the installed entry point, and tests generic workloads, limits and failure handling. Set `UV_OFFLINE=1` to replay with a warm cache. macOS arm64 was used for Milestone 1 verification.

Set `C1_ARTIFACT_DIR` to retain the six NumPy reports, an incomplete-comparison report and their CLI logs. The [Linux workflow](.github/workflows/linux-validation.yml) validates the wheel, renders the archived cases and uploads reports, logs and paired benchmark samples.

To replay the pandas cases and an upstream GeoPandas regression, run `./validation/replay.sh /path/to/reports` from a Git checkout. The replay uses a separately installed wheel, pinned dependency environments and a disposable checkout of the consumer. [Predictions and pins](validation/PREDICTIONS.md) · [Validation results](validation/RESULTS.md)

The original spike remains runnable with `./run-spike.sh > report.json` and `python3 verify_spike.py report.json`. [Spike results](RESULTS.md) · [Pre-run oracle](CASES.md)

See the [release notes](RELEASE_NOTES.md) and [MIT license](LICENSE).
