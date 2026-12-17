// 保存按钮体检：打开编辑弹窗 → 一个字都不改 → 点「保存到数据库」→ 比对保存前后
//
// 目的：用户反馈「点了更改但没改过来」。这里不猜，直接拿真按钮跑：
// 保存前抓一份快照，点完按钮再抓一份，任何字段变了都记一笔。
// 跑在副本库上（WORDS_DB 指向 %TEMP%\wnsand\words.db 的 5002 实例），不动真库。
//
// 用法：
//   $env:CDP_PORT='9334'; $env:PORT='5002'; node tools\edit_save_audit.mjs
//   $env:OUT='screenshots\save-audit.json'
import fs from "node:fs";

const CDP_PORT = process.env.CDP_PORT || "9333";
const APP_PORT = process.env.PORT || "5001";
const OUT = process.env.OUT || "screenshots/save-audit.json";
const LIMIT = +(process.env.LIMIT || 0);

const SAMPLE_FILE = process.env.SAMPLE_FILE || "tools/_save_audit_words.json";
const words = JSON.parse(fs.readFileSync(SAMPLE_FILE, "utf8"));
const sample = LIMIT ? words.slice(0, LIMIT) : words;

async function getWs() {
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${CDP_PORT}/json/list`);
      const list = await r.json();
      const page = list.find((t) => t.type === "page" && t.webSocketDebuggerUrl);
      if (page) return page.webSocketDebuggerUrl;
    } catch (e) { /* devtools 还没起来 */ }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error("devtools not ready");
}

const ws = new WebSocket(await getWs());
let seq = 0;
const pending = new Map();
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) {
    const { resolve } = pending.get(m.id);
    pending.delete(m.id);
    resolve(m.result);
  }
});
await new Promise((res) => ws.addEventListener("open", res, { once: true }));
const send = (method, params = {}) =>
  new Promise((res) => { const id = ++seq; pending.set(id, { resolve: res }); ws.send(JSON.stringify({ id, method, params })); });
const ev = async (expr) => {
  const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) {
    const d = r.exceptionDetails;
    return "JS_ERR: " + (d.exception && (d.exception.description || d.exception.value) || d.text);
  }
  return r.result && r.result.value;
};

await send("Network.enable");
await send("Network.setCacheDisabled", { cacheDisabled: true });
await send("Page.navigate", { url: `http://127.0.0.1:${APP_PORT}/#/book` });
await new Promise((r) => setTimeout(r, 1500));
// 只改 hash 的 Page.navigate 不会重新跑 JS（会量到旧代码），必须强制 reload
await send("Page.reload", { ignoreCache: true });
await new Promise((r) => setTimeout(r, 4500));

// 页面里注入：快照 + 真点按钮
await ev(`(function(){
  window.__snap = async function(id){
    var j = await (await fetch('/api/word/' + id, {cache:'no-store'})).json();
    if (!j.ok) return {err:'404'};
    var w = j.word, sid2no = {};
    (w.senses||[]).forEach(function(s){ sid2no[s.id] = s.sense_no; });
    var themes = ((w.theme && (w.theme.names || String(w.theme.name||'').split(','))) || []).filter(Boolean).map(String).sort();
    var syn = [], collos = [];
    (w.senses||[]).forEach(function(s){
      (s.synonyms||[]).forEach(function(x){
        syn.push([sid2no[s.id], x.syn_word, x.syn_meaning||'', x.meaning||'', x.kind||'']);
      });
    });
    (w.orphan_synonyms||[]).forEach(function(x){
      syn.push([null, x.syn_word, x.syn_meaning||'', x.meaning||'', x.kind||'']);
    });
    syn.sort();
    (w.collocations||[]).forEach(function(c){
      collos.push([c.sense_id ? sid2no[c.sense_id] : null, c.phrase, c.meaning||'', c.example||'', c.example_zh||'']);
    });
    collos.sort();
    return {
      word: w.word, phonetic: w.phonetic||'', pos: w.pos||'', meaning: w.meaning||'',
      example: w.example||'', example_zh: w.example_zh||'', level: w.level||'',
      themes: themes,
      senses: (w.senses||[]).map(function(s){ return [s.sense_no, s.pos||'', s.meaning||'', s.example||'', s.example_zh||'']; }),
      syn: syn, collos: collos,
      simGroup: (w.similar_group_ids||[]).slice().sort(),
      simManual: (w.similar||[]).filter(function(x){ return x.group_id > 0; }).map(function(x){ return x.word; }).sort()
    };
  };
  window.__clickSave = async function(id){
    await window.openEdit(id);
    var t0 = Date.now();
    while (Date.now() - t0 < 4000) {
      var b = [].slice.call(document.querySelectorAll('#modalBody button')).filter(function(x){ return x.textContent.trim() === '保存到数据库'; })[0];
      if (b) break;
      await new Promise(function(r){ setTimeout(r, 80); });
    }
    var btn = [].slice.call(document.querySelectorAll('#modalBody button')).filter(function(x){ return x.textContent.trim() === '保存到数据库'; })[0];
    if (!btn) return 'nobtn';
    btn.click();
    var t1 = Date.now();
    while (Date.now() - t1 < 9000) {
      if (!document.getElementById('modal').classList.contains('open')) return 'ok';
      await new Promise(function(r){ setTimeout(r, 100); });
    }
    var t = document.querySelector('.toast');
    return 'stuck:' + (t ? t.textContent : '');
  };
  return 'ready';
})()`);

const FIELD_CN = {
  word: "单词拼写", phonetic: "音标", pos: "词性/语义类别", meaning: "核心释义",
  example: "例句", example_zh: "例句翻译", level: "等级", themes: "话题分类",
  senses: "义项", syn: "近义（含义项归属/类型）", collos: "搭配（含义项归属/译文）",
  simGroup: "形近组归属", simManual: "形近组成员"
};

const report = [];
let done = 0;
for (const item of sample) {
  const before = await ev(`window.__snap(${item.id})`);
  if (typeof before === "string") { report.push({ id: item.id, word: item.word, tag: item.tag, error: before }); continue; }
  const click = await ev(`window.__clickSave(${item.id})`);
  await new Promise((r) => setTimeout(r, 250));
  const after = await ev(`window.__snap(${item.id})`);
  if (typeof after === "string") { report.push({ id: item.id, word: item.word, tag: item.tag, error: after, click }); continue; }
  const diffs = [];
  for (const k of Object.keys(FIELD_CN)) {
    const a = JSON.stringify(before[k]);
    const b = JSON.stringify(after[k]);
    if (a !== b) {
      diffs.push({
        field: k, label: FIELD_CN[k],
        before: (typeof before[k] === "string") ? before[k] : before[k].length,
        after: (typeof after[k] === "string") ? after[k] : after[k].length,
        beforeSample: a.length > 260 ? a.slice(0, 260) + "…" : a,
        afterSample: b.length > 260 ? b.slice(0, 260) + "…" : b
      });
    }
  }
  if (click !== "ok" || diffs.length) {
    report.push({ id: item.id, word: item.word, tag: item.tag, click, diffs });
  }
  done += 1;
  if (done % 20 === 0) console.log("progress", done, "/", sample.length);
}

fs.writeFileSync(OUT, JSON.stringify(report, null, 1), "utf8");

// 按字段汇总
const byField = {};
for (const r of report) {
  for (const d of r.diffs || []) {
    byField[d.field] = byField[d.field] || { label: d.label, words: [], sample: d };
    byField[d.field].words.push(r.word);
  }
}
console.log("检查", sample.length, "个词，有问题", report.length);
for (const k of Object.keys(byField)) {
  console.log(" ·", byField[k].label, byField[k].words.length, "个词，例如", byField[k].words.slice(0, 6).join(", "));
}
const stuck = report.filter((r) => r.click && r.click !== "ok");
if (stuck.length) console.log("按钮点了没反应/报错：", stuck.length, stuck.slice(0, 5).map((x) => x.word + "→" + x.click).join(" | "));
ws.close();