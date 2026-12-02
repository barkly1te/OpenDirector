# OpenDirector A1 evidence

The baseline is `cf566d4941b059b03686370f7dc97a819865d2bc`. The candidate is `3aafd0abaf8ce6916cea5a1f59f5459329528c04`.

1. Start the repository's isolated `tests/browser/creation_server.py` with `--empty-models`. Create project `00000000-0000-4000-8000-000000000001`.
2. Import the two fixture PNGs and place them as image nodes with the source IDs in [the command file](create-generation.json). Title them Blue reference and Orange reference, in that order.
3. Run `opendirector --url LOCAL_FIXTURE --project 00000000-0000-4000-8000-000000000001 canvas create-generation --file create-generation.json`.
4. Open the project in the browser. Inspect the new node and its reference edges after reloading.

The baseline command exits 1 with `invalid_input`. Its canvas still has only the two source nodes. [Baseline receipt and snapshot readback](before.json)

![Baseline canvas with two source nodes](before.png)

The candidate command exits 0 with an applied receipt. The canvas shows the new image node and both reference edges. Both structured prompt tokens and reference IDs are in the persisted readback. The node and both edges also appear after reload. [Candidate receipt and snapshot readback](after.json)

![Candidate canvas with both sources connected to the new image node](after.png)

These are synthetic input images. The command creates a generation node and its references. The receipt and project snapshot both have zero jobs.
