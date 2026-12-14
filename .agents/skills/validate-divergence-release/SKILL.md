---
name: validate-divergence-release
description: Validate a Divergence Tracer candidate or recorder change by testing an installed wheel, replaying pinned NumPy, pandas and GeoPandas workloads, rendering offline HTML and measuring monitoring overhead.
---

1. Work from a clean checkout of the intended commit. Read `AGENTS.md` and `validation/PERFORMANCE.md`. Record the revision, platform and whether this is a local or hosted run. Use the CPython version in `.python-version` and uv 0.11.21, as in Linux CI.
2. Run `bash validation/release.sh NEW_ARTIFACT_DIRECTORY` from the product root. Choose an unused artifact path outside the checkout and retain stdout and stderr in a log. Allow up to 10 minutes on CI. The script builds one wheel, installs it into empty environments, runs the installed tests, replays pinned workloads, checks case outcomes and renders each report twice. It then measures 15 paired runs per workload. Package indexes and the pinned upstream GeoPandas Git history must be reachable.
3. Inspect the exit status, `release-summary.json`, `benchmark.json` and `performance-envelope.json`. Report wheel version, test and oracle outcomes, status and render counts, plus median and variability, paired absolute and relative overhead, process peak RSS and trace bytes. Include paths or CI artifact links. Check `timing_screen_passed` separately from the test exit status. Treat shared-runner timing misses as candidates for controlled retesting.
4. For a targeted recorder comparison, run `validation/benchmark/measure.py --profile` with each installed wheel and pinned NumPy 2.0.2 on the same host. Check output, trace hashes and event counts before comparing timings. The helper timings come from separate instrumented runs.
5. Call failed or missing steps out explicitly. Preserve any artifacts produced before a failure, and record the reason before retrying. Incomplete capture and the known GeoPandas TypeError are expected only where the oracle specifies them.
