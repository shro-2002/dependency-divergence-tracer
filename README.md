# Dependency Upgrade Divergence Tracer

A runnable spike for detecting application behavior changed by a NumPy upgrade while the same smoke tests pass in both environments.

## Replay

Install uv. The runner obtains CPython 3.12.13 and compatible NumPy wheels from public distributions if needed. The measured platform is macOS arm64.

```sh
./run-spike.sh > report.json
python3 verify_spike.py report.json
```

The runner writes smoke-test logs to standard error, the comparison to standard output and deletes its temporary environments. A warm uv cache supports offline replay by setting `UV_OFFLINE=1`.

[Measured results](RESULTS.md) · [Pre-run case oracle](CASES.md) · [Product scope](PROJECT.md) · [Architecture](ARCHITECTURE.md)
