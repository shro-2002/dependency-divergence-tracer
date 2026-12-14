# Milestone 4 performance acceptance

Set after reviewing the Apple M4 rc1 samples and before collecting any Milestone 4 samples. The product supports bounded offline verification of trusted workloads. A comparison runs two monitored and two unmonitored workers. The budgets below reserve capacity for running a fixture matrix on CI without making the tracer a runtime monitor.

| Offline workload | Paired median added wall time | Paired median relative overhead |
|---|---:|---:|
| 1,500 scalar helper calls | ≤15 ms (10 µs per call budget) | Report only |
| 512 JSON records | ≤15 ms | Report only |
| 48 single-thread 192×192 float64 solves | ≤5 ms | ≤35% |
  
The scalar budget reserves 1.5 seconds of monitoring per 150,000 calls at that rate in bounded independent batches. A typical CI pass has work beyond monitoring, including interpreter startup and dependency setup. A 5 ms numerical cap prevents hiding additive cost behind larger solves. The 35% ceiling caps the instrumentation share near a quarter of monitored numerical time. Report relative overhead for every workload. A hard relative limit for very cheap operations would incentivize dropping exits, even when absolute cost is small.

Require 15 paired fresh processes per workload, one warm-up pair, alternating order, identical outputs in every pair, expected event counts and no trace issues. Report median, min–max and median absolute deviation, both paired overhead metrics, and median and maximum process peak RSS. Memory includes dependencies and process setup. Budget a paired median peak increase ≤16 MiB and absolute monitored peak ≤128 MiB for these fixtures, reserving substantial capacity for workers in memory-constrained CI. These are fixture budgets and do not constrain allocations by trusted workloads.

Keep the sum of canonical event bytes ≤2 MiB per trace, 2,048 events by default and 10,000 maximum. Preserve the existing value, location and worker result limits and incomplete statuses on exhaustion. Record actual event bytes and verify the caps with regression tests. Retain timing samples, source revision, interpreter and dependency versions, results and HTML reports. Aim to finish hosted validation within a 10-minute job cap and cap each sample subprocess at 20 seconds.

Hosted runner timings are a screening signal. Investigate a missed timing budget and rerun on a comparable quiet host before declaring a product regression or endorsing release readiness. Wrong output, trace, status, bounds or missing measurements fail validation. Report the performance decision separately from workflow completion.

Production monitoring would need a separately validated per-service latency and throughput budget such as ≤5% median overhead, tail-latency and resource isolation checks, and a decision about sampling or narrower trace scope. Milestone 4 retains full bounded offline capture and makes no production runtime monitoring claim.
