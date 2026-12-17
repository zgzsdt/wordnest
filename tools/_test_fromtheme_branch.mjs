// 验收 fromTheme 分支：从话题详情进编辑弹窗保存后，应回到该话题页且不报错
const PORT = process.env.CDP_PORT || "9336";
const WORD_ID = process.env.WORD_ID || "7015";
const THEME = process.env.THEME || "人物与传记·职业与职位";

async function j(url, opt) { const r = await fetch(url, opt); return r.json(); }
const targets = await j(`http://127.0.0.1:${PORT}/json/list`);
const t = targets.find((x) => x.type === "page");
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((res) => (ws.onopen = res));
let id = 0;
const waiters = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && waiters.has(m.id)) { waiters.get(m.id)(m); waiters.delete(m.id); } };
function send(method, params) { const mid = ++id; ws.send(JSON.stringify({ id: mid, method, params: params || {} })); return new Promise((r) => waiters.set(mid, r)); }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function ev(expr, awaitPromise = false) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise });
  return r.result?.result?.value ?? r.result;
}

await send("Page.enable"); await send("Runtime.enable");
await send("Page.navigate", { url: `http://127.0.0.1:5001/?t=${Date.now()}#/` });
await sleep(2500);

await ev(`(function(){ window.__errs=[]; window.addEventListener('error',function(e){window.__errs.push(String(e.message));}); window.addEventListener('unhandledrejection',function(e){window.__errs.push('rej:'+String(e.reason&&e.reason.message||e.reason));}); return 'ok'; })()`);

console.log("openEdit:", JSON.stringify(await ev(`(async function(){
  await openEdit(${WORD_ID}, { fromTheme: ${JSON.stringify(THEME)} });
  return { open: document.getElementById('modal').classList.contains('open'),
           from: S.edit && S.edit.fromTheme,
           word: S.edit && S.edit.word };
})()`, true)));

console.log("save:", JSON.stringify(await ev(`(async function(){
  await saveEdit();
  await new Promise(function(r){ setTimeout(r, 1200); });
  return { errs: window.__errs, hash: location.hash,
           toast: (document.getElementById('toast')||{}).textContent || '',
           title: (document.querySelector('.page-title')||{}).textContent || '' };
})()`, true)));

const shot = await send("Page.captureScreenshot", { format: "png" });
(await import("node:fs")).writeFileSync(process.env.OUT || "screenshots\\_test-fromtheme-branch.png", Buffer.from(shot.result.data, "base64"));
console.log("shot saved"); ws.close();
