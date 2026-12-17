// 「改一处 → 点保存 → 复查」的端到端体检：专门验证按钮点下去真的改得动
//
// 跑在副本库（5002）上，因为里面会删义项、改搭配归属，属于破坏性操作。
// 覆盖的正是用户遇到的那类问题：选「不指定」被改回①、删义项后归属错位、
// 搭配译文改不了、近义下拉给出做不到的选项。
//
// 用法：$env:CDP_PORT='9334'; $env:PORT='5002'; node tools\edit_change_audit.mjs
import fs from "node:fs";

const CDP_PORT = process.env.CDP_PORT || "9333";
const APP_PORT = process.env.PORT || "5001";
const OUT = process.env.OUT || "screenshots/save-change-audit.json";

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
await new Promise((r) => setTimeout(r, 1500));
await send("Page.reload", { ignoreCache: true });
await new Promise((r) => setTimeout(r, 4500));

// 页面里的操作封装
await ev(`(function(){
  window.__w = async function(id){
    var j = await (await fetch('/api/word/' + id, {cache:'no-store'})).json();
    return j.ok ? j.word : null;
  };
  window.__open = async function(id){
    await window.openEdit(id);
    await new Promise(function(r){ setTimeout(r, 260); });
    return !!document.querySelector('#modalBody button');
  };
  window.__setSel = function(sel, val){
    var s = document.querySelector(sel);
    if (!s) return 'nosel';
    s.value = val;
    s.dispatchEvent(new Event('change', { bubbles: true }));
    return s.value;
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
  window.__clickIn = function(sel){
    var b = document.querySelector(sel);
    if (!b) return 'nobtn';
    b.click();
    return 'ok';
  };
  window.__synOpts = function(){
    var s = document.querySelector('#synRows select.sel-sense');
    return s ? [].slice.call(s.options).map(function(o){ return o.value + '|' + o.textContent; }) : [];
  };
  window.__colloOpts = function(){
    var s = document.querySelector('#colloRows select.sel-sense');
    return s ? [].slice.call(s.options).map(function(o){ return o.value + '|' + o.textContent; }) : [];
  };
  return 'ready';
})()`);

const results = [];
function check(name, ok, detail) {
  results.push({ name, ok: !!ok, detail });
  console.log((ok ? "PASS  " : "FAIL  ") + name + (detail ? "   [" + detail + "]" : ""));
}

const SUBJ = 461;   // subject：2 义项，be subject to 挂在②
const THRU = 141;   // through：2 义项，working through 已是不指定

// ---- 1. 搭配选「不指定」→ 存成 NULL
await ev(`window.__open(${SUBJ})`);
let opts = await ev(`window.__colloOpts()`);
check("搭配下拉里有「不指定」", Array.isArray(opts) && opts[0] && opts[0].indexOf("不指定") >= 0, JSON.stringify(opts && opts[0]));
await ev(`window.__setSel('#colloRows .row-box[data-i="0"] select.sel-sense', '')`);
let st = await ev(`window.__clickSave()`);
let w = await ev(`window.__w(${SUBJ})`);
let c0 = w && w.collocations && w.collocations[0];
check("搭配改成不指定后落库为 NULL", st === "ok" && c0 && c0.sense_id === null, "sense_id=" + (c0 && c0.sense_id) + " click=" + st);

// ---- 2. 再挂回义项②
await ev(`window.__open(${SUBJ})`);
await ev(`window.__setSel('#colloRows .row-box[data-i="0"] select.sel-sense', '2')`);
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${SUBJ})`);
let sid2 = w && w.senses && w.senses[1] && w.senses[1].id;
c0 = w && w.collocations && w.collocations[0];
check("搭配挂回义项②", st === "ok" && c0 && c0.sense_id === sid2, "sense_id=" + (c0 && c0.sense_id) + " 期望=" + sid2);

// ---- 3. 搭配译文能改（以前弹窗里没有这个框，保存就清空）
await ev(`window.__open(${SUBJ})`);
let hasZh = await ev(`!!document.querySelector('#colloRows .row-box[data-i="0"] input[data-k="example_zh"]')`);
check("搭配行有例句翻译输入框", hasZh === true, String(hasZh));
await ev(`window.__setText('#colloRows .row-box[data-i="0"] input[data-k="example_zh"]', '体检译文ABC')`);
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${SUBJ})`);
check("搭配译文改完落库", st === "ok" && w.collocations[0].example_zh === "体检译文ABC", w.collocations[0].example_zh);

// ---- 4. 近义下拉里不该有「不指定」（有就是给了做不到的选项）
await ev(`window.__open(${SUBJ})`);
let sOpts = await ev(`window.__synOpts()`);
check("近义下拉没有「不指定」", Array.isArray(sOpts) && sOpts.every((o) => o.indexOf("不指定") < 0), JSON.stringify(sOpts));

