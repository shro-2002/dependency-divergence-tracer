# Pre-run comparison cases

Run the same consumer code and fixtures on CPython 3.12.13 with NumPy 1.26.4 and 2.0.2. The tests check range, validity and ingested content. The tracer must independently compare application outputs and capture consumer source locations. The tests are representative smoke checks created for this spike.

| Case | NumPy 1.26.4 prediction | NumPy 2.0.2 prediction | Consumer source of change |
|---|---|---|---|
| Promotion | A float32 reading of 16,777,216 plus Python float 1.0 yields float64 16,777,217 | Float32 16,777,216 after precision loss | [calibration.py:7](consumer/calibration.py#L7) |
| Promotion control | Two float64 operands yield float64 16,777,217 | Same | No divergence |
| Solve | A batch of two 2×2 matrices and a 2×2 RHS yield two vector solutions, shape (2, 2), values [[4, 4], [4, 4]] | RHS is a matrix broadcast to both systems. Shape (2, 2, 2), values [[[4, 8], [4, 8]], [[2, 4], [2, 4]]] | [solver.py:7](consumer/solver.py#L7) |
| Solve control | One 2×2 system and a 1-D RHS yield float64 [4, 4] | Same | No divergence |
| Copy | A list passed to array(copy=False) is copied as needed. Output route is requested | The operation requires copying and raises ValueError. Consumer falls back through asarray. Output route is fallback with identical readings | [ingestion.py:7](consumer/ingestion.py#L7) |
| Copy control | Explicit copy=True yields int64 [2, 4, 8] on the requested route | Same | No divergence |

The corresponding documented semantics are [scalar promotion](https://numpy.org/doc/2.0/numpy_2_0_migration_guide.html#changes-to-numpy-data-type-promotion), [solve and its native LAPACK backend](https://numpy.org/doc/2.0/reference/generated/numpy.linalg.solve.html#numpy.linalg.solve), and [array copy behavior](https://numpy.org/doc/2.0/reference/generated/numpy.array.html) with [migration guidance](https://numpy.org/doc/2.0/numpy_2_0_migration_guide.html#adapting-to-changes-in-the-copy-keyword).

Require every output above, all three consumer locations, and empty divergence results for all three controls. Require exact within-version result equality with monitoring enabled and disabled for each of the six workloads.
