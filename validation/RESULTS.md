# Milestone 2 validation

Verified on macOS arm64 with CPython 3.12.13. The installed wheel passed all 16 MVP tests and both original three-test smoke suites. The six NumPy reports and the original spike replay matched the Milestone 1 files byte for byte. The Ubuntu 24.04 workflow passed static validation. This report records the Milestone 2 local runs. The workflow retains separate hosted verification logs and reports. [Workflow](../.github/workflows/linux-validation.yml)

## Pandas 2.3.3 to 3.0.0

Both environments used NumPy 2.2.6 and identical transitive pins. These cases exercised the Python-backed string implementation. [Prediction record](PREDICTIONS.md) · [pandas release notes](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html) · [String migration guide](https://pandas.pydata.org/pandas-docs/version/3.0/user_guide/migration-3-strings.html)

| Case | Before | After | CLI result |
|---|---|---|---|
| Inferred dtype | `object` | `str` | Changed at `workloads.py:7` |
| Cast and check missingness | `False` | `True` | Changed at `workloads.py:16` |
| Mutate shallow copy, then read original | `99` | `10` | Changed at `workloads.py:28` |
| Explicit object dtype | `object` | `object` | Unchanged |
| Check missingness without cast | `True` | `True` | Unchanged |
| Mutate deep copy, then read original | `10` | `10` | Unchanged |
| Return raw nullable Series | Unsupported | Unsupported | Incomplete |

All 12 monitoring parity checks passed for the six scalar cases. Parity and equality were unavailable for the raw Series. These outcomes apply to the pinned workloads.

## GeoPandas 1.1.2

Replayed GeoPandas at `81214bf9f3eaba9f5fdcfd141ae8d16fa17fd860` with pandas 2.3.3 and 3.0.0, Shapely 2.1.2 and PyArrow 23.0.0. The upstream implementation was unchanged. The existing WKB test and the upstream missing-WKB regression test passed their assertions with both pandas versions. Their traces were incomplete and both first diverged at the same early sequence change involving `GeometryArray.dtype` and `GeometryArray.crs`. The missing-WKB assertion supplies bytes and also passed without PyArrow. [GeoPandas issue](https://github.com/geopandas/geopandas/issues/3713) · [Upstream tests and fix](https://github.com/geopandas/geopandas/pull/3714)

The issue's published hex-string input with a missing entry reproduced the reported failure in the same GeoPandas checkout. The baseline call returned an unsupported GeoSeries. The upgraded call raised `builtins.TypeError` at `geopandas/array.py:222` in `from_wkb`, where GeoPandas calls Shapely. The CLI emitted exit 2 and left output equality and aligned divergence unavailable. The hex-string control without a missing entry returned `(False,)` with monitoring parity on both sides. Its trace remained incomplete with unsupported GeoPandas intermediate values and an early exit-sequence difference.

## Reliability

Two terminal reporting defects reproduced and received regression tests. An ASCII terminal could abort before the JSON report was written when the source symbol contained non-ASCII characters. Unsupported exit diagnostics could also push the upgraded exception out of the terminal summary. The CLI now escapes text as needed for the terminal encoding and shows comparison-wide issues before individual capture diagnostics. JSON payloads and unsupported-value rules retain their original format.

The comparisons cover trusted, synchronous workloads. Uncaught failures expose the deepest scoped failure site and prevent aligned comparison for the failed execution. Trace sequence drift can end alignment before the affected public call. The Milestone 2 runs did not measure Windows behavior or monitoring overhead.
