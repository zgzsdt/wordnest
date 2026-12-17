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
  if (r.exceptionDetails) return "EXC " + JSON.stringify(r.exceptionDetails.text);
  return r.result && r.result.value;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const shot = async (name) => {
  const s = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false });
  if (s && s.data) fs.writeFileSync("screenshots/" + name, Buffer.from(s.data, "base64"));
};

await send("Page.navigate", { url: `http://127.0.0.1:${APP_PORT}/?t=${Date.now()}#/syn` });
await sleep(3500);
console.log("总条数文案：", await ev(`(document.getElementById('synSum')||{}).textContent`));

for (const kw of ["增加", "加强"]) {
  await ev(`(function(){
    var i=document.getElementById('synFilter');
    i.value='${kw}';
    i.dispatchEvent(new Event('input',{bubbles:true}));
    return 'ok';
  })()`);
  await sleep(700);
  const info = await ev(`(function(){
    var cs=[].slice.call(document.querySelectorAll('.syn-cat')).map(function(c){
      var h=c.querySelector('.syn-cat-h b');
      var terms=[].slice.call(c.querySelectorAll('.syn-term')).map(function(t){return t.textContent;});
      return {cat:h?h.textContent:'', n:terms.length, terms:terms};
    });
    return JSON.stringify(cs);
  })()`);
  console.log(kw + " →", info);
  await ev(`(function(){var c=document.querySelector('.syn-cat'); if(c) c.scrollIntoView({block:'center'}); return 1;})()`);
  await sleep(400);
  await shot(kw === "增加" ? "_syn-add.png" : "_syn-strengthen.png");
}
process.exit(0);