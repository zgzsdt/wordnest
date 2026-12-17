// 「搭配」节点体检：每个有搭配的词都重画一遍，看
//   1) 搭配是否都画出来了（没被上限吃掉）            2) 搭配的连线会不会从别的节点身上穿过去
//   3) 没挂义项的搭配是不是自己成束（有「搭配」枝节点）
// 用法：$env:CDP_PORT='9333'; node tools\collo_bundle_audit.mjs
import fs from "node:fs";

const PORT = process.env.CDP_PORT || 9333;
const LIST = process.env.LIST || "tools/_collo_words.json";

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
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) {
    const { resolve, reject } = pending.get(m.id);
    pending.delete(m.id);
    if (m.error) reject(new Error(JSON.stringify(m.error)));
    else resolve(m.result);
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
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 300));
  return r.result && r.result.value;
}

const words = JSON.parse(fs.readFileSync(LIST, "utf8"));
// 强制重载一次：不然浏览器拿的是上一版 app.js，改了代码也测不出来
await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Page.navigate", { url: "http://127.0.0.1:5001/#/atlas/hold" });
await new Promise((r) => setTimeout(r, 1200));
await send("Page.reload", { ignoreCache: true });
await new Promise((r) => setTimeout(r, 4000));
console.log("待检词数", words.length);

const CHECK = (id) => `(async function(){
  var w = await fetch('/api/word/${id}').then(function(r){return r.json();});
  w = w.word || w;
  if (!window.__wnAtlasDebug) return {err:'no hook'};
  window.__wnAtlasDebug.paint(w);
  await new Promise(function(r){setTimeout(r,60);});
  var gs = [].slice.call(document.querySelectorAll('#atlasCard .tg-node'));
  var nodes = gs.map(function(g){
    // 第一个 circle 是光晕（r=18），真正的点是最后一个，用光晕会误报
    var cs = [].slice.call(g.querySelectorAll('circle'));
    var c = cs[cs.length - 1];
    var r = c ? (+c.getAttribute('r') || 9) : 9;
    var m = (g.getAttribute('transform')||'').match(/translate\\(([-\\d.]+)[ ,]([-\\d.]+)\\)/);
    return { key: g.getAttribute('data-key'), type: g.className.baseVal||g.getAttribute('class'),
             sense: g.getAttribute('data-sense'), x: m?+m[1]:0, y: m?+m[2]:0, r: r,
             text: (g.querySelector('text')||{}).textContent||'' };
  });
  var collos = nodes.filter(function(n){ return n.type.indexOf('collo')>=0; });
  var senses = nodes.filter(function(n){ return n.type.indexOf('sense')>=0; });
  var hub = nodes.filter(function(n){ return n.key === 'cHub'; });
  var center = nodes.filter(function(n){ return n.type.indexOf('center')>=0; })[0];
  var expect = Math.min((w.collocations||[]).length, 8);
  var freeN = (w.collocations||[]).filter(function(c){ return !c.sense_id; }).length;
  // 搭配连线会不会穿过别的节点（用直线近似：中心/义项 → 搭配）
  var crossed = [];
  collos.forEach(function(cn){
    var from = center;
    if (cn.sense !== '' && cn.sense !== null) from = senses[+cn.sense] || center;
    // 没挂义项的搭配是「中心 → 搭配枝节点 → 词」，起点是枝节点不是中心
    if (cn.sense === '' || cn.sense === null) from = nodes.filter(function(n){ return n.key === 'cHub'; })[0] || center;
    if (!from) return;
    nodes.forEach(function(o){
      if (o === cn || o === from) return;
      if (o.key === 'smHub' || o.key === 'inHub' || o.key === 'cHub') return;
      var vx = cn.x - from.x, vy = cn.y - from.y, L = Math.hypot(vx,vy);
      if (!L) return;
      var t = ((o.x-from.x)*vx + (o.y-from.y)*vy)/(L*L);
      if (t < 0.12 || t > 0.92) return;
      var qx = from.x+vx*t, qy = from.y+vy*t;
      var d = Math.hypot(o.x-qx, o.y-qy);
      if (d < o.r + cn.r + 2) crossed.push(cn.text + ' 的连线穿过 ' + (o.text||o.key));
    });
  });
  return { word: w.word, expect: expect, drawn: collos.filter(function(n){return n.key!=='cHub';}).length,
           hub: hub.length, free: freeN, crossed: crossed.slice(0,6), nCrossed: crossed.length };
})()`;

let bad = 0;
const problems = [];
for (const it of words) {
  let r;
  try {
    r = await evaluate(CHECK(it.id));
  } catch (e) {
    console.log(it.word, "出错", String(e).slice(0, 120));
    bad++;
    continue;
  }
  if (!r || r.err) {
    console.log(it.word, "取不到", JSON.stringify(r));
    bad++;
    continue;
  }
  const issues = [];
  if (r.drawn < r.expect) issues.push(`只画了 ${r.drawn}/${r.expect} 条搭配`);
  if (r.free > 0 && r.hub === 0) issues.push(`有 ${r.free} 条没挂义项却没有「搭配」束`);
  if (r.nCrossed) issues.push(`连线穿过别的节点 ${r.nCrossed} 处：${r.crossed.join('；')}`);
  if (issues.length) {
    problems.push({ word: r.word, issues });
    bad++;
    console.log("✗", r.word, "|", issues.join(" | "));
  }
}
console.log(bad ? `有问题的词 ${bad}/${words.length}` : `全部 ${words.length} 个词的搭配都正常`);
fs.writeFileSync("screenshots/collo-audit.json", JSON.stringify(problems, null, 2));
ws.close();