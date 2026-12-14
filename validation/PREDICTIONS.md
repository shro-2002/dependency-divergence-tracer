# Milestone 2 pre-run predictions

Both comparisons use CPython 3.12.13. The pandas pair uses 2.3.3 and 3.0.0 with the same exact NumPy, dateutil, six, pytz and tzdata pins. The older release requires pytz on this host, so install it in both. Omit optional PyArrow to exercise the Python-backed string implementation. Keep default pandas options. Select 3.0.0 to match the documented migration and the external issue. [pandas 3.0.0 release notes](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html) · [String migration guide](https://pandas.pydata.org/pandas-docs/version/3.0/user_guide/migration-3-strings.html)

## Pandas cases

Use the installed CLI with the pandas fixture directory as the application root and one callable per run. Expect monitoring parity on both sides of the first six cases. Each positive should be an aligned return at its own observation below, with a changed workload output. Each unchanged control should show no exit difference and matching output.

| Callable and observation in workloads.py | Before | After | Exit |
|---|---|---|---:|
| `inferred_dtype` at line 7 | `object` | `str` | 1 |
| `explicit_dtype` at line 11 | `object` | `object` | 0 |
| `missing_after_cast` at line 16 | `False` | `True` | 1 |
| `missing_without_cast` at line 21 | `True` | `True` | 0 |
| `shallow_copy_mutation` at line 28 | `99` | `10` | 1 |
| `deep_copy_mutation` at line 35 | `10` | `10` | 0 |
| `raw_nullable_series` at line 39 | Unsupported Series | Unsupported Series | 3 |

String inference changes from object to the dedicated string dtype. Casting to `str` previously converted the missing value into text. Pandas 3 preserves it as missing. Copy-on-Write isolates mutation of a shallow copy in pandas 3. The raw Series case should report unsupported output and exit payloads, with parity and output equality unavailable. Keep these as consumer observations and leave general Series serialization unsupported.

## External consumer

Use GeoPandas 1.1.2 at commit `81214bf9f3eaba9f5fdcfd141ae8d16fa17fd860` (BSD 3-Clause). Keep its implementation byte-for-byte intact and apply only the upstream test-file diff from `5a3942c40830671bd613a4d09786afcdd7bcc5a1` in a disposable clone. Use that regression's exact `TestSeries.test_from_wkb_with_missing` method and the existing `TestSeries.test_from_wkb` as control, calling their existing setup from the no-argument adapter. Use the same pandas pair and exact shared GeoPandas dependency pins. [Pinned source and license](https://github.com/geopandas/geopandas/tree/81214bf9f3eaba9f5fdcfd141ae8d16fa17fd860) · [Regression report](https://github.com/geopandas/geopandas/issues/3713) · [Upstream fix and tests](https://github.com/geopandas/geopandas/pull/3714)

- Expect the regression method to return normally on 2.3.3 and raise `builtins.TypeError` on 3.0.0 when `geopandas.array.from_wkb` passes missing data to Shapely. The CLI should identify the scoped GeoPandas failure site and report exit 2. Cross-version output and exit comparison will be unavailable for that run.
- Expect successful test assertions and matching `None` workload output (and parity) in the no-missing control. GeoPandas geometry objects and pandas intermediates can make the full trace incomplete (exit 3); observable internal differences may still be reported. The upstream assertion is the control for public behavior.
