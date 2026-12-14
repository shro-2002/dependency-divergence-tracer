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

## GeoPandas follow-up prediction

The first completed replay, built from `8321baa`, omitted PyArrow. The upstream missing-WKB assertion passed on both pandas versions. Both CLI reports were incomplete with matching outputs and an identical early trace-sequence difference. The public report used PyArrow 23.0.0, so pin that backend in both GeoPandas environments for the follow-up. Keep the seven pandas fixture environments and their predictions as specified above. Keep the same consumer commit and WKB regression test, using only the relevant hunk of the upstream test-file diff. [Reported dependency versions](https://github.com/geopandas/geopandas/issues/3713)

Expect inferred WKB strings to remain object-backed under pandas 2.3.3, and pandas 3.0.0 to use the Arrow-backed string array. Expect the missing-WKB regression test to pass before and raise a TypeError after at the GeoPandas/Shapely boundary. The no-missing control should pass its upstream assertion on both sides and may still have incomplete trace capture.

## GeoPandas issue-input prediction

The PyArrow-pinned replay at `8124ca5` also passed the upstream assertion with missing WKB. The checked-in upstream test uses `geometry.wkb`, producing bytes. The issue uses a hexadecimal Python string, which exercises new string dtype inference. Retain the unchanged consumer and both upstream tests, then run the issue's published input through the same public GeoSeries call. The CLI adapter returns the GeoSeries directly for the issue input. If it returns successfully before and fails after, expect an unsupported output on the baseline side, `TypeError` at `geopandas/array.py` in `from_wkb` on the upgraded side, and exit 2. Expect the added hex-without-missing control to return `(False,)` in both versions, with output parity and incomplete exit capture. [Issue input and observed exception](https://github.com/geopandas/geopandas/issues/3713)
