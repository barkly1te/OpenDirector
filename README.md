# OpenDirector A1 replay across versions

The same persisted project and CLI request were used in all three checkouts. The request explicitly sets the first reference order to `7` and omits the second order. All runs use local synthetic images and the repository's isolated HTTP fixture.

| Revision | Request | Result |
| --- | --- | --- |
| Upstream `ae5003b641a920b23fa00e8d908ef4367c2d0754` | First submission | Applied. Saved orders `[7, 0]`. |
| Prior PR head `8dcc33bd8efba1ccb62cdfba5b06219af5bc63ef` | Same request and command ID | `command_conflict`. Project unchanged. |
| Patched PR head `3ed47cdc593c7b08460da2d5e5185d2eaff97a40` | Same request and command ID | Returned the exact original receipt. Project unchanged, including orders `[7, 0]`. |
| Patched PR head | New command and node, with the same `7` and omitted order pattern | Applied. Saved orders `[7, 1]`. Changing the second order to explicit `0` on the same command ID still returns `command_conflict`. |

- [Original request](original-request.json) and [saved original receipt](original-receipt.json)
- [Retry before the patch](before-replay.json) and [retry after the patch](after-replay.json)
- [New request](new-request.json), [changed retry request](changed-request.json), and [verified results](new-receipt.json)
- [Previously failing direct and batch test cases](regression-before.txt)

## Reproduce

1. Run the repository's `tests/browser/creation_server.py --empty-models` with a temporary root. Create the project ID specified in the request and import the [blue PNG](reference-0.png) and the [orange PNG](reference-1.png). Place each PNG on the canvas under the respective source ID and title the nodes Blue reference and Orange reference.
2. On upstream, run `opendirector --url LOCAL_FIXTURE --project 00000000-0000-4000-8000-000000000001 --operation-id 00000000-0000-4000-8000-000000000008 canvas create-generation --file original-request.json`.
3. Restart with each PR checkout against the same project directory. Run the same CLI command.
4. On the patch, use `new-request.json` with operation ID `00000000-0000-4000-8000-000000000009`. Repeat with `changed-request.json` and the same ID. Open the canvas to inspect the saved old and new nodes.

No generation jobs were submitted.

## Canvas before the patch

![The previously saved node remains after the retry is rejected](before.png)

## Canvas after replay and one new command

![The saved original node and the newly created node each have two reference edges](after.png)
