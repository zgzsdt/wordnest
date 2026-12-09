# -*- coding: utf-8 -*-
"""生成形近/重叠自测页：iframe 里逐个切 #/atlas/<word>，用 getBBox 判真实重叠。

用后删除 static/__overlap_test.html。
"""
import json
import os
import random
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, "words.db")
DUMP = r"C:\Users\27916\edgetest\atlas_dump.json"
OUT = os.path.join(ROOT, "static", "__overlap_test.html")

TEMPLATE = """<!doctype html>
<meta charset="utf-8">
<title>overlap check</title>
<style>#out{font:12px monospace;white-space:pre-wrap}</style>
<div id="out">RUNNING</div>
<iframe id="f" style="width:1440px;height:960px;border:0"></iframe>
<script>
(function () {
  var WORDS = __WORDS__;
  var out = document.getElementById("out"), f = document.getElementById("f");
  var idx = 0, lines = [], fails = 0, t0 = Date.now();
  f.src = "/#/atlas/abroad";

  function rectOf(el, gx, gy) {
    var b = el.getBBox();
    return { x: gx + b.x, y: gy + b.y, w: b.width, h: b.height };
  }
  function hitRect(a, b) {
    return a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  }
  function rectCircle(r, cx, cy, cr) {
    var nx = Math.max(Math.min(cx, r.x + r.w), r.x);
    var ny = Math.max(Math.min(cy, r.y + r.h), r.y);
    return Math.sqrt((nx - cx) * (nx - cx) + (ny - cy) * (ny - cy)) < cr;
  }
  function check(d) {
    var items = [];
    d.querySelectorAll(".tg-node").forEach(function (g) {
      var m = /translate\\(([-\\d.]+)[ ,]+([-\\d.]+)\\)/.exec(g.getAttribute("transform") || "");
      if (!m) return;
      var gx = +m[1], gy = +m[2];
      var circles = g.querySelectorAll("circle:not(.tg-halo)");
      var c = circles[circles.length - 1];
      if (!c) return;
      var t = g.querySelector("text");
      items.push({
        cls: g.getAttribute("class").replace("tg-node", "").trim(),
        text: t ? t.textContent : "",
        cx: gx, cy: gy, r: parseFloat(c.getAttribute("r")) || 10,
        box: t ? rectOf(t, gx, gy) : null
      });
    });
    var bad = [];
    for (var i = 0; i < items.length; i++) {
      for (var j = i + 1; j < items.length; j++) {
        var a = items[i], b = items[j];
        if (a.cls === "center" && /sense|syn|replace|category/.test(b.cls)) continue;
        if (b.cls === "center" && /sense|syn|replace|category/.test(a.cls)) continue;
        var dx = a.cx - b.cx, dy = a.cy - b.cy;
        var dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < a.r + b.r + 4) { bad.push([a, b, "圆", dist]); continue; }
        if (a.box && b.box && hitRect(a.box, b.box)) { bad.push([a, b, "字", dist]); continue; }
        if (a.box && rectCircle(a.box, b.cx, b.cy, b.r)) { bad.push([a, b, "字圆", dist]); continue; }
        if (b.box && rectCircle(b.box, a.cx, a.cy, a.r)) { bad.push([a, b, "字圆", dist]); continue; }
      }
    }
    return bad;
  }
  function next() {
    if (idx >= WORDS.length) return finish();
    var w = WORDS[idx++];
    f.contentWindow.location.hash = "#/atlas/" + w;
    var tries = 0;
    (function wait() {
      var d = f.contentDocument;
      var hud = d && d.getElementById("atlasHud");
      var ok = hud && hud.textContent.toUpperCase().indexOf(w.toUpperCase()) >= 0 &&
               d.querySelectorAll(".tg-node").length >= 2;
      if (!ok && tries < 80) { tries++; return setTimeout(wait, 100); }
      try {
        var bad = check(d);
        if (bad.length) {
          fails++;
          var det = bad.slice(0, 3).map(function (x) {
            return x[0].text + "(" + x[0].cls + ")×" + x[1].text + "(" + x[1].cls + ") " + x[2] + " " + x[3].toFixed(1);
          }).join("; ");
          lines.push("FAIL " + w + " [" + bad.length + "] " + det);
        } else {
          lines.push("ok   " + w);
        }
      } catch (e) { lines.push("ERR  " + w + " " + e.message); }
      setTimeout(next, 60);
    })();
  }
  setTimeout(next, 900);
  function finish() {
    var head = "总词数 " + WORDS.length + " · 有重叠 " + fails + " · 耗时 " + ((Date.now() - t0) / 1000).toFixed(1) + "s";
    out.textContent = head + "\\n" + lines.join("\\n");
  }
})();
</script>
"""


def main():
    dump = json.load(open(DUMP, encoding="utf-8"))
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    senses = {r["word"].lower(): r["c"] for r in con.execute(
        "SELECT w.word AS word, COUNT(s.id) AS c FROM words w "
        "LEFT JOIN word_senses s ON s.word_id=w.id GROUP BY w.id")}
    collos = {r["word"].lower(): r["c"] for r in con.execute(
        "SELECT w.word AS word, COUNT(c.id) AS c FROM words w "
        "LEFT JOIN word_collocations c ON c.word_id=w.id GROUP BY w.id")}

    rows = []
    for v in dump.values():
        w = v.get("word")
        if not w:
            continue
        rows.append((w.lower(), len(v.get("similar") or []), senses.get(w.lower(), 0),
                     collos.get(w.lower(), 0)))

    random.seed(20261208)
    picked = []
    def take(pool, n):
        random.shuffle(pool)
        for x in pool[:n]:
            if x[0] not in picked:
                picked.append(x[0])

    eight = [r for r in rows if r[1] >= 8]
    seven = [r for r in rows if r[1] == 7]
    many_senses = sorted(rows, key=lambda r: -r[2])
    many_collos = sorted(rows, key=lambda r: -r[3])
    take(eight, 70)
    take(seven, 50)
    take(many_senses[:120], 30)
    take(many_collos[:120], 30)
    take(rows, 40)
    fixed = ["abroad", "broad", "board", "bored", "road", "form", "from",
             "quiet", "quite", "school", "steep", "shake", "year", "day", "important"]
    words = fixed + [w for w in picked if w not in fixed]

    with open(OUT, "w", encoding="utf-8") as f:
        f.write(TEMPLATE.replace("__WORDS__", json.dumps(words, ensure_ascii=False)))
    print(f"生成 {OUT}，{len(words)} 个词")


if __name__ == "__main__":
    main()