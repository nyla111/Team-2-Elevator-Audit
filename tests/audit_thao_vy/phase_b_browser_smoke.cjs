const { spawn } = require("node:child_process");
const path = require("node:path");
const assert = require("node:assert/strict");

const child = spawn("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe", [
  "--headless=new", "--no-first-run", "--disable-background-networking", "--remote-debugging-pipe",
  "--user-data-dir=" + path.join(__dirname, "smoke-profile"), "about:blank",
], { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"], windowsHide: true });

let id = 0;
const pending = new Map();
let buffer = "";
child.stdio[4].on("data", chunk => {
  buffer += chunk.toString();
  let end;
  while ((end = buffer.indexOf("\0")) !== -1) {
    const packet = JSON.parse(buffer.slice(0, end));
    buffer = buffer.slice(end + 1);
    const deferred = pending.get(packet.id);
    if (!deferred) continue;
    pending.delete(packet.id);
    packet.error ? deferred.reject(packet.error) : deferred.resolve(packet.result);
  }
});
function send(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const currentId = ++id;
    pending.set(currentId, { resolve, reject });
    child.stdio[3].write(JSON.stringify({id: currentId, method, params, sessionId}) + "\0");
  });
}
async function run(sessionId, expression) {
  const out = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, sessionId);
  if (out.exceptionDetails) throw Error(out.exceptionDetails.exception?.description ?? out.exceptionDetails.text);
  return out.result.value;
}
async function tab() {
  const {targetId} = await send("Target.createTarget", {url: "about:blank"});
  const {sessionId} = await send("Target.attachToTarget", {targetId, flatten: true});
  await send("Page.navigate", {url: "http://127.0.0.1:8765"}, sessionId);
  await until(sessionId, "document.querySelector('.sidebar-footer')?.textContent.includes('Test stub connected')");
  return sessionId;
}
async function until(sessionId, condition) {
  for (let i = 0; i < 150; i++) {
    if (await run(sessionId, condition)) return;
    await new Promise(resolve => setTimeout(resolve, 35));
  }
  throw Error("Timed out waiting for " + condition + "\n" + await run(sessionId, "document.body.innerText.slice(0, 400)"));
}
function click(sessionId, selector, label) {
  return run(sessionId, `[...document.querySelectorAll(${JSON.stringify(selector)})].find(e => e.textContent.includes(${JSON.stringify(label)})).click()`);
}

const watchdog = setTimeout(() => { child.kill(); process.exit(3); }, 24000);
(async () => {
  const dashboard = await tab();
  await click(dashboard, "button", "Sign in");
  await until(dashboard, "document.querySelector('.operator')?.textContent.includes('ADMIN')");
  await click(dashboard, "nav button", "Incidents & diagnostics");
  await until(dashboard, "document.body.innerText.includes('Simulated incident queue')");
  const cabin = await tab();
  await click(cabin, "nav button", "Simulator (stub)");
  await until(cabin, "document.body.innerText.includes('E1 operating panel')");
  await run(dashboard, `new Promise(resolve => {
    const check = () => {
      if ([...document.querySelectorAll('.incident-card')].some(e => e.innerText.includes('MEDICAL'))) {
        window.alertRendered = Date.now();
        observer.disconnect();
        resolve(true);
      }
    };
    const observer = new MutationObserver(check);
    observer.observe(document.body, {childList: true, subtree: true, characterData: true});
    resolve(true);
  })`);
  const trigger = await run(cabin, `(async () => {
    const start = Date.now();
    const res = await fetch('/api/v1/operational/emergency/trigger', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({elevator_id: 'E1', option: 'MEDICAL'}),
    });
    return {start, status: res.status, record: (await res.json()).incident};
  })()`);
  assert.equal(trigger.status, 201);
  await until(dashboard, "Boolean(window.alertRendered)");
  const latency = await run(dashboard, "window.alertRendered") - trigger.start;
  await until(cabin, "document.querySelector('.simulation-toolbar')?.parentElement.innerText.includes('EMERGENCY')");
  const cabinView = await run(cabin, `(async () => {
    const fleet = await (await fetch('/api/v1/fleet/status')).json();
    const first = fleet.elevators.find(c => c.elevator_id === 'E1');
    const panel = document.querySelector('.simulation-toolbar').parentElement;
    return {messageFromApi: first.message_to_occupants, viewRendersMessage: panel.innerText.includes(first.message_to_occupants)};
  })()`);
  const buttons = await run(dashboard, "[...document.querySelector('.incident-card').querySelectorAll('button')].map(el => el.textContent)");
  console.log(JSON.stringify({alertLatencyUpperBoundMs: latency, alertContext: {
    car: trigger.record.elevator_id, floor: trigger.record.floor, direction: trigger.record.direction,
  }, cabinView, medicalIncidentButtons: buttons}, null, 2));
  await send("Browser.close");
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
  child.kill();
}).finally(() => clearTimeout(watchdog));
