// 真实链路走一遍：打开 actress 的编辑弹窗 → 点掉唯一的 assert → 点「保存到数据库」
// → 重新加载，看形近是不是真的没了。跑之前 5001 必须是新代码。
import fs from "node:fs";

const CDP_PORT = process.env.CDP_PORT || "9336";
const APP_PORT = process.env.PORT || "5001";
const res = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`);
const page = (await res.json()).find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
let seq = 0; const pend = new Map();
ws.onmessage = (e2) => { const m = JSON.parse(e2.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
await new Promise((r) => (ws.onopen = r));
const send = (method, params = {}) => new Promise((r) => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) return "EXC: " + JSON.stringify(r.exceptionDetails.text);
  return r.result && r.result.value;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

await send("Page.navigate", { url: `http://127.0.0.1:${APP_PORT}/?t=${Date.now()}#/edit/5829` });
await sleep(3500);

console.log("打开编辑弹窗前 #simRows：", await ev(`document.querySelectorAll('#simRows .row-box').length`));
console.log("第一行是：", await ev(`(document.querySelector('#simRows input[data-k=word]')||{}).value`));

// 点 ×
await ev(`(function(){var b=document.querySelector('#simRows .row-box .icon-btn'); if(b){b.click(); return 'clicked';} return 'no x';})()`);
await sleep(400);
console.log("点掉后提示：", await ev(`(document.getElementById('toast')||{textContent:''}).textContent.trim()`));
console.log("点掉后 #simRows：", await ev(`document.querySelectorAll('#simRows .row-box').length`));

// 点保存
console.log("点保存：", await ev(`(function(){
  var bs=[].slice.call(document.querySelectorAll('button'));
  var t=bs.filter(function(b){return b.textContent.trim()==='保存到数据库';})[0];
  if(!t) return 'no save btn';
  t.click(); return 'clicked';
})()`));
await sleep(2500);
console.log("保存后提示：", await ev(`(document.getElementById('toast')||{textContent:''}).textContent.trim()`));

// 重新读接口
const after = await ev(`(async function(){
  var j = await (await fetch('/api/word/5829?_=' + Date.now())).json();
  return JSON.stringify({ok:j.ok, similar:(j.word&&j.word.similar||[]).map(function(s){return s.word;}), senses:(j.word&&j.word.senses||[]).length});
})()`);
console.log("接口复核：", after);

// 词群图再看一眼
await ev(`location.hash = '#/atlas/actress'`);
await sleep(2500);
console.log("词群图上：", await ev(`[].slice.call(document.querySelectorAll('#atlasCard .sm-lbl, #atlasCard text')).map(function(n){return n.textContent;}).slice(0,12).join('|')`));
const shot = await send("Page.captureScreenshot", { format: "png" });
if (shot && shot.data) fs.writeFileSync("screenshots/_fix-actress.png", Buffer.from(shot.data, "base64"));
process.exit(0);