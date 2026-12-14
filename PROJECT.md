# Dependency Upgrade Divergence Tracer

**Provisional competition product.** Python maintainers can merge an upgrade while their tests remain green and still change production behavior. Given two dependency environments and a selected application workload, the tracer reports changed outputs and the first differing consumer exit with its file and line.

## Spike scope and acceptance

The spike runs six deterministic workloads against NumPy 1.26.4 and 2.0.2 on CPython 3.12.13. Three predeclared changes must match their documented behavior and consumer locations, including one LAPACK-backed result. Three controls must produce no alarms. Both smoke suites must pass. All six outputs must match with monitoring on and off in each environment. A clean checkout must replay locally with free tooling. [Predictions](CASES.md) · [How to run](README.md)

## Proposed MVP

Ship a local command and a CI example for one trusted synchronous Python workload. Accept baseline and upgraded interpreter paths plus an application root and workload entry point. Emit a compact text report and versioned JSON showing changed outputs and consumer exits. Include a green-test upgrade demo and clear diagnostics for missing events, unsupported values and incompatible inputs.

Scope the first release to CPython 3.12 and small finite built-in and NumPy data. Existing lockfile and environment tools own dependency resolution. The spike's measured scope and remaining risks are in [Architecture](ARCHITECTURE.md) and [Results](RESULTS.md).
