// 折叠统计：逐词重画，统计形近束里「＋N」还有没有出现、出现的词已画了多少个
const PORT = process.env.CDP_PORT || "9336";
const OUT = process.env.OUT || "screenshots/fold-stat.json";
const CHUNK = 250;

async function getWs() {
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
      const page = (await r.json()).find((t) => t.type === "page");
      if (page && page.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch (e) {}
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error("devtools not ready");
}
const ws = new WebSocket(await getWs());
let seq = 0;
const pending = new Map();
ws.addEventListener("message", (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) {
    const { resolve, reject } = pending.get(m.id);
    pending.delete(m.id);
    if (m.error) reject(new Error(JSON.stringify(m.error)));
    else resolve(m.result);
  }
});
await new Promise((res, rej) => { ws.addEventListener("open", res, { once: true }); ws.addEventListener("error", rej, { once: true }); });
function send(method, params = {}, timeout = 180000) {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
    setTimeout(() => { if (pending.has(id)) { pending.delete(id); reject(new Error("timeout " + method)); } }, timeout);
  });
}
async function evaluate(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true, timeout: 170000 });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 300));
  return r.result && r.result.value;
}
await send("Page.enable");
await send("Runtime.enable");
await send("Page.navigate", { url: "http://127.0.0.1:5001/#/atlas/hold" });
await new Promise((r) => setTimeout(r, 6000));
if (!(await evaluate("!!(window.__wnAtlasDebug && document.getElementById('atlasCard'))"))) { console.log("PAGE_NOT_READY"); process.exit(2); }

const ids = await evaluate(`(async () => {
  const out = [];
  for (let p = 1; p <= 40; p++) {
    const j = await fetch('/api/words?page=' + p + '&size=300').then(r => r.json());
    const items = j.items || [];
    items.forEach(it => out.push(it.id));
    if (items.length < 300) break;
  }
  return out;
})()`);
console.log("words:", ids.length);

await evaluate(`
window.__foldChunk = async function (ids) {
  const res = [];
  const card = document.getElementById('atlasCard');
  for (const id of ids) {
    let w = null;
    try { const j = await fetch('/api/word/' + id).then(r => r.json()); w = j.word || j; }
    catch (e) { res.push({ id: id, err: 'fetch' }); continue; }
    try {
      window.__wnAtlasDebug.paint(w);
      const gs = Array.prototype.slice.call(card.querySelectorAll('.tg-node'));
      const sims = gs.filter(function (g) { return String(g.dataset.key || '').indexOf('sm') === 0; });
      let plus = null, drawn = 0, dmin = 999, dmax = -999;
      sims.forEach(function (g) {
        const t = (g.querySelector('text') || {}).textContent || '';
        if (t.charAt(0) === '＋') { plus = t; return; }
        if (!t || t === '形近') return;
        drawn++;
        const m = /translate\(([-\d.]+) ([-\d.]+)\)/.exec(g.getAttribute('transform') || '');
        if (m) {
          const dx = parseFloat(m[1]) - 500, dy = (parseFloat(m[2]) - 300) / 0.82;
          const d = Math.atan2(dy, dx) * 180 / Math.PI;
          if (d < dmin) dmin = d;
          if (d > dmax) dmax = d;
        }
      });
      res.push({ id: id, word: w.word, total: (w.similar || []).length, drawn: drawn, plus: plus,
                 span: dmax > dmin ? Math.round(dmax - dmin) : 0, lo: Math.round(dmin), hi: Math.round(dmax) });
    } catch (e) { res.push({ id: id, word: w && w.word, err: String(e).slice(0, 100) }); }
  }
  return res;
};
true`);

const all = [];
for (let i = 0; i < ids.length; i += CHUNK) {
  try { all.push(...(await evaluate("__foldChunk(" + JSON.stringify(ids.slice(i, i + CHUNK)) + ")"))); }
  catch (e) { console.log("chunk fail", i, String(e).slice(0, 100)); }
  console.log("progress", Math.min(i + CHUNK, ids.length), "/", ids.length);
}
const fs = await import("fs");
fs.writeFileSync(OUT, JSON.stringify(all));
const folded = all.filter((x) => x.plus);
console.log("audited", all.length, "errors", all.filter((x) => x.err).length, "folded", folded.length);
console.log(JSON.stringify(folded.slice(0, 25).map((x) => [x.word, x.drawn + "/" + x.total + " " + x.plus])));
ws.close();
process.exit(0);