/** Negative HTTP scheduling fixtures in the ordinary production App.
 * Injected snapshots/counters do not represent a scientific campaign, measured
 * forwards, backend reactivation, or an equivalence result. No model is loaded.
 */
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";

const args = Object.fromEntries(process.argv.slice(2).map(arg => arg.replace(/^--/, "").split("=")));
const ui = args.ui || "http://127.0.0.1:5182", api = args.api || "http://127.0.0.1:4112";
const cdp = args.cdp || "http://127.0.0.1:9452", output = args.output || "/tmp/issue142-status-race-browser";
for (const address of [ui, api, cdp]) assert.ok(["localhost", "127.0.0.1"].includes(new URL(address).hostname));
const initial = await (await fetch(`${api}/api/inference/equivalence/status`)).json();
const capabilities = await (await fetch(`${api}/api/inference/capabilities`)).json();
assert.equal(capabilities.isolated, true);
assert.equal(initial.activated, false, "use a separate, never-started artificial test directory");
assert.equal(capabilities.models.find(model => model.kind === "real").authorized, false);
const model = capabilities.models.find(item => item.id === "fixture-v1");
await fs.mkdir(output, { recursive: true });
const tabs = await (await fetch(`${cdp}/json`)).json();
const ws = new WebSocket(tabs.find(tab => tab.type === "page").webSocketDebuggerUrl);
await new Promise(resolve => ws.addEventListener("open", resolve, { once: true }));
let serial = 0, current = null;
const commands = new Map(), events = [], checks = [], transportErrors = [];
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++serial; commands.set(id, { resolve, reject }); ws.send(JSON.stringify({ id, method, params }));
  });
}
const fulfill = (id, value) => send("Fetch.fulfillRequest", { requestId: id, responseCode: 200,
  responseHeaders: [{ name: "Content-Type", value: "application/json" },
    { name: "Access-Control-Allow-Origin", value: new URL(ui).origin }],
  body: Buffer.from(JSON.stringify(value)).toString("base64") });
ws.addEventListener("message", ({ data }) => {
  const message = JSON.parse(data);
  if (message.id) {
    const item = commands.get(message.id); commands.delete(message.id);
    if (message.error) item?.reject(message.error); else item?.resolve(message.result);
    return;
  }
  events.push(message);
  if (message.method !== "Fetch.requestPaused") return;
  const request = message.params, testCase = current;
  void (async () => {
    if (!testCase || request.request.method === "OPTIONS") return send("Fetch.continueRequest", { requestId: request.requestId });
    if (request.request.url.endsWith("/equivalence/start")) {
      assert.equal(request.request.method, "POST"); testCase.prepared = true;
      return fulfill(request.requestId, testCase.fresh);
    }
    if (!testCase.prepared) { testCase.held.push(request); return; }
    testCase.latestDelivered = true;
    return fulfill(request.requestId, testCase.fresh);
  })().catch(error => transportErrors.push(String(error)));
});
async function evaluate(expression) {
  const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true, userGesture: true });
  if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
async function waitFor(predicate, description) {
  const limit = Date.now() + 20000;
  while (Date.now() < limit) {
    assert.deepEqual(transportErrors, []);
    if (await predicate()) return;
    await delay(50);
  }
  throw new Error(`Timeout: ${description}`);
}
async function click(label) {
  const point = await evaluate(`(() => {const button=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()===${JSON.stringify(label)}&&b.getClientRects().length);if(!button||button.disabled)throw Error('Unavailable: '+${JSON.stringify(label)});button.scrollIntoView({block:'center'});const r=button.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2};})()`);
  await send("Input.dispatchMouseEvent", { type: "mousePressed", button: "left", clickCount: 1, ...point });
  await send("Input.dispatchMouseEvent", { type: "mouseReleased", button: "left", clickCount: 1, ...point });
}
const snapshot = (status, count) => ({ activated: true,
  descriptor: { authorization_sha256: "a".repeat(64), manifest_sha256: "b".repeat(64), kind: "fixture" },
  campaign: { status, forwards_reserved: count }, sources: [], model });
