# Dependency Upgrade Divergence Tracer

**Selected Build with Codex competition product.** Python maintainers can merge a dependency upgrade with green tests and still change application behavior. Given two dependency environments and a deterministic workload, the tracer compares the returned value and locates observed differences at application exits.

## Milestone 1

Ship an installable local CLI for two CPython 3.12 interpreters, one trusted synchronous entry point and one application root. Return a readable summary, versioned JSON and documented status codes. Limit value capture and report incomplete traces explicitly. Observe returns and exception unwinds without rewriting application code.

Acceptance requires the three predicted NumPy changes, all three exact consumer sites, three quiet controls, both smoke suites and all 12 within-version output parity checks. Also verify a fresh installation, external application workloads, changed exit sequences, failed executions and bounded capture. [CLI guide](README.md) · [Architecture](ARCHITECTURE.md) · [Original case oracle](CASES.md)

## Next milestone

Exercise a separately pinned dependency upgrade with a user-facing demo, run the wheel-installed acceptance suite in Linux CI, and prepare the first tagged competition release.
