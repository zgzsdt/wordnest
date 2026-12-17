import fs from "node:fs";
const PORT = process.env.CDP_PORT || "9336";
const wid = process.env.WID || "2597";
const res = await fetch(`http://127.0.0.1:${PORT}/json/list`);
const page = (await res.json()).find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
const send = (m, p = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method: m, params: p })); });
ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m.result); pending.delete(m.id); } };
await new Promise((r) => (ws.onopen = r));
await send("Runtime.enable"); await send("Page.enable");
await send("Page.navigate", { url: `http://127.0.0.1:5001/?_=${Date.now()}#/atlas/housework` });
await new Promise((r) => setTimeout(r, 3000));
const info = await send("Runtime.evaluate", {
  expression: `(async function(){
    var r = await fetch('/api/word/${wid}?_=' + Date.now(), {cache:'no-store'});
    var j = await r.json();
    var gs = Array.prototype.slice.call(document.querySelectorAll('#atlasCard .tg-node.similar'));
    return JSON.stringify({
      status: r.status,
      keys: Object.keys(j || {}),
      api: ((j.word||j).similar||[]).map(function(x){ return x.word; }),
      graph: gs.map(function(g){ return (g.querySelector('text')||{}).textContent; })
    });
  })()`,
  awaitPromise: true, returnByValue: true });
console.log(info.result?.value);
const shot = await send("Page.captureScreenshot", { format: "png" });
fs.writeFileSync(`screenshots/_sim-hide.png`, Buffer.from(shot.data, "base64"));
process.exit(0);
