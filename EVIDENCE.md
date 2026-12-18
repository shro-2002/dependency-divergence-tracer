# Codex engineering evidence

These records map the project to the Build with Codex judging criteria. The original product history is in this repository. The original review receipts and archival workflow evidence were captured in the private engineering repository. The excerpts below identify the reviewer, event and exact reviewed Git revision. New Actions runs in this publication repository are separate verifications.

## Eight engineering stages

| Stage | Primary evidence |
|---|---|
| Understand | [Predeclared scenarios](CASES.md) and [consumer demo](examples/dependency-upgrade/README.md). Ordinary tests pass while a NumPy upgrade changes the meter result from 16777217 to 16777216 at `consumer/calibration.py:7`. |
| Plan | [Architecture](ARCHITECTURE.md), [migration predictions](validation/PREDICTIONS.md) and [performance budgets](validation/PERFORMANCE.md). |
| Build | [Source](src/divergence_tracer) and [scoped imported-output fix](https://github.com/shro-2002/dependency-divergence-tracer/commit/8c79273f0b75e5bde43ba6a99c91a42219c5f93a). An independently reported renderer issue was reproduced with tests before the correction. |
| Test | [Installed-wheel tests](mvp_tests) and [release validator](validation/release.sh). The original final private baseline passed 73 regressions, six smoke executions and 18 comparisons with 36 frozen JSON and HTML byte matches. |
| Review | Native Codex receipts below. The frozen technical merge preserves the last reviewed candidate tree. The publication commits add licensing and evidence documentation. |
| Document | [Quickstart, parity contract and limitations](README.md), [release notes](RELEASE_NOTES.md) and [publication provenance](PUBLICATION.md). |
| Ship | [Technical integration SHA](https://github.com/shro-2002/dependency-divergence-tracer/commit/a0642cd8dd976777ef9d58fd301f66ae8b261681), [release assets](https://github.com/shro-2002/dependency-divergence-tracer/releases) and their source-specific build record and checksum. |
| Automate | [Installed Linux validation](.github/workflows/linux-validation.yml), [artifact-first dependency gate](.github/workflows/dependency-upgrade.yml) and the [repository validation skill](.agents/skills/validate-divergence-release/SKILL.md). |

## Original Codex review receipt excerpts

These are attributed summaries of original native GitHub Codex records from the private engineering repository. Git commits are linked to their exact preserved revisions. The receipt IDs identify the private originals for owner-assisted verification.

| Original PR and receipt ID | Reviewed commit | Reviewer and recorded result |
|---|---|---|
| PR #1, `7705728389` | [`da2bddbd0b`](https://github.com/shro-2002/dependency-divergence-tracer/commit/da2bddbd0b54fc7c2685015e3a0ea90d06b2a5c0) | Native Codex, 2026-12-14T16:16:41Z. No major issues reported. |
| PR #2, `7707486984` | [`50dd6fcb1a`](https://github.com/shro-2002/dependency-divergence-tracer/commit/50dd6fcb1ac055ba2f9becad6fb81e4e1d7b0aa5) | Native Codex, 2026-12-14T17:15:23Z. No major issues reported. |
| PR #3, `7707770652` | [`ea6b2ce83c`](https://github.com/shro-2002/dependency-divergence-tracer/commit/ea6b2ce83cee45bb0fab50b9940afebffc276dc9) | Native Codex, 2026-12-14T17:24:48Z. No major issues reported. |
| PR #3, `7708069658` | [`f53daadb80`](https://github.com/shro-2002/dependency-divergence-tracer/commit/f53daadb803863c9ee31f7a9dada3bec219727f2) | Native Codex, 2026-12-14T17:34:58Z. No major issues reported. |
| PR #4, `7844487164` | [`56bf600158`](https://github.com/shro-2002/dependency-divergence-tracer/commit/56bf60015841d36e496ec495735e1337f0f72ef6) | Native Codex, 2026-12-18T15:11:16Z. No major issues reported. |
| PR #4, `7846764780` | [`8c79273f0b`](https://github.com/shro-2002/dependency-divergence-tracer/commit/8c79273f0b75e5bde43ba6a99c91a42219c5f93a) | Native Codex, 2026-12-18T16:35:33Z. No major issues reported. |

## Competition evaluation map

| Criterion | Evidence |
|---|---|
| Lifecycle coverage and depth (30) | The eight-stage chain above connects the acceptance contract, implementation, tests, review, release and automation. |
| Codex capability use and fit (25) | Native review receipts, isolated Git worktrees, the scoped validation skill, and artifact-backed Linux and macOS verification fit distinct engineering checks. |
| Model and reasoning-effort discipline (20) | The bounded late integration work used `gpt-6.2-sol` at observed medium effort and retained the release context for dependent checks. Token counts in the private register are measured checkpoints. Final per-work-unit totals and hosted reviewer settings were unavailable. |
| Working result and engineering craft (15) | Exact-SHA validation, the artifact-first real-upgrade block and passing same-version control, deterministic reports, and independent wheel reproduction. |
| Problem worth solving and originality (10) | A reproducible precision divergence with green ordinary tests, localized to the application call site. Comparisons and performance claims are limited to the tested fixtures and hardware. |

Original private engineering records can be corroborated through owner-assisted readback. The publication repository's Actions history begins with its own verification runs.
