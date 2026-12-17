// 通用截图：导航到指定 hash → 跑一段 JS（比如填筛选框）→ 滚到某个元素 → 截图
// 用法: env: CDP_PORT OUT HASH EXPR SEL FULL
import { writeFileSync } from "node:fs";

const PORT = process.env.CDP_PORT || "9336";
const OUT = process.env.OUT || "screenshots\\_q-shot.png";
const HASH = process.env.HASH || "#/";
const EXPR = process.env.EXPR || "";
const SEL = process.env.SEL || "";
const FULL = process.env.FULL !== "0";

async function j(url, opt) {
  const r = await fetch(url, opt);
  return r.json();
}
const targets = await j(`http://127.0.0.1:${PORT}/json/list`);
let t = targets.find((x) => x.type === "page");
if (!t) t = await j(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: "PUT" });
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((res) => (ws.onopen = res));
let id = 0;
const waiters = new Map();
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && waiters.has(m.id)) { waiters.get(m.id)(m); waiters.delete(m.id); }
};
function send(method, params) {
  const mid = ++id;
  ws.send(JSON.stringify({ id: mid, method, params: params || {} }));
  return new Promise((res) => waiters.set(mid, res));
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

await send("Page.enable");
await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", {
  width: 1440, height: 1100, deviceScaleFactor: 1, mobile: false,
});
await send("Page.navigate", { url: `http://127.0.0.1:5001/?t=${Date.now()}${HASH}` });
await sleep(2600);

if (EXPR) {
  const r = await send("Runtime.evaluate", {
    expression: EXPR, returnByValue: true, awaitPromise: true,
  });
  console.log("eval:", JSON.stringify(r.result?.result?.value ?? r.result ?? r));
  await sleep(600);
}
if (SEL) {
  const r = await send("Runtime.evaluate", {
    expression: `(function(){
      var el=document.querySelector(${JSON.stringify(SEL)});
      if(!el) return 'not found';
      el.scrollIntoView({block:'start'});
      var y=el.getBoundingClientRect().top+window.scrollY-16;
      window.scrollTo(0,y);
      return 'scrolled to '+Math.round(y);
    })()`,
    returnByValue: true,
  });
  console.log("scroll:", r.result?.result?.value);
  await sleep(500);
}
if (FULL) {
  const h = await send("Runtime.evaluate", {
    expression: "document.documentElement.scrollHeight", returnByValue: true,
  });
  console.log("page height:", h.result?.result?.value);
}
const shot = await send("Page.captureScreenshot", {
  format: "png", captureBeyondViewport: FULL,
});
writeFileSync(OUT, Buffer.from(shot.result.data, "base64"));
console.log("saved", OUT);
ws.close();