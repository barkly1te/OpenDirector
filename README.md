# PR #636 verification

Base: `461f31e44249fcccc12f152adc1e2b79b3348b50`

Candidate: `be2f312dc083a4bbbe946ee0fcdacf1b0d4a58a4`

## Browser reproduction

1. Open an isolated project and create two text materials named Character and Setting.
2. Use the browser's `creationClient.command` to send `canvas.createGeneration` with both prompt references. Omit both orders and use the same request for each build.
3. On main, the command returns `rejected` with `invalid_input`. Reload shows only the two source nodes. [Input and receipt](baseline-browser.json) · [Canvas](baseline.png)
4. On the candidate, the command returns `applied` and saves orders `[0, 1]`. Reload shows the new node and both edges. [Input and receipt](candidate-browser.json) · [Canvas](candidate.png)
5. In the candidate, submit a separate command with one missing source. The command returns `rejected` with `missing_object`. The saved snapshot stays identical and there are no jobs. [Input, receipt, and readback](candidate-browser.json)

The local [Playwright reproduction](browser.mjs) starts the repository's isolated fixture API and Vite on loopback. Save it under `test-results/pr636` in the candidate checkout. It expects the baseline API and core sources in `.venv/pr636-base`, the locked Python dependencies in `.venv`, Playwright 1.58.2 in `.venv/pr636-browser`, and Windows Chrome. Run `node test-results/pr636/browser.mjs`.

## Agent and adjacent checks

- The Agent gateway regression and the four direct and batch cases with explicit or omitted orders all failed against the baseline and passed against the candidate.
- The canvas, storage, HTTP, Agent gateway, and CLI selection passed 244 tests, with six POSIX-only skips.
- Nine Windows bundled OpenCode integration cases passed, including image input, resumed project writes, and the Windows Unicode pipeline. These tests used a mock model.
- The 1,109 frontend unit tests, the production build, generated contracts, four import boundaries, and the i18n and browser manifest checks passed locally.
- The Antigravity skill-prompt test failed on the Windows baseline and candidate. These checks did not call a live generation provider.

## Storage roundtrip

Run `..venvScriptspython.exe test-results/pr636/storage.py` from the candidate checkout with the same archived baseline.

1. The baseline writes a command that saves reference orders `[7, 0]`.
2. The candidate returns the original receipt when it retries the same command ID and input. It then rejects four missing-source requests covering direct and batch commands with omitted and explicit-zero orders. Each rejection leaves the saved snapshot unchanged.
3. The baseline reopens the project, reads all four rejection receipts, and saves a text asset.
4. The candidate reopens the edited project, returns the original receipts, and reports `command_conflict` when the second order changes on the same ID. There are zero jobs. [Inputs and receipts](storage-roundtrip.json)
