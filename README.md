# A3 timeline creation evidence

- Baseline: `4cd524ce5ddcd331ea47dd5bf494230f17f64014`.
- Candidate: `2c946cfdec75db530471160286043b3e3b75767a`.
- Windows, Chrome, isolated OpenDirector API, and the repository's synthetic `tests/fixtures/timeline-text/visual-a.mp4`. The baseline uses the pinned backend and the same unmodified browser rendering code. The fixture makes no provider calls.

## Reproduce

1. Create a fresh test project and import the fixture with `opendirector asset import`.
2. On the baseline, send the document in [before.json](before.json) with `opendirector editor create --file -`. The receipt is `applied`, the editor document exists, and the [canvas is empty](before-canvas.png).
3. On the candidate, send the payload in [after.json](after.json) with `opendirector timeline create --file -`. The receipt lists the document and its [visible canvas node](after-canvas.png).
4. Open the timeline, change 24 fps to 25 fps, and save. Restart the API over the same project, [reopen the timeline at 25 fps](after-reopen.png), change it to 30 fps, and save again. The JSON includes the read-back document at each step.

[Browser recording](workflow.mp4) shows the real UI from the first canvas open through the second save. The recordings and screenshots contain a synthetic test project.

## Test record

- Run the candidate's new CLI and assembly regressions against the pinned baseline source. Five cases fail because CLI discovery lacks `timeline create` or the command schema rejects `timeline.create`.
- Run `python -m pytest tests/test_cli.py tests/test_creation_assembly.py tests/test_creation_canvas_service.py tests/test_assistant_conversations.py tests/test_timeline_packages.py tests/test_timeline_source_connections.py tests/test_creation_timeline_text.py tests/test_creation_timeline_render.py -q` on the candidate. 249 pass. This covers both CLI discovery variants, Agent tool execution, replay and rollback.
- The candidate also passes the 1,118 frontend unit tests, contract generation check, import boundaries, i18n, and the whole-diff pre-commit hooks. Frontend tests use `PYTHONUTF8=1` on Windows.
- The browser timeline workflow passes in its standard and full-creation modes. A separate Chinese UI run creates and opens a timeline, changes its frame rate, saves, and reopens it. Full-creation uses a model double. Release checks, CodeQL, and DSH are pending PR creation.
