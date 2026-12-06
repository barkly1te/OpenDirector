# Atomic prompt references · PR #636

Base `d009b37e24c549b4524f3e72f5fb66ebf86f46c0`
Candidate `6aef6f0e077329108cece7a0abead9cb6334f9a5`

## Browser reproduction

In Chrome, create two text sources in an isolated project. From the open canvas, submit one `canvas.createGeneration` command through its creation client. Reference both source IDs in the structured prompt and omit both order fields. Reload the page, inspect the visible edges and reread the project. Both runs use the same IDs and valid command payload. The frontend is identical at the two commits.

| Backend | Command receipt | Canvas after reload |
| --- | --- | --- |
| Base | [Rejected with `invalid_input`](baseline-browser.json) | [Two original sources](baseline.png) |
| Candidate | [Applied with orders 0 and 1](candidate-browser.json) | [Three nodes and both reference edges](candidate.png) |

The candidate also submitted a separate request containing a missing source. The receipt reports `missing_object`, the full snapshot compares equal to the one immediately before the request, and the job list is empty.

## Old reader and replay

The [storage probe](storage.py) uses four separate processes sharing one temporary project directory. The base creates the project. The candidate replays the base's original successful command and records four missing-source rejections spanning direct and batch calls with an omitted order or an explicit zero. The base then opens the project again, reads all four receipts by command ID and saves an edit. The candidate reopens that edit, replays the four identical receipts and reports `command_conflict` on each changed-order retry. The [roundtrip JSON](storage-roundtrip.json) includes the writer receipt and the old reader's return value for each case. Zero jobs were created.

[Replay comparison](replay-compare.json) records 640 direct and 640 batch comparisons with the replay implementation at `be2f312d`.

## Reproduction environment

Windows, local Chrome and isolated project storage. Both browser backends use an empty model catalog. The Agent regression uses the tool gateway directly. No live generation provider is involved.

Copy the three probe scripts into `test-results/pr636-final-6aef6f0e` in a checkout of the candidate. Install the locked frontend and Python dependencies, including the test extra. The browser probe expects Playwright Core 1.58.2 under `.venv/pr636-browser` and a standard Windows Chrome install. Export the base Python sources before running the probes.

```powershell
$base = 'd009b37e24c549b4524f3e72f5fb66ebf86f46c0'
$baseDir = '.venv/pr636-base-d009'
New-Item -ItemType Directory -Force -Path $baseDir | Out-Null
git archive -o .venv/pr636-base-d009.tar $base -- packages/core/src apps/api/src package.json packages/agent
tar -xf .venv/pr636-base-d009.tar -C $baseDir
node test-results/pr636-final-6aef6f0e/browser.mjs
$env:PYTHONPATH = 'packages/core/src;apps/api/src'
.venv/Scripts/python.exe test-results/pr636-final-6aef6f0e/storage.py
.venv/Scripts/python.exe test-results/pr636-final-6aef6f0e/replay-compare.py
```

The [test results](tests.json) list the 19 direct, batch and Agent cases that failed against the base and each result from the seven focused candidate suites (336 passed and six platform-specific skips). The frontend suite passed 1,151 tests with Python UTF-8 mode enabled. The production build, generated creation contracts, import-boundary checks and i18n checks passed.

## Pre-submission CI

The fork's [Release matrix](https://github.com/barkly1te/OpenDirector/actions/runs/47616169745) ran the release jobs, including Linux Python and browser lanes and both desktop installers. The driver lives on an evidence branch. Its [workflow](https://github.com/barkly1te/OpenDirector/blob/a13f7b02a82ded3ca426a5563624cb52da234dc6/.github/workflows/pr636-pinned-release.yml) checks out the candidate SHA and supplies the target base to static checks. The [core job](https://github.com/barkly1te/OpenDirector/actions/runs/47616169745/job/145976875981) prints the tested SHA. All 19 DSH plugin tests also passed locally.