// ---- 5. 删掉义项①，挂在②上的搭配要跟着挪到新①（不能掉成不指定）
await ev(`window.__open(${SUBJ})`);
await ev(`window.__clickIn('#senseRows .row-box[data-i="0"] .icon-btn')`);
await new Promise((r) => setTimeout(r, 300));
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${SUBJ})`);
let ns = w.senses.length;
let c1 = w.collocations[0];
check("删义项①后搭配挪到新①", st === "ok" && ns === 1 && c1 && c1.sense_id === w.senses[0].id, "义项数=" + ns + " 搭配 sense_id=" + (c1 && c1.sense_id) + " 新①=" + (w.senses[0] && w.senses[0].id));

// ---- 6. 改单词级释义 + 例句，落库
await ev(`window.__open(${THRU})`);
await ev(`window.__setText('#modalBody input[data-f="example"]', 'We worked through the night.')`);
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${THRU})`);
check("单词例句改完落库", st === "ok" && w.example === "We worked through the night.", w.example);

// ---- 7. 不改任何东西点保存，数据一个字都不能变
await ev(`window.__open(${THRU})`);
const before = await ev(`window.__w(${THRU})`);
await ev(`window.__clickSave()`);
const after = await ev(`window.__w(${THRU})`);
const pick = (x) => JSON.stringify([x.phonetic, x.pos, x.meaning, x.example, x.example_zh, x.level,
  (x.senses || []).map((s) => [s.sense_no, s.pos, s.meaning, s.example, s.example_zh]),
  (x.collocations || []).map((c) => [c.sense_id, c.phrase, c.meaning, c.example, c.example_zh])]);
check("原样保存不改动任何字段", pick(before) === pick(after), pick(before) === pick(after) ? "" : pick(after).slice(0, 160));

// ---- 8. 点「+ 加搭配」填一条 → 保存 → 图上要能多出来
await ev(`window.__open(${THRU})`);
await ev(`window.__clickIn('#colloRows')`);
await ev(`(function(){
  var bs = [].slice.call(document.querySelectorAll('#modalBody button')).filter(function(b){ return b.textContent.trim() === '+ 加搭配'; });
  bs[0].click();
})()`);
await new Promise((r) => setTimeout(r, 300));
const nRow = await ev(`document.querySelectorAll('#colloRows .row-box').length`);
await ev(`window.__setText('#colloRows .row-box[data-i="' + (${nRow} - 1) + '"] input[data-k="phrase"]', 'audit test phrase')`);
await ev(`window.__setText('#colloRows .row-box[data-i="' + (${nRow} - 1) + '"] input[data-k="meaning"]', '体检短语')`);
await ev(`window.__setSel('#colloRows .row-box[data-i="' + (${nRow} - 1) + '"] select.sel-sense', '')`);
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${THRU})`);
const added = (w.collocations || []).filter((c) => c.phrase === "audit test phrase")[0];
check("新增搭配保存后出现（且是不指定）", st === "ok" && added && added.sense_id === null,
  "命中=" + !!added + " sense_id=" + (added && added.sense_id) + " 点击=" + st);

// ---- 9. 把这条删掉 → 保存 → 库里也没有了
await ev(`window.__open(${THRU})`);
const idx = await ev(`(function(){
  var rows = [].slice.call(document.querySelectorAll('#colloRows .row-box'));
  for (var i = 0; i < rows.length; i++) {
    var inp = rows[i].querySelector('input[data-k="phrase"]');
    if (inp && inp.value === 'audit test phrase') return i;
  }
  return -1;
})()`);
if (idx >= 0) await ev(`window.__clickIn('#colloRows .row-box[data-i="' + ${idx} + '"] .icon-btn')`);
await new Promise((r) => setTimeout(r, 250));
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${THRU})`);
check("删掉搭配保存后真的消失", st === "ok" && !(w.collocations || []).some((c) => c.phrase === "audit test phrase"),
  "还剩 " + (w.collocations || []).length + " 条");

// ---- 10. 加一个义项 → 保存 → 义项数 +1，且原搭配还挂在原义项上
await ev(`window.__open(${THRU})`);
const ns0 = await ev(`document.querySelectorAll('#senseRows .row-box').length`);
await ev(`(function(){
  var bs = [].slice.call(document.querySelectorAll('#modalBody button')).filter(function(b){ return b.textContent.trim() === '+ 加义项'; });
  bs[0].click();
})()`);
await new Promise((r) => setTimeout(r, 250));
await ev(`window.__setText('#senseRows .row-box[data-i="' + ${ns0} + '"] input[data-k="meaning"]', '体检新义项')`);
st = await ev(`window.__clickSave()`);
w = await ev(`window.__w(${THRU})`);
const newSense = (w.senses || []).filter((s) => s.meaning === "体检新义项")[0];
const colloOnS1 = (w.collocations || []).every((c) => !c.sense_id || c.sense_id === w.senses[0].id);
check("新增义项落库且原搭配没被挪走", st === "ok" && newSense && (w.senses || []).length === ns0 + 1 && colloOnS1,
  "义项数=" + (w.senses || []).length + " 新义项=" + !!newSense);

const bad = results.filter((r) => !r.ok);
console.log("\n共 " + results.length + " 项，失败 " + bad.length);
fs.writeFileSync(OUT, JSON.stringify(results, null, 1), "utf8");
ws.close();