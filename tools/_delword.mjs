// 「删除此词」按钮背后那条链是不是真的删干净：
// DELETE /api/word/<id> 之后，词、义项、近义、搭配、形近成员都要没，
// 别的词的形近里也不该再挂着它（以前就会有「删了还在别人的图上」）。
import fs from "node:fs";

const CDP_PORT = process.env.CDP_PORT || "9336";
const APP_PORT = process.env.PORT || "5002";
const res = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`);
const page = (await res.json()).find((t) => t.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl);
let seq = 0; const pend = new Map();
ws.onmessage = (e2) => { const m = JSON.parse(e2.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
await new Promise((r) => (ws.onopen = r));
const send = (method, params = {}) => new Promise((r) => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  return r.result && r.result.value;
};
await send("Page.navigate", { url: `http://127.0.0.1:${APP_PORT}/?t=${Date.now()}#/book` });
await new Promise((r) => setTimeout(r, 3000));

const out = await ev(`(async function(){
  var log = [];
  var s = await (await fetch('/api/search?q=abide&_=' + Date.now())).json();
  var hit = (s.items || [])[0];
  if (!hit) return JSON.stringify({ err: '找不到测试词 abide' });
  var id = hit.id;
  var before = await (await fetch('/api/word/' + id + '?_=' + Date.now())).json();
  log.push('删除前：' + hit.word + ' #' + id + ' 义项' + (before.word.senses || []).length +
           ' 形近' + (before.word.similar || []).length);
  // 找一个把 abide 当形近的邻居，删完再看它
  var nb = (before.word.similar || [])[0];
  var del = await fetch('/api/word/' + id, { method: 'DELETE' });
  log.push('DELETE 状态：' + del.status);
  var after = await (await fetch('/api/word/' + id + '?_=' + Date.now())).json();
  log.push('删除后再读：' + JSON.stringify(after).slice(0, 80));
  var s2 = await (await fetch('/api/search?q=abide&_=' + Date.now())).json();
  log.push('搜索还能找到：' + (s2.items || []).length);
  if (nb) {
    var nid = nb.word_id;
    if (nid) {
      var nw = await (await fetch('/api/word/' + nid + '?_=' + Date.now())).json();
      var left = ((nw.word || {}).similar || []).filter(function(x){ return String(x.word).toLowerCase() === 'abide'; });
      log.push('邻居 ' + nb.word + ' 的形近里还挂着 abide：' + left.length);
    }
  }
  return JSON.stringify(log, null, 1);
})()`);
console.log(out);
fs.writeFileSync("screenshots/delete-word-audit.json", out || "", "utf8");
process.exit(0);