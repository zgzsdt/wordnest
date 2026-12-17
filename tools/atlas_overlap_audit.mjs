// 词群图重叠批量体检：连 Edge 的 DevTools 端口，逐词重画并量标签/圆框的重叠
const PORT = process.env.CDP_PORT || 9333;
const OUT = process.env.OUT || "wn_audit_result.json";
const CHUNK = 250;

async function getWs() {
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PORT}/json/list`);
      const list = await r.json();
      const page = list.find((t) => t.type === "page");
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
  const msg = JSON.parse(ev.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(JSON.stringify(msg.error)));
    else resolve(msg.result);
  }
});
await new Promise((res, rej) => {
  ws.addEventListener("open", res, { once: true });
  ws.addEventListener("error", rej, { once: true });
});

function send(method, params = {}, timeout = 180000) {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
    setTimeout(() => {
      if (pending.has(id)) {
        pending.delete(id);
        reject(new Error("timeout " + method));
      }
    }, timeout);
  });
}

async function evaluate(expr) {
  const r = await send("Runtime.evaluate", {
    expression: expr,
    awaitPromise: true,
    returnByValue: true,
    timeout: 170000,
  });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 400));
  return r.result && r.result.value;
}

await send("Page.enable");
await send("Runtime.enable");
await send("Page.navigate", { url: "http://127.0.0.1:5001/#/atlas/hold" });
await new Promise((r) => setTimeout(r, 6000));

const ready = await evaluate("!!(window.__wnAtlasDebug && document.getElementById('atlasCard'))");
if (!ready) {
  console.log("PAGE_NOT_READY");
  process.exit(2);
}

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
window.__auditChunk = async function (ids) {
  const res = [];
  const card = document.getElementById('atlasCard');
  const inter = (a, b) => {
    const x = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    const y = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    return (x > 1.5 && y > 1.5) ? x * y : 0;
  };
  for (const id of ids) {
    let w = null;
    try {
      const j = await fetch('/api/word/' + id).then(r => r.json());
      w = j.word || j;
    } catch (e) { res.push({ id: id, err: 'fetch' }); continue; }
    try {
      window.__wnAtlasDebug.paint(w);
      const gs = Array.prototype.slice.call(card.querySelectorAll('.tg-node'));
      const items = gs.map(function (g) {
        const t = g.querySelector('text');
        const tb = t.getBoundingClientRect();
        let cb = null;
        g.querySelectorAll('circle').forEach(function (c) {
          const b = c.getBoundingClientRect();
          if (!cb || b.width < cb.width) cb = b;
        });
        return {
          k: g.dataset.key,
          lab: t.textContent,
          t: { x: tb.left, y: tb.top, w: tb.width, h: tb.height },
          c: cb ? { x: cb.left, y: cb.top, w: cb.width, h: cb.height } : null
        };
      });
      const ov = [];
      for (let i = 0; i < items.length; i++) {
        for (let j = i + 1; j < items.length; j++) {
          const a = items[i], b = items[j];
          const tt = inter(a.t, b.t);
          if (tt > 3) ov.push({ t: 'TT', a: a.lab, b: b.lab, ar: Math.round(tt) });
          if (a.c && inter(a.c, b.t) > 3) ov.push({ t: 'CT', a: a.lab, b: b.lab, ar: Math.round(inter(a.c, b.t)) });
          if (b.c && inter(b.c, a.t) > 3) ov.push({ t: 'CT', a: b.lab, b: a.lab, ar: Math.round(inter(b.c, a.t)) });
        }
      }
      res.push({ id: id, word: w.word, ns: (w.senses || []).length, n: items.length, cnt: ov.length, ov: ov.slice(0, 6) });
    } catch (e) {
      res.push({ id: id, word: w && w.word, err: String(e).slice(0, 120) });
    }
  }
  return res;
};
true`);

const all = [];
for (let i = 0; i < ids.length; i += CHUNK) {
  const part = ids.slice(i, i + CHUNK);
  try {
    const r = await evaluate("__auditChunk(" + JSON.stringify(part) + ")");
    all.push(...r);
  } catch (e) {
    console.log("chunk fail", i, String(e).slice(0, 120));
  }
  console.log("progress", Math.min(i + CHUNK, ids.length), "/", ids.length);
}

const fs = await import("fs");
fs.writeFileSync(OUT, JSON.stringify(all));
const bad = all.filter((x) => (x.cnt || 0) > 0);
console.log("audited", all.length, "with-overlap", bad.length, "errors", all.filter((x) => x.err).length);
ws.close();
process.exit(0);