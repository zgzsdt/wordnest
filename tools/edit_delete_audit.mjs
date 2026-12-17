// 「删掉的东西是不是真的删掉了」体检：按钮点完、保存提示成功之后，再读一遍数据核对。
// 对应用户反复遇到的毛病：界面说删了，词群图上又冒出来（形近词就是被
// spelling_neighbors.json 自动补回来的）。这里逐个过：近义 / 搭配 / 义项 / 形近 /
// 等级 / 音标 / 话题。
//
// 破坏性操作，跑副本库：
//   $env:PORT='5002'; $env:CDP_PORT='9336'; node tools\edit_delete_audit.mjs
import fs from "node:fs";

const CDP_PORT = process.env.CDP_PORT || "9333";
const APP_PORT = process.env.PORT || "5002";
const OUT = process.env.OUT || "screenshots/edit-delete-audit.json";

async function getWs() {
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`);
      const list = await r.json();
      const page = list.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
      if (page) return page.webSocketDebuggerUrl;
    } catch (e) { /* 等 devtools */ }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error("devtools not ready");
}
const ws = new WebSocket(await getWs());
let seq = 0; const pend = new Map();
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pend.has(m.id)) { const { resolve } = pend.get(m.id); pend.delete(m.id); resolve(m.result); }
});
await new Promise((res) => ws.addEventListener("open", res, { once: true }));
const send = (method, params = {}) => new Promise((res) => { const id = ++seq; pend.set(id, { resolve: res }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) return { __err: (r.exceptionDetails.exception && r.exceptionDetails.exception.description) || r.exceptionDetails.text };
  return r.result && r.result.value;
};

await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Page.navigate", { url: `http://127.0.0.1:${APP_PORT}/#/book` });
await new Promise((r) => setTimeout(r, 1600));
await send("Page.reload", { ignoreCache: true });
await new Promise((r) => setTimeout(r, 4500));

await ev(`(function(){
  window.__w = async function(id){
    var j = await (await fetch('/api/word/' + id + '?_=' + Date.now(), {cache:'no-store'})).json();
    return j.ok ? j.word : null;
  };
  window.__open = async function(id){
    await window.openEdit(id);
    await new Promise(function(r){ setTimeout(r, 280); });
    return !!document.querySelector('#modalBody button');
  };
  window.__setText = function(sel, val){
    var i = document.querySelector(sel);
    if (!i) return 'noinput';
    i.value = val;
    i.dispatchEvent(new Event('input', { bubbles: true }));
    return i.value;
  };
  window.__clickSave = async function(){
    var b = [].slice.call(document.querySelectorAll('#modalBody button')).filter(function(x){ return x.textContent.trim() === '保存到数据库'; })[0];
    if (!b) return 'nobtn';
    b.click();
    var t0 = Date.now();
    while (Date.now() - t0 < 9000) {
      if (!document.getElementById('modal').classList.contains('open')) return 'ok';
      await new Promise(function(r){ setTimeout(r, 100); });
    }
    var t = document.querySelector('.toast');
    return 'stuck:' + (t ? t.textContent : '');
  };
  // 某一区块第 i 行的删除按钮
  window.__delRow = function(box, i){
    var b = document.querySelector('#' + box + ' .row-box[data-i="' + i + '"] .icon-btn');
    if (!b) return 'nobtn';
    b.click();
    return 'ok';
  };
  window.__rows = function(box){ return document.querySelectorAll('#' + box + ' .row-box').length; };
  return 'ready';
})()`);

const results = [];
let st = "";
function check(name, ok, detail) {
  results.push({ name, ok: !!ok, detail: String(detail == null ? "" : detail) });
  console.log((ok ? "PASS  " : "FAIL  ") + name + (detail != null ? "   [" + detail + "]" : ""));
}

const SUBJ = 461;      // subject：2 义项、有近义/搭配
const WORK = 89;       // work：14 形近
const NET = 825;       // network：work 的形近（组 + 拼写邻居双来源，专门试「删了会不会回来」）
const HOUSEWORK = 2597;

// ---- 1. 近义：删掉一条 → 保存 → 再读不该有它
let w0 = await ev(`window.__w(${SUBJ})`);
let synName = null;
(w0.senses || []).forEach((s) => { if (!synName && (s.synonyms || []).length) synName = s.synonyms[0].syn_word; });
if (synName) {
  await ev(`window.__open(${SUBJ})`);
  const si = await ev(`(function(){
    var rows = [].slice.call(document.querySelectorAll('#synRows .row-box'));
    for (var i = 0; i < rows.length; i++) {
      var inp = rows[i].querySelector('input[data-k="syn_word"]');
      if (inp && inp.value === ${JSON.stringify(synName)}) return i;
    }
    return -1;
  })()`);
  if (si >= 0) await ev(`window.__delRow('synRows', ${si})`);
  await new Promise((r) => setTimeout(r, 250));
  st = await ev(`window.__clickSave()`);
  let w1 = await ev(`window.__w(${SUBJ})`);
  let stillSyn = (w1.senses || []).some((s) => (s.synonyms || []).some((x) => x.syn_word === synName));
  check("删近义保存后真的没有 " + synName, st === "ok" && !stillSyn, "还在=" + stillSyn + " 点击=" + st);
} else {
  check("删近义保存后真的没有", false, "subject 没有近义可删，用例无效");
}

// ---- 2. 搭配：删掉第一条 → 保存 → 不该有它
let wCur = await ev(`window.__w(${SUBJ})`);
let colloPh = ((wCur.collocations || [])[0] || {}).phrase;
if (colloPh) {
  await ev(`window.__open(${SUBJ})`);
  const ci = await ev(`(function(){
    var rows = [].slice.call(document.querySelectorAll('#colloRows .row-box'));
    for (var i = 0; i < rows.length; i++) {
      var inp = rows[i].querySelector('input[data-k="phrase"]');
      if (inp && inp.value === ${JSON.stringify(colloPh)}) return i;
    }
    return -1;
  })()`);
  if (ci >= 0) await ev(`window.__delRow('colloRows', ${ci})`);
  await new Promise((r) => setTimeout(r, 250));
  st = await ev(`window.__clickSave()`);
  let w2 = await ev(`window.__w(${SUBJ})`);
  check("删搭配保存后真的没有 " + colloPh, st === "ok" && !(w2.collocations || []).some((c) => c.phrase === colloPh), "点击=" + st);
}

// ---- 3. 义项：删掉第二条 → 保存 → 义项少一个
let w3 = await ev(`window.__w(${SUBJ})`);
let n3 = w3.senses.length;
if (n3 >= 2) {
  await ev(`window.__open(${SUBJ})`);
  await ev(`window.__delRow('senseRows', ${n3 - 1})`);
  await new Promise((r) => setTimeout(r, 250));
  st = await ev(`window.__clickSave()`);
  let w4 = await ev(`window.__w(${SUBJ})`);
  check("删义项保存后真的少一个", st === "ok" && w4.senses.length === n3 - 1, "义项 " + n3 + " → " + w4.senses.length + " 点击=" + st);
}

// ---- 4. 形近：从 work 删掉 network → 保存 → 两边都不该再有
let ww = await ev(`window.__w(${WORK})`);
let hasNET = (ww.similar || []).some((x) => x.word.toLowerCase() === "network");
if (hasNET) {
  await ev(`window.__open(${WORK})`);
  const si = await ev(`(function(){
    var rows = [].slice.call(document.querySelectorAll('#simRows .row-box'));
    for (var i = 0; i < rows.length; i++) {
      var inp = rows[i].querySelector('input[data-k="word"]');
      if (inp && inp.value.toLowerCase() === 'network') return i;
    }
    return -1;
  })()`);
  if (si >= 0) await ev(`window.__delRow('simRows', ${si})`);
  await new Promise((r) => setTimeout(r, 250));
  let st2 = await ev(`window.__clickSave()`);
  let ww2 = await ev(`window.__w(${WORK})`);
  let nw2 = await ev(`window.__w(${NET})`);
  let goneHere = !(ww2.similar || []).some((x) => x.word.toLowerCase() === "network");
  let goneThere = !(nw2.similar || []).some((x) => x.word.toLowerCase() === "work");
  check("删形近保存后 work 侧没有 network", st2 === "ok" && goneHere, "点击=" + st2);
  check("删形近后 network 侧也没有 work（双向）", goneThere, "还在=" + !goneThere);
}

// ---- 5. 形近：再加回去 → 保存 → 两边都回来
await ev(`window.__open(${WORK})`);
await ev(`(function(){
  var bs = [].slice.call(document.querySelectorAll('#modalBody button')).filter(function(b){ return b.textContent.trim() === '+ 加形近词'; });
  bs[0].click();
})()`);
await new Promise((r) => setTimeout(r, 250));
const lastSim = (await ev(`window.__rows('simRows')`)) - 1;
await ev(`window.__setText('#simRows .row-box[data-i="${lastSim}"] input[data-k="word"]', 'network')`);
st = await ev(`window.__clickSave()`);
let ww3 = await ev(`window.__w(${WORK})`);
let nw3 = await ev(`window.__w(${NET})`);
check("加回形近 work 侧有 network", (ww3.similar || []).some((x) => x.word.toLowerCase() === "network"), "点击=" + st);
check("加回形近 network 侧有 work", (nw3.similar || []).some((x) => x.word.toLowerCase() === "work"), "点击=" + st);

// ---- 6. 等级：清空 → 保存 → 真的空
let wl = await ev(`window.__w(${SUBJ})`);
let lv0 = wl.level || "";
await ev(`window.__open(${SUBJ})`);
await ev(`window.__setText('#modalBody input[data-f="level"]', '')`);
st = await ev(`window.__clickSave()`);
let wl2 = await ev(`window.__w(${SUBJ})`);
check("等级清空保存后真的是空", st === "ok" && !(wl2.level || ""), "原=" + lv0 + " 现=" + JSON.stringify(wl2.level) + " 点击=" + st);
await ev(`window.__open(${SUBJ})`);
await ev(`window.__setText('#modalBody input[data-f="level"]', '考研')`);
st = await ev(`window.__clickSave()`);
let wl3 = await ev(`window.__w(${SUBJ})`);
check("等级填回去保存后是考研", st === "ok" && wl3.level === "考研", "现=" + JSON.stringify(wl3.level));

// ---- 7. 音标：改 → 保存 → 生效
await ev(`window.__open(${SUBJ})`);
await ev(`window.__setText('#modalBody input[data-f="phonetic"]', '/ˈsʌbdʒɪkt/')`);
st = await ev(`window.__clickSave()`);
let wp = await ev(`window.__w(${SUBJ})`);
check("音标改完落库", st === "ok" && wp.phonetic === "/ˈsʌbdʒɪkt/", wp.phonetic);

// ---- 8. 话题：全部取消 → 保存 → 不再挂话题
let wt = await ev(`window.__w(${SUBJ})`);
let hadTheme = !!(wt.theme && wt.theme.name);
if (hadTheme) {
  await ev(`window.__open(${SUBJ})`);
  await ev(`(function(){
    var on = [].slice.call(document.querySelectorAll('#topicPick .tp-chip.on, #topicPick .tp-chip.selected'));
    on.forEach(function(b){ b.click(); });
    return on.length;
  })()`);
  await new Promise((r) => setTimeout(r, 250));
  st = await ev(`window.__clickSave()`);
  let wt2 = await ev(`window.__w(${SUBJ})`);
  check("话题全部取消保存后不挂话题", st === "ok" && !(wt2.theme && wt2.theme.name), "原=" + (wt.theme && wt.theme.name) + " 现=" + (wt2.theme && wt2.theme.name) + " 点击=" + st);
}

const bad = results.filter((r) => !r.ok);
console.log("\n共 " + results.length + " 项，失败 " + bad.length);
fs.writeFileSync(OUT, JSON.stringify(results, null, 1), "utf8");
ws.close();