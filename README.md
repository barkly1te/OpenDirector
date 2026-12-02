# OpenDirector A1 omitted reference orders

The command file omits `order` for both image references and uses both reference tokens in the prompt. Both runs used synthetic PNGs and a separate local project.

| Revision | CLI exit and receipt | Saved orders | Canvas after open |
| --- | --- | --- | --- |
| Prior PR head `3aafd0abaf8ce6916cea5a1f59f5459329528c04` | 1, rejected with `invalid_input` | None added | Both source nodes |
| Updated head `8dcc33bd8efba1ccb62cdfba5b06219af5bc63ef` | 0, applied | `0, 1` | Both source nodes, the new node, and two edges |

The CLI and snapshot readbacks show zero jobs in both runs. On the updated head, the two edges and the generation node also appeared after reload.

- [Identical command payload](create-generation.json)
- [Prior CLI receipt and snapshot](before.json)
- [Updated CLI receipt and snapshot](after.json)
- [Focused test output before](focused-before.txt) and [after](focused-after.txt)

## Reproduce

1. Start `tests/browser/creation_server.py --empty-models` in an isolated checkout with the frontend built.
2. Create project `00000000-0000-4000-8000-000000000001`. Import [the blue PNG](reference-0.png) and [the orange PNG](reference-1.png). Add them as image nodes with the source IDs in the command file, titled Blue reference and Orange reference.
3. Run `opendirector --url LOCAL_FIXTURE --project 00000000-0000-4000-8000-000000000001 canvas create-generation --file create-generation.json`.
4. Open the project in the browser. Inspect the node and its edges after reload.

## Prior head

![The two original source nodes remain after the rejected request](before.png)

## Updated head

![Two reference edges lead to the new generation node](after.png)
