// 在登录态页面里执行一段表达式，结果打到控制台
// 用法: $env:EXPR='...'; node tools\_qeval.mjs
const PORT = process.env.CDP_PORT || "9336";
const EXPR = process.env.EXPR || "1";
const j = async (u, o) => (await fetch(u, o)).json();
const targets = await j(`http://127.0.0.1:${PORT}/json/list`);
const t = targets.find((x) => x.type === "page");
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const w = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && w.has(m.id)) { w.get(m.id)(m); w.delete(m.id); } };
const send = (method, params) => { const i = ++id; ws.send(JSON.stringify({ id: i, method, params: params || {} })); return new Promise((r) => w.set(i, r)); };
const r = await send("Runtime.evaluate", {
  expression: EXPR, awaitPromise: true, returnByValue: true,
});
console.log(JSON.stringify(r.result?.result?.value ?? r.result?.exceptionDetails ?? r, null, 1));
ws.close();