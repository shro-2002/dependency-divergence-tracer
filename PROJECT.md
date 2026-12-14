# Dependency Upgrade Divergence Tracer

**Selected Build with Codex competition product.** Python maintainers can merge a dependency upgrade with green tests and still change application behavior. Given two dependency environments and a deterministic workload, the tracer compares the returned value and locates observed differences at application exits.

## Milestone 1

Ship an installable local CLI for two CPython 3.12 interpreters, one trusted synchronous entry point and one application root. Return a readable summary, versioned JSON and documented status codes. Limit value capture and report incomplete traces explicitly. Observe returns and exception unwinds without rewriting application code.

Acceptance requires the three predicted NumPy changes, all three exact consumer sites, three quiet controls, both smoke suites and all 12 within-version output parity checks. Also verify a fresh installation, external application workloads, changed exit sequences, failed executions and bounded capture. [CLI guide](README.md) · [Architecture](ARCHITECTURE.md) · [Original case oracle](CASES.md)

## Milestone 2

Validate the wheel on Linux with GitHub Actions. Replay predeclared pandas migration cases and an upstream GeoPandas regression using the installed CLI. Preserve the NumPy oracle and add regression coverage for any discovered product defect.

## Milestone 3

Build a self-contained HTML view for saved comparison reports. Preserve schema v1, the comparison command and its exit codes. Verify all four outcomes, escaped content and responsive browser behavior using real NumPy, pandas and GeoPandas evidence. [CLI guide](README.md#open-a-comparison-in-a-browser)

## Milestone 4

Prepare a separately versioned candidate for bounded offline verification. Close the HTML review, exercise pinned NumPy, pandas and GeoPandas workloads from an installed wheel, and retain report and paired benchmark artifacts on macOS and hosted Linux. Preserve the rc1 and HTML commits and keep publication, final tagging and visibility changes outside this milestone. [Performance acceptance](validation/PERFORMANCE.md)

## Milestone 5

Integrate the reviewed candidate with the accepted HTML history intact. Demonstrate a trusted consumer dependency upgrade and unchanged control in GitHub Actions. Document report interpretation, support, costs and CI adoption. Prepare and validate a private proposed 0.1.1 wheel with reproducible build instructions and checksums.
