// 逐个词查 /api/word/<id>，确认镜像伙伴真的出现在 similar 里（双向）
const PORT = process.env.CDP_PORT || "9336";
const j = async (u) => (await fetch(u)).json();
const targets = await j(`http://127.0.0.1:${PORT}/json/list`);
const t = targets.find((x) => x.type === "page");
const ws = new WebSocket(t.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const w = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && w.has(m.id)) { w.get(m.id)(m); w.delete(m.id); } };
const send = (method, params) => { const i = ++id; ws.send(JSON.stringify({ id: i, method, params: params || {} })); return new Promise((r) => w.set(i, r)); };

const EXPR = `(async()=>{
  const pairs=[["are","era"],["dog","god"],["net","ten"],["pan","nap"],["pat","tap","tape"],["saw","war"],
    ["bats","stab"],["deer","reed"],["doom","mood"],["edit","tide"],["evil","live"],["flow","wolf"],
    ["loop","pool"],["part","trap"],["pets","step"],["lie","rail"],["spot","sport","stop"],["drawer","reward"]];
  const idx=await (await fetch('/api/index')).json().catch(()=>null);
  const out=[];
  for(const p of pairs){
    for(const a of p){
      const r=await (await fetch('/api/word/by?w='+encodeURIComponent(a))).json().catch(()=>null);
      out.push(a);
    }
  }
  return out;
})()`;

// 先用搜索接口拿 id，再查详情
const EXPR2 = `(async()=>{
  const pairs=[["are","era"],["dog","god"],["net","ten"],["pan","nap"],["pat","tap","tape"],["saw","war"],
    ["bats","stab"],["deer","reed"],["doom","mood"],["edit","tide"],["evil","live"],["flow","wolf"],
    ["loop","pool"],["part","trap"],["pets","step"],["lie","rail"],["spot","sport","stop"],["drawer","reward"]];
  const bad=[], miss=[];
  for(const p of pairs){
    const res={};
    for(const w of p){
      const s=await (await fetch('/api/search?q='+encodeURIComponent(w)+'&limit=3')).json().catch(()=>null);
      const hit=(s&&s.items||[]).find(x=>String(x.word).toLowerCase()===w);
      if(!hit){ miss.push(w); continue; }
      const d=await (await fetch('/api/word/'+hit.id)).json();
      res[w]=(d.word.similar||[]).map(x=>String(x.word).toLowerCase());
    }
    for(const w of p){
      if(!res[w]) continue;
      const mates=p.filter(x=>x!==w);
      for(const m of mates){
        if(res[w].indexOf(m.toLowerCase())<0) bad.push(w+' 看不见 '+m);
      }
    }
  }
  return {bad, miss};
})()`;

const r = await send("Runtime.evaluate", { expression: EXPR2, awaitPromise: true, returnByValue: true });
console.log(JSON.stringify(r.result?.result?.value ?? r.result?.exceptionDetails, null, 1));
ws.close();