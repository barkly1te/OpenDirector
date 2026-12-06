import assert from "node:assert/strict";
import { execFileSync, spawn } from "node:child_process";
import { writeFile } from "node:fs/promises";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "../../.venv/pr636-browser/node_modules/playwright-core/index.mjs";

const evidence = dirname(fileURLToPath(import.meta.url));
const api = "http://127.0.0.1:8364";
const web = "http://127.0.0.1:5364";
const headers = { "X-OpenDirector-Request": "1", "Content-Type": "application/json" };
const id = () => crypto.randomUUID();
const projectId = id();
const sources = [{ name: "Character", id: id() }, { name: "Setting", id: id() }];
const route = `/creation/projects/${projectId}`;
function command(secondSource) {
  const specId = id();
  const references = [sources[0].id, secondSource].map(source => ({
    id: id(), projectId, targetSpecId: specId, binding: "follow_current", source: { id: source },
  }));
  return {
    spec: { id: specId, projectId, kind: "text", purpose: "generation",
      promptContent: [
        { type: "reference", referenceId: references[0].id },
        { type: "text", text: " and " },
        { type: "reference", referenceId: references[1].id },
      ],
    },
    item: { id: id(), projectId, kind: "text", title: "Atomic references",
      position: { x: 730, y: 225 }, binding: { role: "generation", objectRef: { id: specId } } },
    references,
  };
}
const valid = command(sources[1].id);
const invalid = command(id());
const browser = await chromium.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  args: ["--no-sandbox"],
});
async function request(path, body) {
  const response = await fetch(api + "/api" + path, { headers,
    ...(body ? { method: "POST", body: JSON.stringify(body) } : {}) });
  assert.ok(response.ok, await response.clone().text());
  return response.json();
}
async function ready(url, logs) {
  for (let attempt = 0; attempt < 120; attempt++) {
    try { if ((await fetch(url, { headers })).ok) return; } catch {}
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  throw Error(`No response from ${url}\n${logs.join("")}`);
}
try {
  for (const [mode, candidate] of [["baseline", false], ["candidate", true]]) {
    const logs = [];
    const children = [];
    const root = candidate ? "." : ".venv/pr636-base-d009";
    function start(binary, args, extra) {
      const child = spawn(binary, args, { env: { ...process.env, ...extra }, stdio: ["ignore", "pipe", "pipe"] });
      children.push(child);
      for (const stream of [child.stdout, child.stderr]) stream.on("data", data => logs.push(String(data)));
    }
    try {
      start(resolve(".venv/Scripts/python.exe"), ["tests/browser/creation_server.py", "--port", "8364", "--empty-models"], {
        PYTHONPATH: [resolve(root, "packages/core/src"), resolve(root, "apps/api/src")].join(";"),
      });
      await ready(api + "/api/creation-test-health", logs);
      assert.equal((await request("/creation-test-health")).isolated, true);
      start(process.execPath, ["node_modules/vite/bin/vite.js", "--port", "5364", "--strictPort"],
        { OPENDIRECTOR_API_URL: api });
      await ready(web, logs);
      await request(route + "/commands", { commandId: id(), projectId,
        type: "project.create", payload: { name: "Atomic prompt references" } });
      const page = await browser.newPage({ locale: "en-US", viewport: { width: 1600, height: 1000 } });
      page.setDefaultTimeout(60000);
      page.on("pageerror", error => logs.push(String(error)));
      page.on("console", msg => { if (msg.type() === "error") logs.push(msg.text()); });
      await page.addInitScript(() => localStorage.setItem("opendirector.modelSetup.v1", "dismissed"));
      await page.goto(`${web}/ai-tool/ai-canvas/${projectId}?creation=unified`, {waitUntil: "domcontentloaded"});
      const savedIndicator = page.getByText("Saved on this device", { exact: true });
      await savedIndicator.waitFor();
      const result = await page.evaluate(async ({ route, projectId, sources, valid, invalid, candidate }) => {
        const { creationClient } = await import("/src/backend/creationClient.ts");
        const { request } = await import("/src/backend/api.ts");
        const client = creationClient(projectId);
        const read = () => request(route);
        for (const [index, source] of sources.entries()) {
          await client.command("asset.writeText", { name: source.name + ".md", text: source.name + " reference" });
          const { assets } = await read();
          const { id: assetId, revision, fingerprint, kind } = assets.at(-1);
          await client.command("canvas.show", { item: {
            id: source.id, projectId, kind, title: source.name, position: { x: 265, y: 65 + index * 355 },
            binding: { role: "material", objectRef: { assetId, revision, fingerprint, kind } },
          } });
        }
        async function send(payload) {
          try { return await client.command("canvas.createGeneration", payload); }
          catch (error) { if (error.receipt) return error.receipt; throw error; }
        }
        const before = await read();
        const receipt = await send(valid);
        const saved = await read();
        const rejected = candidate ? await send(invalid) : null;
        return { before, receipt, saved, rejected, after: await read() };
      }, { route, projectId, sources, valid, invalid, candidate });
      await page.reload({waitUntil: "domcontentloaded"});
      await savedIndicator.waitFor();
      const node = page.locator(`.react-flow__node[data-id="${valid.item.id}"]`);
      for (const source of sources) await page.locator(`.react-flow__node[data-id="${source.id}"]`).waitFor();
      if (candidate) {
        assert.equal(result.receipt.status, "applied", JSON.stringify(result.receipt));
        assert.deepEqual(result.saved.references.map(r => r.order), [0, 1]);
        assert.equal(result.rejected.status, "rejected");
        assert.equal(result.rejected.issues[0].code, "missing_object");
        assert.deepEqual(result.saved, result.after);
        await node.waitFor();
        for (const ref of valid.references) {
          await page.locator(`.react-flow__edge[data-id="${ref.id}"]`).waitFor();
        }
      } else {
        assert.equal(result.receipt.status, "rejected", JSON.stringify(result.receipt));
        assert.equal(result.receipt.issues[0].code, "invalid_input");
        assert.deepEqual(result.before, result.saved);
        assert.equal(await node.count(), 0);
      }
      assert.equal(result.saved.jobs.length, 0);
      const reloaded = await request(route);
      assert.deepEqual(reloaded, result.saved);
      await page.screenshot({ path: join(evidence, mode + ".png") });
      await writeFile(join(evidence, mode + "-browser.json"), JSON.stringify({
        testedBackend: candidate ? execFileSync("git", ["rev-parse", "HEAD"], {encoding: "utf8"}).trim() : "d009b37e24c549b4524f3e72f5fb66ebf86f46c0", input: valid, receipt: result.receipt, rejection: candidate ? { input: invalid, receipt: result.rejected } : null,
        before: { cursor: result.before.eventCursor, canvasItems: result.before.canvasItems.length },
        afterReload: { cursor: reloaded.eventCursor, canvasItems: reloaded.canvasItems.map(({ id, title }) => ({ id, title })),
          references: reloaded.references, jobs: reloaded.jobs },
      }, null, 2) + "\n");
      await page.close();
      console.log(mode, result.receipt.status, result.receipt.issues?.[0]?.code ?? "", result.saved.references.map(r => r.order));
    } finally {
      await writeFile(join(evidence, mode + "-servers.log"), logs.join(""));
      await Promise.all(children.map(child => new Promise(resolve => {
        if (child.exitCode !== null || child.signalCode !== null) return resolve();
        child.once("exit", resolve);
        child.kill();
      })));
    }
  }
} finally {
  await browser.close();
}
