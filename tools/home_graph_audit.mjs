// 首页/学习概览「词群图」小图重叠体检：连 Edge DevTools 端口，量每条标签与所有圆点的矩形是否相交
// 用法：$env:CDP_PORT='9333'; $env:PASSES='3'; node tools\home_graph_audit.mjs
const PORT = process.env.CDP_PORT || 9333;
const PASSES = +(process.env.PASSES || 3);
const BASE = process.env.BASE || "http://127.0.0.1:5001/";
const HASH = process.env.HASH || "#/words";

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

function send(method, params = {}, timeout = 60000) {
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
    timeout: 55000,
  });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 400));
  return r.result && r.result.value;
}

const MEASURE = `(function(){
  var box = document.querySelector('.graph');
  if (!box) return { err: 'no .graph' };
  var nodes = [].slice.call(box.querySelectorAll('.node'));
  var items = nodes.map(function (g) {
    var c = g.querySelector('circle').getBoundingClientRect();
    var t = g.querySelector('text').getBoundingClientRect();
    return { w: (g.querySelector('text').textContent || '').trim(), c: c, t: t };
  });
  var area = function (a, b) {
    var ox = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    var oy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return ox > 0 && oy > 0 ? ox * oy : 0;
  };
  var tt = [], ct = [];
  for (var i = 0; i < items.length; i++) {
    for (var j = i + 1; j < items.length; j++) {
      var a1 = area(items[i].t, items[j].t);
      if (a1 > 3) tt.push([items[i].w, items[j].w, Math.round(a1)]);
    }
    for (var k = 0; k < items.length; k++) {
      if (k === i) continue;
      var a2 = area(items[i].t, items[k].c);
      if (a2 > 3) ct.push([items[i].w, items[k].w, Math.round(a2)]);
    }
  }
  return { n: items.length, tt: tt, ct: ct, total: tt.length + ct.length };
})()`;

let results = [];
for (let p = 1; p <= PASSES; p++) {
  // 强制整页重载（清缓存）：只改 hash 只会跳锚点，JS 不会重跑
  if (p === 1) await send("Page.navigate", { url: BASE + HASH });
  else await send("Page.reload", { ignoreCache: true });
  let r = null;
  for (let w = 0; w < 25; w++) {
    await new Promise((res) => setTimeout(res, 600));
    r = await evaluate(MEASURE);
    if (r && r.n) break;
  }
  if (!r || !r.n) {
    console.log("pass" + p + ": 没拿到小图", JSON.stringify(r));
    continue;
  }
  results.push(r);
  console.log(
    `pass${p}: 节点 ${r.n} | 文字压文字 ${r.tt.length} | 文字压圆点 ${r.ct.length} | 合计 ${r.total}`
  );
  if (r.total) {
    console.log("  样例:", JSON.stringify((r.tt || []).slice(0, 6)), JSON.stringify((r.ct || []).slice(0, 6)));
  }
}
const worst = Math.max(...results.map((r) => r.total));
console.log(worst === 0 ? "全部干净：三遍均 0 重叠" : "仍有重叠，最差一遍 " + worst + " 处");
ws.close();