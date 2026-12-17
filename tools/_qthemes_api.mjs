// 直接在页面里拉 /api/themes，看服务端真实顺序
import { writeFileSync } from "node:fs";
const PORT = process.env.CDP_PORT || "9336";
const j = async (u, o) => (await fetch(u, o)).json();
const targets = await j(`http://127.0.0.1:${PORT}/json/list`);
const t = targets.find((x) => x.type === "page");
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const w = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && w.has(m.id)) { w.get(m.id)(m); w.delete(m.id); } };
const send = (method, params) => { const i = ++id; ws.send(JSON.stringify({ id: i, method, params: params || {} })); return new Promise((r) => w.set(i, r)); };
const r = await send("Runtime.evaluate", {
  expression: `fetch('/api/themes?x='+Date.now(),{cache:'no-store'}).then(r=>r.json()).then(j=>j.themes.map(t=>t.name+'('+t.total+')').join(' / '))`,
  awaitPromise: true, returnByValue: true,
});
console.log(r.result?.result?.value);
ws.close();