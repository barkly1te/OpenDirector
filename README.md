# OpenDirector A1 rollback and entry-point evidence

- Previous PR head `3ed47cdc593c7b08460da2d5e5185d2eaff97a40`.
- Patched PR head `2f7ac187c196300e1af856d08a95e6e931aec617`.
- Older reader and upstream replay writer `ae5003b641a920b23fa00e8d908ef4367c2d0754`.

## Reopen a project with the old build

Create a separate project for each row using the stated writer. Import the two fixture PNGs and place them under the source IDs in the request. Run the request with `opendirector canvas create-generation --file FILE` in an isolated local server. Stop the writer. Open the same project on the older reader over its regular project API.

| Writer | Request | Saved orders | Older reader |
| --- | --- | --- | --- |
| Previous PR head | [Explicit orders](prior-explicit-request.json) | `[0, 1]` | HTTP 409, `storage_unavailable` |
| Patched PR head | [Same explicit orders](patched-explicit-request.json) | `[0, 1]` | HTTP 200, identical snapshot |
| Patched PR head | [Only the first order omitted](patched-first-omitted-request.json) | `[0, 1]` | HTTP 200, identical snapshot |
| Patched PR head | [Explicit zero in a later slot](patched-nonfirst-zero-request.json) | `[7, 0]` | HTTP 409. This record uses the positional fingerprint. |

## Replay an older request

Run the [original request](legacy-replay-request.json) on upstream with operation ID `00000000-0000-4000-8000-000000000008`. Restart on the patched head and rerun the same request and ID. The [two receipts](legacy-replay.json) are identical. The snapshot remains unchanged with orders `[7, 0]`.

## Browser client and Agent gateway

In two isolated projects seeded with the same fixture images, run the [same dual-reference request](entry-input.json) and [same invalid-source request](entry-invalid-input.json). In Chromium, submit through the running `creationClient.command` API. For the Agent, submit via the actual `ToolGateway` with `execute_command`. These calls use no model or provider.

Both paths save `[0, 1]`, reject the missing source with `missing_object`, and create zero jobs. The rejected request leaves no target objects in the browser project and leaves the whole Agent snapshot unchanged. Reloading Chromium shows the created node and both edges.

![Browser client result after reload](browser-client.png)

[Receipts, saved orders, and downgrade results](results.json) · [Previously failing regression cases](regression-before.txt)