const notPrepared = { activated: false, descriptor: null, campaign: { status: "NOT_PREPARED" }, sources: [], model: null };
const panelText = () => evaluate("document.querySelector('.inference-comparison-controls')?.innerText || ''");
try {
  await send("Page.enable"); await send("Runtime.enable"); await send("Network.enable");
  await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send("Fetch.enable", { patterns: [
    { urlPattern: `${api}/api/inference/equivalence/status`, requestStage: "Response" },
    { urlPattern: `${api}/api/inference/equivalence/start`, requestStage: "Request" }
  ] });
  const cases = [
    { name: "negative_late_COMPLETED_cannot_replace_STOPPED", old: snapshot("COMPLETED", 8), fresh: snapshot("STOPPED", 8), text: "Comparación detenida", count: 8 },
    { name: "negative_late_PENDING_cannot_reduce_COMPLETED_count", old: snapshot("PENDING", 2), fresh: snapshot("COMPLETED", 8), text: "Cuatro parejas verificadas", count: 8 },
    { name: "negative_initial_NOT_PREPARED_cannot_erase_accepted_preparation", old: notPrepared, fresh: snapshot("PENDING", 0), text: "Pendiente de completar las dos vías", count: 0 }
  ];
  for (const testCase of cases) {
    current = { ...testCase, held: [], prepared: false, latestDelivered: false };
    await send("Page.navigate", { url: ui });
    await waitFor(() => current.held.length > 0, "initial status held by negative HTTP fixture");
    await waitFor(async () => (await evaluate("document.querySelector('.inference-service-state')?.innerText || ''")).includes("Servicio de análisis disponible"), "production App ready");
    await click("Replay"); await click("MIT-BIH");
    await evaluate("document.querySelector('.inference-configuration').open=true");
    await click("Preparar comparación artificial");
    await waitFor(async () => current.latestDelivered && (await panelText()).includes(testCase.text), "newer status rendered");
    const held = current.held.splice(0);
    for (const request of held) await fulfill(request.requestId, testCase.old);
    for (const request of held) {
      if (request.networkId) await waitFor(() => events.some(event => event.method === "Network.loadingFinished" && event.params.requestId === request.networkId), "late HTTP body delivered");
    }
    await evaluate("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");
    const text = await panelText();
    assert.ok(text.includes(testCase.text), text);
    assert.ok(text.includes(`Operaciones consumidas: ${testCase.count}/8`), text);
    const screenshot = await send("Page.captureScreenshot", { format: "png" });
    await fs.writeFile(path.join(output, `${testCase.name}.png`), Buffer.from(screenshot.data, "base64"));
    checks.push({ name: testCase.name, result: "PASS", late_snapshots: held.length, visible_text: text });
    console.log(`PASS ${testCase.name}`);
  }
  const prohibited = events.filter(event => event.method === "Network.requestWillBeSent" && /\/inference\/(windows|model\/load|equivalence\/offline)$/.test(new URL(event.params.request.url).pathname));
  assert.deepEqual(prohibited, [], "status refresh does not load or infer");
  const final = await (await fetch(`${api}/api/inference/equivalence/status`)).json();
  assert.deepEqual(final, initial, "negative UI snapshots never mutate the actual server campaign");
  assert.deepEqual(events.filter(event => event.method === "Runtime.exceptionThrown"), []);
  await fs.writeFile(path.join(output, "status-race-browser.json"), JSON.stringify({ checks,
    scope: "negative artificial HTTP snapshots only; no model load/forward, real ECG, scientific equivalence or backend campaign mutation",
    backend_unchanged: true, load_or_forward_requests: 0, transportErrors }, null, 2));
  console.log(`PASS ${checks.length} negative browser scenarios`);
} finally { await send("Fetch.disable").catch(() => {}); ws.close(); }
