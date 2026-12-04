# PR #636 verification

Base `f3251839da5a52818ade05eec766fee3cc51d3f9`

Candidate `44ef6d952ee02fddd106c358323aae00b401d9e0`

## Browser and Agent

1. Open an isolated project with two text sources. Use the browser's creation client to submit one generation command referencing both sources. Both order fields are omitted.
2. The same input is rejected on main with `invalid_input`. [Receipt](baseline-browser.json) · [Canvas](baseline.png)
3. The candidate saves orders `[0, 1]`. Reload shows the new node and two reference edges. A separate request referencing a missing source is rejected with no snapshot changes and zero jobs. [Receipts and readback](candidate-browser.json) · [Canvas](candidate.png)
4. The direct Agent gateway regression and four direct and batch command cases fail on main and pass on the candidate.

The [Playwright probe](browser.mjs) runs the fixture API and Vite on loopback. Copy the scripts into `test-results/pr636-submit` in the candidate checkout. Export `packages/core/src`, `apps/api/src`, `package.json` and `packages/agent` from the base SHA into `.venv/pr636-base-f325`. The probe uses the locked Python dependencies, Playwright 1.58.2 under `.venv/pr636-browser`, and the local Windows Chrome installation. Run `node test-results/pr636-submit/browser.mjs`.

## Persisted commands

- The [comparison script](replay-compare.py) runs the same recorded inputs through both the prior implementation and the candidate. All 640 direct and 640 batch retries agree. Their serialized command and receipt fields also match. [Comparison result](replay-compare.json)
- The [storage probe](storage.py) writes a legacy record, replays it on the candidate, and writes four missing-source rejections. The old reader reopens the unchanged project and saves an edit. The candidate keeps that edit, replays the original receipts, and returns `command_conflict` for each changed-order input. No job is created. [Roundtrip result](storage-roundtrip.json)
- Run the storage probe before the comparison script. Both run with the repository's Python environment. Focused tests also cover rollback after interruption at the journal and bundle boundaries.

## Local checks

- 256 focused Python tests passed, with six POSIX-only skips.
- Nine bundled Windows OpenCode integration tests passed with a mock model.
- 1,109 frontend tests passed. Generated contracts, import boundaries, i18n, browser locale, and browser manifest checks passed.
- The browser, Agent, and storage probes used isolated projects without live provider calls.

The production frontend build passed locally on the matching merge tree.

The candidate merges into the pinned base with the same file tree as the locally reviewed and tested integration. [Merge-tree comparison](merge-tree.json)
