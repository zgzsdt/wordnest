// 打开话题网络页，读卡片文字并截图
// 用法: node tools\_qthemes.mjs    env: CDP_PORT, OUT
import { writeFileSync } from "node:fs";

const PORT = process.env.CDP_PORT || "9336";
const OUT = process.env.OUT || "screenshots\\_q-themes.png";
const HASH = process.env.HASH || "#/themes";

async function j(url, opt) {
  const r = await fetch(url, opt);
  return r.json();
}

const targets = await j(`http://127.0.0.1:${PORT}/json/list`);
let t = targets.find((x) => x.type === "page");
if (!t) {
  t = await j(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: "PUT" });
}
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((res) => (ws.onopen = res));
let id = 0;
const waiters = new Map();
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && waiters.has(m.id)) {
    waiters.get(m.id)(m);
    waiters.delete(m.id);
  }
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
await sleep(2500);

const ev = await send("Runtime.evaluate", {
  expression: `(function(){
    var cards = [].slice.call(document.querySelectorAll('.theme-card'));
    return JSON.stringify({
      n: cards.length,
      list: cards.map(function(c){ return c.innerText.replace(/\\n/g,' | '); })
    });
  })()`,
  returnByValue: true,
});
console.log(ev.result?.result?.value || JSON.stringify(ev));

const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
writeFileSync(OUT, Buffer.from(shot.result.data, "base64"));
console.log("saved", OUT);
ws.close();