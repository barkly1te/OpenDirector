# A1 verification after merging main

Merge candidate `7dfaacb9ebd3fb6a09b61582f46a22c3d36ee3a8` combines reviewed PR head `08d7ce936840a68f6f7c048d017072ec14db1bbc` and main `147b18324c7317e56456861d8b78c1cbf936ce6e`.

The conflict was in `creation_canvas.py`. The shared reference writer keeps main's exact source key, duplicate detection, and replacement of stored fields. Atomic creation stages all references before validating the snapshot. Validation still checks each material's availability and allowed downstream kind.

- On main, all four explicit and omitted order cases for direct and batch creation rejected the same-spec prompt. All four passed in the merge candidate, along with 194 other related tests, including Agent tests for distinct source nodes sharing one asset and pinned asset revisions. [Baseline failures](failing-before.txt) · [Test summary](related-checks.txt)
- The real browser client and Agent gateway each saved `[0, 1]`, refused a missing source, and created zero jobs. The browser reloaded with both edges. The probes used isolated fixtures without a live provider. [Receipts](browser-agent-results.json) · [Valid command](entry-input.json) · [Rejected command](entry-invalid-input.json)
- The rejected-record probe passed with both the previous upstream reader and current main. Each could reopen and save an edit after the merged build rejected the request. After upgrading, the edit survived, the same ID and input returned the exact rejection receipt, and changing the second order to explicit zero returned `command_conflict`. [Previous upstream](round-trip-previous-reader.json) · [Current main](round-trip-current-main.json) · [Inputs](round-trip-request.json) · [Changed input](round-trip-changed-request.json)

Generated contracts, all four import boundaries, and applicable pre-commit checks passed locally. [Earlier failing rollback comparison and recovery probes](https://github.com/barkly1te/OpenDirector/tree/1061d4009933fa2c49e101b10e85928cfe0bee58).

![The merged build renders both reference edges after reloading the canvas](browser-client.png)
