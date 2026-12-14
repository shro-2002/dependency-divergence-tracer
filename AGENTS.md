# Divergence Tracer development

Use CPython 3.12 and uv. The installable package is under `src/divergence_tracer`. See [the CLI contract](README.md) and [architecture](ARCHITECTURE.md) before changing capture, comparison, or exit statuses.

- Run `./run-mvp-tests.sh` to check an installed wheel. The runner exercises both pinned NumPy environments, the six original acceptance cases and the CLI regression suite.
- Run `./validation/replay.sh REPORT_DIR` for changes that affect the documented pandas and GeoPandas workloads.
- Preserve the original [NumPy oracle](CASES.md). Add a regression for changes that fix a defect.
- Keep comparison output deterministic and bounded. Maintain interpreter isolation, explicit incomplete and failed statuses, and the trusted-workload boundary.
- Keep generated reports, build output, environment files and local evidence out of Git.
