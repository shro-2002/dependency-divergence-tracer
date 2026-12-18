# Architecture

## Milestone 1 comparison

1. The installed CLI launches the same worker source with each supplied CPython 3.12 interpreter. The bootstrap loads only the tracer package from the CLI environment. The worker loads the entry point under the application root, then calls it. Each environment gets an unmonitored and a monitored run. Temporary JSON files carry worker results apart from workload output, and each worker has a deadline.
2. The recorder uses `sys.monitoring.PY_RETURN` and `PY_UNWIND` and maps bytecode offsets with `co_lines()`. Resolved source paths must lie under the application root and outside installed library directories. An event records the scope-relative file, exit line, function definition line, qualified name and immediate in-app caller location when present. The monitor reads frame metadata and discards the frame. [CPython monitoring API](https://docs.python.org/3.12/library/sys.monitoring.html)
3. Snapshots serialize supported values as typed JSON without retaining live application objects. NumPy is detected only if the workload has already loaded it. Capture checks exact built-in types, reads unsupported class names through a built-in descriptor and recognizes suspended worker results by exact type identity. NumPy capture accepts native types from the loaded NumPy module. Schema v1 adds a scalar class field for new NumPy observations. JSON text rejects surrogate code points before capture and the worker result decoder rejects duplicate object members. Node, depth, text, size and trace caps limit capture. Unsupported payloads stay in the sequence as diagnostic events. Recorder-wide limits mark the trace incomplete and suppress inferred exit differences.
4. Compare workload outputs independently using the unmonitored runs. Check parity within each environment. Align exits by file, definition line, qualified name and the immediate in-scope caller site. Treat same-identity repeated calls in identical identity sequences in occurrence order. When the identity sequences differ, pair only identities unique on both sides within the matching prefix and stop at the first identity mismatch. A changed exit kind or return line can be observed within a paired identity. No realignment follows a sequence mismatch.
5. A complete report can claim equality or change over its observed scope. Unsupported values and parity failures produce an incomplete report. A worker failure takes precedence. Output and capture limits, status codes and usage are in the [CLI guide](README.md).

Observation sites can be far from the cause of an upgrade-induced change. The collector sees application-level effects of native code and omits the native call stack. Repeated executions at the same call site remain indistinguishable without stronger call context. Environment preparation and dependency resolution belong to the caller. Linux and runtime overhead remain unmeasured for Milestone 1.

## Preserved spike

The original runner and oracle remain in commits `310a2ad`, `02d1b14` and `214cc16`. The runner creates two pinned NumPy environments and compares exits positionally for the six predeclared inputs. Its fixture scope, limitations and original evidence are recorded in [the oracle](CASES.md) and [spike results](RESULTS.md).

## Milestone 3 HTML rendering

`report` reads a saved schema v1 JSON file and passes it to a standard-library renderer. The recorded status, output comparison, exit difference and parity drive the presentation. The renderer selects documented fields and displays bounded previews. The source JSON remains the full record. The separate command gives conversion its own exit status and leaves the comparison command and worker protocol intact.

The document uses semantic HTML, native disclosure controls and inline CSS. Captured data is escaped into text only. The static content security policy blocks scripts and external resources. The CLI writes through a temporary sibling file, using the same atomic replacement as JSON output. [CLI guide](README.md#open-a-comparison-in-a-browser)
