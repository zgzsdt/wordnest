// 复现/验收：编辑弹窗保存后不再出现 "Cannot read properties of null (reading 'fromTheme')"
// 流程：打开单词编辑弹窗 → 直接点保存 → 收集 window 报错 + toast 文本 + 页面落点
const PORT = process.env.CDP_PORT || "9336";
const WORD_ID = process.env.WORD_ID || "7015"; // deed

async function j(url, opt) { const r = await fetch(url, opt); return r.json(); }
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
async function ev(expr, awaitPromise = false) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise });
  return r.result?.result?.value ?? r.result;
}

await send("Page.enable");
await send("Runtime.enable");
await send("Page.navigate", { url: `http://127.0.0.1:5001/?t=${Date.now()}#/` });
await sleep(2600);

// 1) 挂错误收集器
console.log("errs-init:", JSON.stringify(await ev(`(function(){
  window.__errs = [];
  window.addEventListener('error', function(e){ window.__errs.push(String(e.message)); });
  window.addEventListener('unhandledrejection', function(e){ window.__errs.push('rej:' + String(e.reason && e.reason.message || e.reason)); });
  return 'ok';
})()`)));

// 2) 打开编辑弹窗
console.log("openEdit:", JSON.stringify(await ev(`(async function(){
  await openEdit(${WORD_ID});
  return { modalOpen: document.getElementById('modal').classList.contains('open'),
           title: document.getElementById('modalTitle').textContent,
           word: S.edit && S.edit.word };
})()`, true)));

// 3) 直接保存（不改任何字段）
console.log("save:", JSON.stringify(await ev(`(async function(){
  var before = location.hash;
  await saveEdit();
  await new Promise(function(r){ setTimeout(r, 900); });
  return { errs: window.__errs, hashBefore: before, hashAfter: location.hash,
           modalOpen: document.getElementById('modal').classList.contains('open'),
           toast: (document.getElementById('toast') || {}).textContent || '' };
})()`, true)));

await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
const shot = await send("Page.captureScreenshot", { format: "png" });
(await import("node:fs")).writeFileSync(process.env.OUT || "screenshots\\_test-fromtheme-save.png", Buffer.from(shot.result.data, "base64"));
console.log("saved shot");
ws.close();
