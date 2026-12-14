# Technical spike results

**BUILD.** On macOS arm64 with CPython 3.12.13, NumPy 1.26.4 → 2.0.2 changed all three predicted application outcomes. All three representative smoke tests passed on each version. The tracer located the first changed consumer exit in all three positives and reported zero alarms on the three chosen controls. The six workloads had identical outputs with monitoring on and off in both environments, for 12/12 paired checks.

| Case | Observed old → new | First differing consumer exit |
|---|---|---|
| Promotion | float64 16,777,217 → float32 16,777,216 | [calibration.py:7](consumer/calibration.py#L7) |
| Solve | LAPACK-backed float64 result changed from shape (2, 2) to (2, 2, 2), with corresponding value changes | [solver.py:7](consumer/solver.py#L7) |
| Copy | Python-list conversion returned in 1.26.4 and raised ValueError in 2.0.2. The application switched from the requested route to its fallback and preserved [2, 4, 8] | [ingestion.py:7](consumer/ingestion.py#L7) |
| Promotion control | float64 16,777,217 in both runs | None |
| Solve control | float64 [4, 4] in both runs | None |
| Copy control | Requested route, int64 [2, 4, 8] in both runs | None |

[Replay and verifier](README.md) · [Documented predictions](CASES.md) · [Remaining technical limits](ARCHITECTURE.md#scope-limits)
