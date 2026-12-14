# Spike architecture

1. A shell runner creates temporary virtual environments with the same pinned CPython and two pinned NumPy wheels. Both run the same smoke tests.
2. A coordinator runs the same fixture inputs in fresh processes, once with monitoring off and once with it on in each environment.
3. CPython sys.monitoring records Python return and exception-unwind events in the consumer directory. The bytecode offset maps to a source line through co_lines(). In the fixtures the dependency operation is on the reported consumer line. The observing code does not rewrite or wrap application call sites.
4. The worker snapshots supported small results without keeping live references. NumPy arrays and scalars retain dtype, shape and values. Escaping exceptions retain their qualified type. The runner compares the ordered exit sequences and independently compares application outputs across versions and tracing modes. The fixture verifier separately checks the pre-run oracle for outcomes and source lines.

[CPython monitoring documentation](https://docs.python.org/3.12/library/sys.monitoring.html)

## Scope limits

- A location identifies an observed Python exit. Logic on earlier lines and changes that cancel before the exit can evade localization. Sequence alignment by position can report structural changes early when call counts or order change.
- Native operations are visible through their effect on Python results or exceptions. The collector has no native stack or attribution inside a wheel.
- Full snapshots of small finite values and exact comparisons suit this fixture. Large values, sensitive outputs, numerical noise, unsupported types and exception messages need an explicit policy before broad use.
- Replay covers trusted synchronous workloads with stable inputs. Cross-platform behavior, runtime overhead, I/O side effects, concurrency and nondeterministic workloads remain unmeasured. The six-case parity check observes returned data and those fixture paths only.
