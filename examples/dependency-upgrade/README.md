# Gate a dependency upgrade in GitHub Actions

The [workflow](../../.github/workflows/dependency-upgrade.yml) compares one reviewed application revision installed in two CPython 3.12.13 environments. `before.txt` and `after.txt` pin the dependency sets. The demo packages the existing meter, solver and ingestion fixtures, runs their three ordinary tests in each environment, then traces just the deterministic meter workload.

## What happened on GitHub

NumPy documents the scalar promotion change in [its 2.0 migration guide](https://numpy.org/doc/2.0/numpy_2_0_migration_guide.html#changes-to-numpy-data-type-promotion). The [upgrade job](https://github.com/shro-2002/divergence-tracer/actions/runs/49345400194) evaluated NumPy 1.26.4 → 2.0.2. All three ordinary tests passed in each environment. At `consumer/calibration.py:7`, the result changed from float64 `16777217.0` to float32 `16777216.0`. The gate failed and retained both reports.

![Offline report showing the changed workload and the application exit](demo-upgrade.png)

The [same-version control job](https://github.com/shro-2002/divergence-tracer/actions/runs/49345404231) used NumPy 1.26.4 on both sides. Both test runs and the gate passed. The gate's status describes the selected workload. The Actions links require repository access.

![Offline report showing the unchanged same-version workload](demo-control.png)

## Adapt it to your app

1. Copy the workflow into `.github/workflows/` and add two fully pinned dependency files, including transitives and test dependencies. Replace the staging and ordinary test commands with your application's installation and test commands. Use the same reviewed application source on both sides. An editable install keeps application files in the source tree for tracing.
2. Install the checksum-verified [tracer wheel](../../RELEASE_NOTES.md#install-or-rebuild-the-wheel) in the separate tool environment. The demo builds the tracer from this checkout because the application and tracer live in the same repository.
3. Set `--app-root` and `--workload` to a deterministic, repeatable application entry point. Use fixed inputs and return values safe for CI artifacts.
4. Push the reviewed upgrade commit to a trusted `dependency-upgrade/**` branch in your repository, or dispatch from a trusted ref after the workflow is on the default branch. Open the upgrade PR from that same commit. Where branch rules are available, require the `dependency-upgrade` job for upgrade branches. Otherwise verify the job ran and passed on the exact proposed commit before merging.

The gate accepts only exit **0** (`unchanged`) with both reports present and the job successful. Exit **1** (`changed`) needs a maintainer to review the observations and update the application or make an explicit exception under the repository's merge policy. Exit **2** (`failed`) needs an execution or CLI fix. Exit **3** (`incomplete`) needs capture or parity investigation. An unexpected code also blocks. When an ordinary test fails, the job stops before the comparison. Once comparison begins, the upload runs before the gate and retains both reports when generated, or the CLI log if no JSON could be written. Each artifact is retained for seven days.

Keep the push/manual triggers on trusted refs, the read-only token, disabled checkout credential persistence, and pinned action revisions. The workflow uses a hosted runner and passes no secrets to the workload. Avoid `pull_request_target` for running proposed code. Treat reports and logs as potentially sensitive. Use synthetic or sanitized data throughout the scoped call tree. Intermediate returns can appear in JSON even when the final result and HTML omit them. Review both formats before sharing and limit artifact access to the intended repository readers.
