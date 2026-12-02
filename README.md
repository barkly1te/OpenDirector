# A1 rollback after a rejected reference command

The older reader is upstream `ae5003b641a920b23fa00e8d908ef4367c2d0754`. Both runs started from a separate project created on that revision and used the same command ID and input. The input omits both reference orders and points the second reference at a missing source. [Request](rejected-input.json)

| Writer | Result and snapshot | Older reader |
| --- | --- | --- |
| Previous PR head `2f7ac187c196300e1af856d08a95e6e931aec617` | `missing_object`. Snapshot unchanged, zero jobs. | `409 storage_unavailable` when reading the project. |
| Patched head `08d7ce936840a68f6f7c048d017072ec14db1bbc` | `missing_object`. Snapshot unchanged, zero jobs. | The project opens with HTTP 200, the same snapshot, and the original rejection receipt. |

[Before receipt and readback](before-results.json) · [After receipt and readback](after-results.json)

## Continue from the older build

A second run used `[7, omitted]` and the same missing source. The older build saved a text asset and advanced the event cursor from 5 to 6. The patched build read the edit and returned the exact rejection receipt on retry with the original command ID. With the same ID and explicit `0` in the second slot, the patched build returned `command_conflict`. The rejection record stayed byte-for-byte identical. [Original request](round-trip-request.json) · [Changed request](round-trip-changed-request.json) · [Receipts and checks](round-trip-results.json)

The patched build stores effective orders on these rejected commands and writes a digest the older reader can verify. The older build still uses its own defaults when it retries the raw omitted-order request and can return `command_conflict`. All seven official release tags from `v0.1.0` through `v0.1.6` wrote explicit `schemaVersion: 1` on both applied and rejected records. [Historical writer probe](historical-writers.json) · [Historical rejection replay](legacy-rejection-replay.json)

If the write stops at `journaled` or `bundle_written`, the older build leaves the pending journal untouched and returns HTTP 409. Let the patched build finish recovery before opening that project in the older build. The older build then returns HTTP 200 with the expected snapshot and receipt. Histories that already contain positional-fingerprint records still require a compatible reader or a backup from before the first such record. [Interruption results](pending-results.json)

## Browser and agent

The browser client and Agent gateway both saved two references in order `[0, 1]`. Both rejected the missing-source input with zero jobs and no state changes. The screenshot shows the generation node and both reference edges after reload. These runs used isolated fixtures and synthetic PNGs with no live provider calls. [Receipts](browser-agent-results.json) · [Valid input](entry-input.json) · [Invalid input](entry-invalid-input.json) · [Original A1 failure and screenshot](https://github.com/barkly1te/OpenDirector/tree/6eaa12e2364ff9e86566253558c1cac3689b3853)

![The generation node is connected to both source nodes](browser-client.png)

## Reproduce the rollback

1. Check out the patched revision. Use Python 3.12 with the project's locked requirements.
2. Create detached worktrees next to these scripts named `upstream` and `before`, at the upstream and previous PR revisions above. Build the frontend into `dist` in each checkout.
3. From the patched checkout, run `python EVIDENCE_DIR/verify_before_after.py before` and `python EVIDENCE_DIR/verify_before_after.py after`. Run `python EVIDENCE_DIR/verify_round_trip.py` for the edit and retry scenario. Use a writable copy of this evidence directory for the generated files.
4. To repeat the historical writer probe, run `probe_writer.py` with each release checkout's `packages/core/src` and `apps/api/src` on `PYTHONPATH`.

## Local checks on the patched revision

- The twelve new regression cases failed against the previous implementation. All 34 focused cases passed on the patch. [Before-test output](regressions-before.txt)
- Python CPU suite passed 3,363 tests and skipped 121. The layer check passed all 152 representative cases. The bundled OpenCode run passed seven cases with two Windows-only skips. [Layer check](layer-inventory.json)
- Frontend passed 1,072 tests, locale and manifest checks, and built for production. Both extended reference workflows passed with the Release workflow's pinned Chromium. [Reference picker](browser-pinned-candidate-reference.log) · [Hidden references](browser-pinned-candidate-hidden.log)
- Pre-commit, import boundaries, and generated contracts passed. These results come from a local macOS run. GitHub Release checks are tracked on the PR's Checks tab.
