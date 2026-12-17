// 复现阅读替换新建保存：打开弹窗 → 填值 → 点保存 → 检查弹窗关闭与列表出现
import { writeFileSync } from "node:fs";

const PORT = process.env.CDP_PORT || "9336";
const targets = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json();
let t = targets.find((x) => x.type === "page");
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((res) => (ws.onopen = res));
let id = 0;
const waiters = new Map();
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && waiters.has(m.id)) { waiters.get(m.id)(m); waiters.delete(m.id); }
};
function send(method, params) {
  const mid = ++id;
  ws.send(JSON.stringify({ id: mid, method, params: params || {} }));
  return new Promise((res) => waiters.set(mid, res));
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

await send("Page.enable");
await send("Runtime.enable");
await send("Page.navigate", { url: `http://127.0.0.1:5001/?t=${Date.now()}#/syn` });
await sleep(2600);

const fill = `(function(){
  function set(sf, val){
    var i=document.querySelector('[data-sf="'+sf+'"]');
    if(!i) return sf+' missing';
    i.value=val;
    i.dispatchEvent(new Event('input',{bubbles:true}));
    i.dispatchEvent(new Event('change',{bubbles:true}));
    return sf+'='+val;
  }
  window.openSyn(null, []);
  return [set('cat','复现义项'),set('term','repro phrase'),set('zh','复现释义')].join(' | ');
})()`;
let r = await send("Runtime.evaluate", { expression: fill, returnByValue: true, awaitPromise: true });
console.log("填值:", r.result?.result?.value);

// 点保存按钮（onclick=saveSyn）
const click = `(function(){
  var btn=[...document.querySelectorAll('.modal-actions button')].find(b=>b.textContent.trim()==='保存');
  if(!btn) return 'no save btn';
  btn.click();
  return 'clicked';
})()`;
r = await send("Runtime.evaluate", { expression: click, returnByValue: true, awaitPromise: true });
console.log("点击:", r.result?.result?.value);
await sleep(1500);

const check = `(function(){
  var modal=document.getElementById('modal');
  var body=document.getElementById('synBody');
  var txt=body?body.innerText:'';
  var has=txt.indexOf('复现义项')>=0;
  var sum=document.getElementById('synSum');
  return JSON.stringify({modalOpen:modal?modal.classList.contains('open'):null, listHas:has, sum:sum?sum.textContent:''});
})()`;
r = await send("Runtime.evaluate", { expression: check, returnByValue: true, awaitPromise: true });
console.log("检查:", r.result?.result?.value);

writeFileSync("screenshots/_repro-syn.png", Buffer.from(
  (await send("Page.captureScreenshot", { format: "png" })).result.data, "base64"));
ws.close();
