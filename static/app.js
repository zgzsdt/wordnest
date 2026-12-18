/* =====================================================================
   词巢 WordNest · 前端逻辑（原生 JS，无框架）
   约定：所有数据都走后端 REST 接口，前端不保留"假数据"；
        页面只做渲染与交互，统计、关联、分页全部由服务端算。
   ===================================================================== */
(function () {
  "use strict";

  var page = document.getElementById("page");
  var drawer = document.getElementById("drawer");
  var drawerBody = document.getElementById("drawerBody");
  var scrim = document.getElementById("scrim");
  var toastEl = document.getElementById("toast");

  var S = {
    overview: null,
    book: { page: 1, letter: "all", q: "", sort: "alpha", size: 20, total: 0, pages: 1, scope: "all",
          done: false, loading: false, token: 0, obs: null },
    affixes: null,
    affixTab: "prefix",
    affixId: null,
    edit: null,
    editId: null,
    topicOptions: null,
    themeForm: null,
    themeCur: null,
    cur: null,
    lat: []
  };

  /* ------------------------------ 基础工具 ------------------------------ */
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function fmt(n) { return (n == null ? 0 : n).toLocaleString("en-US"); }
  function cut(s, n) { s = s || ""; return s.length > n ? s.slice(0, n) + "…" : s; }
  // 词性字段里混着"语义类别"（如 通用形容词(性质状态类词)），只保留真正的词性
  function shortPos(p) {
    if (!p) return "";
    p = String(p).replace(/[（(][^)）]*[)）]/g, "").trim();
    // 只有英文词性缩写（v./n./adj./adv.…）才展示，中文语义类别一律不展示
    if (!/^[A-Za-z][A-Za-z.&/\s-]{0,9}$/.test(p)) return "";
    return p;
  }
  function pad(n) { return n < 10 ? "0" + n : "" + n; }

  var toastTimer = null;
  function toast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove("show"); }, 2000);
  }

  function debounce(fn, wait) {
    var t = null;
    return function () {
      var args = arguments, self = this;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(self, args); }, wait);
    };
  }

  // 兜底：漏写 catch 的 Promise 也弹提示，而不是只把错误留在控制台（401 已跳登录，不重复提示）
  window.addEventListener("unhandledrejection", function (e) {
    var msg = (e.reason && e.reason.message) || "操作失败";
    if (msg === "未登录") return;
    toast(msg);
    e.preventDefault();
  });

  async function api(path, opts) {
    var o = Object.assign({ headers: { "Content-Type": "application/json",
                                     "X-Requested-With": "XMLHttpRequest" } }, opts || {});
    var t0 = performance.now(), r;
    try {
      r = await fetch(path, o);
    } catch (e) {
      throw new Error("网络异常，请确认后端服务在运行");
    }
    var dt = performance.now() - t0;
    S.lat.push(dt);
    if (S.lat.length > 12) S.lat.shift();
    var avg = S.lat.reduce(function (a, b) { return a + b; }, 0) / S.lat.length;
    var el = document.getElementById("latency");
    if (el) el.textContent = Math.round(avg) + " ms";
    if (r.status === 401) { location.href = "/login"; throw new Error("未登录"); }
    var j = null;
    try { j = await r.json(); } catch (e) { throw new Error("返回数据格式异常"); }
    if (!j.ok) throw new Error(j.msg || "操作失败");
    return j;
  }

  function updateTop() {
    if (!S.overview || !S.overview.user) return;
    document.getElementById("topToday").textContent = S.overview.user.today;
    document.getElementById("topStreak").textContent = S.overview.user.streak;
  }

  function setTitle(title, sub) {
    document.getElementById("pageTitle").textContent = title;
    document.getElementById("pageSub").textContent = sub || "";
  }

  function setActive(name) {
    document.querySelectorAll("#nav a").forEach(function (a) {
      a.classList.toggle("active", a.dataset.nav === name);
    });
  }

  /* ------------------------------ 路由 ------------------------------ */
  var TITLES = {
    home: ["学习概览", "词库规模、关联关系与今日进度"],
    book: ["单词本", "A-Z 索引 · 搜索 · 增删改，全部写入数据库"],
    affix: ["词根词缀", "前缀 / 词根 / 后缀，点开看同根词"],
    similar: ["形近词", "按拼写相近分组，也可现算任意单词"],
    contain: ["词形拆解", "一个词里包着另一个词，摊开看是拼出来的还是字母凑的"],
    atlas: ["词群图", "中心词 → 义项 → 近义 / 搭配，按关系类型着色"],
    themes: ["话题网络", "按文章题材给词分类，同题材的词互相串联"],
    theme: ["话题词群", "某个话题下的全部词，点词进它自己的词群图"],
    mall: ["词书商城", "词书展示页"],
    word: ["单词详情", "义项 · 近义 · 搭配 · 词根 · 形近 · 词典释义"],
    edit: ["编辑单词", "主表 + 义项 + 近义 + 搭配，一次提交整体落库"],
    writing: ["作文句式", "开篇、递进、转折、收尾、书信套语与高频词块，写作时直接取用"],
    syn: ["阅读替换", "按中文义项归拢的同义说法，阅读题里的 paraphrase 对照表"]
  };

  function route() {
    var raw = location.hash.replace(/^#\/?/, "") || "home";
    var qIndex = raw.indexOf("?");
    var path = qIndex >= 0 ? raw.slice(0, qIndex) : raw;
    var qs = qIndex >= 0 ? raw.slice(qIndex + 1) : "";
    var parts = path.split("/");
    var name = parts[0] || "home";
    var arg = parts[1] ? decodeURIComponent(parts[1]) : "";
    var query = {};
    if (qs) {
      qs.split("&").forEach(function (kv) {
        var i = kv.indexOf("=");
        var k = i >= 0 ? kv.slice(0, i) : kv;
        var v = i >= 0 ? kv.slice(i + 1) : "";
        query[decodeURIComponent(k)] = decodeURIComponent(v);
      });
    }
    setActive(name);
    var t = TITLES[name] || TITLES.home;
    setTitle(t[0], t[1]);

    // 深链接：可直接打开某个单词详情 / 编辑弹窗
    if (name === "word" && arg) {
      pageHome().then(function () { openWord(+arg); });
      return;
    }
    if (name === "edit" && arg) {
      pageBook().then(function () { openEdit(+arg); });
      return;
    }
    var fn = {
      home: pageHome, book: pageBook,
      affix: pageAffix, similar: pageSimilar,
      contain: pageContain,
      mall: pageMall, atlas: pageAtlas,
      themes: pageThemes, theme: pageTheme, writing: pageWriting, syn: pageSyn
    }[name];
    if (!fn) fn = pageHome;
    Promise.resolve(fn(arg, query)).catch(function (e) {
      page.innerHTML = '<div class="card"><div class="empty-line">页面加载失败：' + esc(e.message) + "</div></div>";
    });
  }

  /* ------------------------------ 词群图布局 ------------------------------ */
  function layout(nodes, edges, w, h) {
    var n = nodes.length;
    var cx = w / 2, cy = h / 2;
    var R = Math.min(w, h) * 0.36;
    nodes.forEach(function (nd, i) {
      var a = (i / n) * Math.PI * 2 - Math.PI / 2;
      nd.x = cx + Math.cos(a) * R * (i % 2 ? 0.86 : 1);
      nd.y = cy + Math.sin(a) * R * (i % 2 ? 0.86 : 1);
    });
    var k = Math.sqrt((w * h) / Math.max(8, n)) * 0.9;
    var idx = {};
    nodes.forEach(function (nd, i) { idx[nd.id] = i; });
    var iters = 300;
    for (var it = 0; it < iters; it++) {
      var disp = nodes.map(function () { return { x: 0, y: 0 }; });
      for (var i = 0; i < n; i++) {
        for (var j = i + 1; j < n; j++) {
          var dx = nodes[i].x - nodes[j].x;
          var dy = nodes[i].y - nodes[j].y;
          var d2 = dx * dx + dy * dy || 0.01;
          var d = Math.sqrt(d2);
          var f = (k * k) / d2;
          disp[i].x += (dx / d) * f; disp[i].y += (dy / d) * f;
          disp[j].x -= (dx / d) * f; disp[j].y -= (dy / d) * f;
        }
      }
      edges.forEach(function (e) {
        var a = idx[e.a], b = idx[e.b];
        if (a == null || b == null) return;
        var dx = nodes[a].x - nodes[b].x;
        var dy = nodes[a].y - nodes[b].y;
        var d = Math.sqrt(dx * dx + dy * dy) || 0.01;
        var f = (d * d) / k * 0.55;
        disp[a].x -= (dx / d) * f; disp[a].y -= (dy / d) * f;
        disp[b].x += (dx / d) * f; disp[b].y += (dy / d) * f;
      });
      for (var m = 0; m < n; m++) {
        disp[m].x += (cx - nodes[m].x) * 0.03;
        disp[m].y += (cy - nodes[m].y) * 0.03;
        var len = Math.sqrt(disp[m].x * disp[m].x + disp[m].y * disp[m].y) || 1;
        var cap = Math.min(len, 26);
        nodes[m].x += (disp[m].x / len) * cap;
        nodes[m].y += (disp[m].y / len) * cap;
        nodes[m].x = Math.max(58, Math.min(w - 58, nodes[m].x));
        nodes[m].y = Math.max(36, Math.min(h - 38, nodes[m].y));
      }
    }

    // 标签避让：横向靠得太近的两个节点沿纵向错开，减少文字重叠
    for (var pass = 0; pass < 60; pass++) {
      var moved = false;
      for (var a = 0; a < n; a++) {
        for (var b = a + 1; b < n; b++) {
          var gapX = Math.abs(nodes[a].x - nodes[b].x);
          var gapY = nodes[a].y - nodes[b].y;
          if (gapX < 58 && Math.abs(gapY) < 20) {
            var dir = gapY >= 0 ? 1 : -1;
            var push = (20 - Math.abs(gapY)) / 2 + 0.5;
            nodes[a].y += dir * push;
            nodes[b].y -= dir * push;
            moved = true;
          }
        }
      }
      for (var c = 0; c < n; c++) {
        nodes[c].y = Math.max(36, Math.min(h - 38, nodes[c].y));
      }
      if (!moved) break;
    }

    // 归一化：把整张图等比放大/平移到容器内，避免挤在中间留出大片空白
    var minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    nodes.forEach(function (nd) {
      minX = Math.min(minX, nd.x); maxX = Math.max(maxX, nd.x);
      minY = Math.min(minY, nd.y); maxY = Math.max(maxY, nd.y);
    });
    var padX = 62, padY = 34;
    var bw = Math.max(1, maxX - minX), bh = Math.max(1, maxY - minY);
    nodes.forEach(function (nd) {
      nd.x = padX + ((nd.x - minX) / bw) * (w - padX * 2);
      nd.y = padY + ((nd.y - minY) / bh) * (h - padY * 2);
    });

    // 标签盒互斥：每个节点占一个“圆 +下方标签”的矩形，矩形不重叠标签就不会重叠
    var boxes = nodes.map(function (nd) { return { w: twOf(nd.word) + 6, h: nd.size * 2 + 32 }; });
    for (var rb = 0; rb < 500; rb++) {
      for (var p1 = 0; p1 < n; p1++) {
        for (var p2 = p1 + 1; p2 < n; p2++) {
          var A = nodes[p1], B = nodes[p2];
          var aw = boxes[p1].w / 2, ah = boxes[p1].h / 2;
          var bw = boxes[p2].w / 2, bh = boxes[p2].h / 2;
          var dx = B.x - A.x, dy = B.y - A.y;
          var ox = aw + bw + 4 - Math.abs(dx);
          var oy = ah + bh + 2 - Math.abs(dy);
          if (ox <= 0 || oy <= 0) continue;
          if (ox * 1.35 < oy) {
            var sx = (dx >= 0 ? 1 : -1) * Math.min(ox / 2 + 0.3, 5);
            A.x -= sx; B.x += sx;
          } else {
            var sy = (dy >= 0 ? 1 : -1) * Math.min(oy / 2 + 0.3, 5);
            A.y -= sy; B.y += sy;
          }
        }
      }
      for (var c2 = 0; c2 < n; c2++) {
        nodes[c2].x += (cx - nodes[c2].x) * 0.0015;
        nodes[c2].y += (cy - nodes[c2].y) * 0.0015;
        var hw = boxes[c2].w / 2, hh = boxes[c2].h / 2;
        nodes[c2].x = Math.max(hw + 4, Math.min(w - hw - 4, nodes[c2].x));
        nodes[c2].y = Math.max(hh + 2, Math.min(h - hh - 2, nodes[c2].y));
      }
    }
  }

  /* 首页这张小图也要算字宽：标签自动避让用得到 */
  function twOf(s) {
    var t = String(s || ""), w = 0;
    for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 255 ? 11.5 : 6.2;
    return w;
  }

  /* 标签自动避让（与词群图同一套）：先试正下方，撞了就绕节点转一圈找空位；返回还撞着的对 */
  function placeLabelBoxes(nodes, w, h) {
    var circles = nodes.map(function (n) {
      return { x: n.x - n.size - 3, y: n.y - n.size - 3, w: n.size * 2 + 6, h: n.size * 2 + 6 };
    });
    var placed = [];
    var hits = function (rc) {
      var i, o, out = [];
      for (i = 0; i < placed.length; i++) {
        o = placed[i];
        var ox = Math.min(rc.x + rc.w, o.x + o.w) - Math.max(rc.x, o.x);
        var oy = Math.min(rc.y + rc.h, o.y + o.h) - Math.max(rc.y, o.y);
        if (ox > -3 && oy > -3) out.push(i);
      }
      for (i = 0; i < circles.length; i++) {
        o = circles[i];
        var ox2 = Math.min(rc.x + rc.w, o.x + o.w) - Math.max(rc.x, o.x);
        var oy2 = Math.min(rc.y + rc.h, o.y + o.h) - Math.max(rc.y, o.y);
        if (ox2 > -4 && oy2 > -4) out.push(-1);
      }
      return out;
    };
    var DEGS = [90, 270, 60, 120, 45, 135, 25, 155, 0, 180, 30, 150, 75, 105, 15, 165, 205, 235, 300, 330];
    nodes.forEach(function (n) {
      var wd = twOf(n.word);
      var best = null, bestOver = 1e9;
      var dists = [n.size + 11, n.size + 20, n.size + 31, n.size + 44, n.size + 58];
      for (var di = 0; di < dists.length; di++) {
        for (var gi = 0; gi < DEGS.length; gi++) {
          var a = DEGS[gi] * Math.PI / 180;
          var dx = Math.cos(a) * dists[di], dy = Math.sin(a) * dists[di];
          var rc = { x: n.x + dx - wd / 2, y: n.y + dy - 10, w: wd, h: 14 };
          if (rc.x < 2 || rc.x + rc.w > w - 2 || rc.y < 2 || rc.y + rc.h > h - 2) continue;
          var bad = hits(rc);
          if (!bad.length) { best = { dx: dx, dy: dy, over: 0 }; bestOver = 0; break; }
          var over = 0;
          for (var pi = 0; pi < placed.length; pi++) {
            var o2 = placed[pi];
            var ox = Math.min(rc.x + rc.w, o2.x + o2.w) - Math.max(rc.x, o2.x);
            var oy = Math.min(rc.y + rc.h, o2.y + o2.h) - Math.max(rc.y, o2.y);
            if (ox > 0 && oy > 0) over += ox * oy;
          }
          // 压到别人的圆点也要扣分，不让它只算标签之间
          for (var ci = 0; ci < circles.length; ci++) {
            if (ci === nodes.indexOf(n)) continue;
            var c3 = circles[ci];
            var ox3 = Math.min(rc.x + rc.w, c3.x + c3.w) - Math.max(rc.x, c3.x);
            var oy3 = Math.min(rc.y + rc.h, c3.y + c3.h) - Math.max(rc.y, c3.y);
            if (ox3 > 0 && oy3 > 0) over += ox3 * oy3 * 2;
          }
          if (over < bestOver) { bestOver = over; best = { dx: dx, dy: dy, over: over }; }
        }
        if (bestOver === 0) break;
      }
      if (!best) best = { dx: 0, dy: n.size + 13, over: 0 };
      n.lx = best.dx; n.ly = best.dy; n.over = best.over;
      placed.push({ x: n.x + best.dx - wd / 2, y: n.y + best.dy - 10, w: wd, h: 14, owner: n });
    });
    return placed;
  }

  /* 标签还挤在一起就把两个节点往外撞，撞完重排，取撞得最少的一版 */
  function separateByLabels(nodes, w, h) {
    var bestScore = Infinity, bestSnap = null, round, i, j;
    var snap = function () {
      return nodes.map(function (n) { return { x: n.x, y: n.y, lx: n.lx, ly: n.ly }; });
    };
    var restore = function (st) {
      nodes.forEach(function (n, k) { n.x = st[k].x; n.y = st[k].y; n.lx = st[k].lx; n.ly = st[k].ly; });
    };
    for (round = 0; round < 10; round++) {
      placeLabelBoxes(nodes, w, h);
      var score = 0;
      nodes.forEach(function (n) { score += n.over || 0; });
      if (score < bestScore) { bestScore = score; bestSnap = snap(); }
      if (score <= 0) break;
      for (i = 0; i < nodes.length; i++) {
        for (j = i + 1; j < nodes.length; j++) {
          var a = nodes[i], b = nodes[j];
          var aw = twOf(a.word) / 2, bw = twOf(b.word) / 2;
          var ax = a.x + a.lx, ay = a.y + a.ly, bx = b.x + b.lx, by = b.y + b.ly;
          var needX = aw + bw + 6 - Math.abs(ax - bx);
          var needY = 28 - Math.abs(ay - by);
          if (needX <= 0 || needY <= 0) continue;
          // 横向捣开更省地，但要在容器里
          var dirX = ax >= bx ? 1 : -1;
          var roomA = dirX > 0 ? w - 40 - a.x : a.x - 40;
          var roomB = dirX > 0 ? b.x - 40 : w - 40 - b.x;
          var pushX = Math.min(needX / 2 + 0.6, Math.max(0, Math.min(roomA, roomB)));
          if (pushX > 0.4) {
            a.x += dirX * pushX * 0.5; b.x -= dirX * pushX * 0.5;
          } else {
            var dirY = ay >= by ? 1 : -1;
            var roomAY = dirY > 0 ? h - 26 - a.y : a.y - 20;
            var roomBY = dirY > 0 ? b.y - 20 : h - 26 - b.y;
            var pushY = Math.min(needY / 2 + 0.4, Math.max(0, Math.min(roomAY, roomBY)));
            a.y += dirY * pushY * 0.5; b.y -= dirY * pushY * 0.5;
          }
        }
      }
      nodes.forEach(function (n) {
        n.x = Math.max(46, Math.min(w - 46, n.x));
        n.y = Math.max(24, Math.min(h - 34, n.y));
      });
    }
    if (bestSnap) restore(bestSnap);
    return bestScore;
  }


  /* ------------------------------ 首页 ------------------------------ */
  async function pageHome() {
    var o = S.overview || await api("/api/overview");
    S.overview = o;
    updateTop();
    var u = o.user, rel = o.relations;
    var goal = 20;
    var pct = Math.min(100, Math.round((u.today / goal) * 100));
    var d = new Date();
    var dateLabel = d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());

    var tasks = [
      ["今日新词", u.today, goal],
      ["单词本掌握", u.mastered, Math.max(1, u.saved)]
    ];

    page.innerHTML =
      '<section class="grid-home">' +
        '<div class="col-main">' +
          '<div class="hero">' +
            '<div class="hero-top"><span class="pill">考研核心词库 · 全栈版</span><span class="hero-date">' + dateLabel + "</span></div>" +
            '<div class="hero-num"><b>' + fmt(o.words) + "</b><em>个词条 · " + fmt(o.senses) +
              " 个义项 · " + fmt(o.affixes) + " 个词根词缀</em></div>" +
            '<p class="hero-desc">词、义项、近义、搭配、词根、形近六层关系都落在同一套外键上；接口按页取数，首页只拉统计，不再把整库 5.9MB 丢给浏览器。</p>' +
            '<div class="hero-actions"><a class="btn ghost-light" href="#/atlas">词群图</a>' +
              '<a class="btn ghost-light" href="#/book">浏览词库</a>' +
              '<a class="btn ghost-light" href="#/affix">看词根</a></div>' +
            '<div class="hero-meta">' +
              "<div><b>" + fmt(rel.affix_links) + "</b><span>词—词根关联</span></div>" +
              "<div><b>" + fmt(o.synonyms) + "</b><span>近义表达</span></div>" +
              "<div><b>" + fmt(o.collocations) + "</b><span>常见搭配</span></div>" +
              "<div><b>" + fmt(rel.similar_links) + "</b><span>形近词条</span></div>" +
            "</div>" +
          "</div>" +
          '<div class="stat-row">' +
            statCard("今日已学", fmt(u.today), "词", "i-bolt", "#eaf2ff", "#2f6fe0") +
            statCard("连续打卡", fmt(u.streak), "天", "i-flame", "#fff4e8", "#f59e0b") +
            statCard("单词本", fmt(u.saved), "词", "i-bookmark", "#e9fbf6", "#14b8a6") +
            statCard("词根关联", fmt(rel.affix_links), "条", "i-chart", "#fdeef2", "#ef5b6b") +
          "</div>" +
        "</div>" +
        '<div class="col-side">' +
          '<div class="card">' +
            '<div class="card-head"><h2>今日计划</h2><span class="tag amber">' + u.today + " / " + goal + "</span></div>" +
            '<div class="ring-row">' +
              ring(pct) +
              '<div class="ring-txt"><b>' + (u.today >= goal ? "今日目标已完成" : "还差 " + (goal - u.today) + " 词") + "</b>" +
                "<span>连续 " + u.streak + " 天 · 累计 " + fmt(u.total) + " 次学习</span>" +
                "<span>学习正确率 " + u.accuracy + "%</span></div>" +
            "</div>" +
            '<div class="task">' +
              tasks.map(function (t) {
                var p = Math.min(100, Math.round((t[1] / t[2]) * 100));
                return '<div class="task-item"><span style="width:76px">' + t[0] + '</span>' +
                  '<span class="bar"><i style="width:' + p + '%"></i></span>' +
                  '<span class="num">' + t[1] + "/" + t[2] + "</span></div>";
              }).join("") +
            "</div>" +
          "</div>" +
          '<div class="card">' +
            '<div class="card-head"><h2>最近学习</h2></div>' +
            '<ul class="recent">' +
              (o.recent.length ? o.recent.map(function (r) {
                return '<li onclick="openWord(' + r.word_id + ')"><span class="rw">' + esc(r.word) + "</span>" +
                  '<span class="rm">' + esc(r.meaning) + "</span>" + resultTag(r.result) + "</li>";
              }).join("") : '<li><span class="rm">还没有学习记录</span></li>') +
            "</ul>" +
          "</div>" +
        "</div>" +
      "</section>";
  }

  function statCard(label, value, unit, icon, bg, color) {
    return '<div class="stat"><div class="stat-top"><span>' + label + "</span>" +
      '<span class="badge-ico" style="background:' + bg + ";color:" + color + '">' +
      '<svg class="ico"><use href="#' + icon + '"/></svg></span></div>' +
      "<b>" + value + "</b><em>" + unit + "</em></div>";
  }

  function ring(pct) {
    var c = 2 * Math.PI * 34;
    return '<div class="ring"><svg width="82" height="82" viewBox="0 0 82 82">' +
      '<defs><linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0" stop-color="#7cc0ff"/><stop offset="1" stop-color="#2f6fe0"/></linearGradient></defs>' +
      '<circle class="track" cx="41" cy="41" r="34" fill="none" stroke-width="8"/>' +
      '<circle class="bar" cx="41" cy="41" r="34" fill="none" stroke-width="8" ' +
      'stroke-dasharray="' + c.toFixed(1) + '" stroke-dashoffset="' + (c * (1 - pct / 100)).toFixed(1) + '"/></svg>' +
      "<b>" + pct + "%</b></div>";
  }

  function resultTag(r) {
    if (r === "known") return '<span class="tag teal">认识</span>';
    if (r === "unknown") return '<span class="tag rose">不认识</span>';
    return '<span class="tag amber">模糊</span>';
  }

  /* ------------------------------ 单词本 ------------------------------ */
  async function pageBook(arg, query) {
    if (query && query.q !== undefined) { S.book.q = query.q; S.book.page = 1; S.book.scope = "all"; }
    var all = S.book.scope === "all";
    page.innerHTML =
      '<div class="toolbar">' +
        '<div class="seg">' +
          '<button class="' + (all ? "on" : "") + '" onclick="setScope(\'all\')">全部词库</button>' +
          '<button class="' + (all ? "" : "on") + '" onclick="setScope(\'mine\')">我的单词本</button>' +
        "</div>" +
        (all ? '<div class="seg">' +
          '<button class="' + (S.book.sort === "alpha" ? "on" : "") + '" onclick="setSort(\'alpha\')">按字母</button>' +
          '<button class="' + (S.book.sort === "freq" ? "on" : "") + '" onclick="setSort(\'freq\')">按词频</button>' +
          "</div>" +
          '<div class="field-inline"><svg class="ico"><use href="#i-search"/></svg>' +
            '<input id="bookQ" placeholder="搜索单词或释义" value="' + esc(S.book.q) + '"></div>' : "") +
        '<div class="spacer"></div>' +
        (all ? "" : '<a class="btn" href="/api/book.csv" download title="导出为 CSV，Excel 可直接打开">导出 CSV</a>') +
        '<button class="btn primary" onclick="openEdit(null)"><svg class="ico" style="width:15px;height:15px"><use href="#i-plus"/></svg>新增单词</button>' +
      "</div>" +
      (all ? '<div class="az" id="az"></div>' : "") +
      '<div class="card table-card" id="bookCard"><div class="empty-line">加载中…</div></div>';
    var q = document.getElementById("bookQ");
    if (q) {
      q.addEventListener("keydown", function (e) {
        if (e.key === "Enter") { S.book.q = this.value.trim(); S.book.page = 1; loadBook(); }
      });
    }
    await loadBook();
  }

  function setScope(s) { S.book.scope = s; S.book.page = 1; pageBook(); }

  function letterCounts() {
    return (S.overview && S.overview.letters) || {};
  }

  function renderAz() {
    var az = document.getElementById("az");
    if (!az) return;
    var counts = letterCounts();
    var letters = "abcdefghijklmnopqrstuvwxyz".split("");
    var html = '<button class="' + (S.book.letter === "all" ? "on" : "") + '" onclick="pickLetter(\'all\')">全部</button>';
    html += letters.map(function (L) {
      var n = counts[L] || 0;
      return '<button class="' + (S.book.letter === L ? "on " : "") + (n ? "" : "off") + '" ' +
        (n ? "" : "disabled") + ' onclick="pickLetter(\'' + L + '\')">' + L.toUpperCase() + "</button>";
    }).join("");
    az.innerHTML = html;
  }

  function bookRowHtml(w) {
    return '<tr onclick="openWord(' + w.id + ')">' +
      '<td><div class="wcell"><b>' + esc(w.word) + "</b>" +
        (w.saved ? '<span class="tag teal">已存</span>' : "") +
        '<span class="ph">' + esc(w.phonetic) + "</span>" +
        playBtn(w.word, "us", "", "美式发音", "sm", true) + "</div></td>" +
      '<td><div class="mcell">' + esc((shortPos(w.pos) ? shortPos(w.pos) + " " : "") + w.meaning) + "</div></td>" +
      '<td class="fcell">' + (w.freq ? fmt(w.freq) : "—") + "</td>" +
      '<td><div class="ops">' +
        '<button class="icon-btn" data-id="' + w.id + '" onclick="event.stopPropagation();openEdit(' + w.id + ')" title="编辑">' +
          '<svg class="ico" style="width:15px;height:15px"><use href="#i-edit"/></svg></button>' +
        '<button class="icon-btn" data-id="' + w.id + '" data-w="' + esc(w.word) + '" ' +
          'onclick="event.stopPropagation();delWord(this.dataset.id,this.dataset.w)" title="删除">' +
          '<svg class="ico" style="width:15px;height:15px"><use href="#i-trash"/></svg></button>' +
      "</div></td></tr>";
  }

  /* 词表改成滚动加载：一次 20 条，滚到底自动续，不再有「上一页 / 下一页」 */
  async function loadBook() { return fetchBook(true); }
  async function loadMoreBook() { return fetchBook(false); }

  async function fetchBook(reset) {
    var b = S.book;
    var card = document.getElementById("bookCard");
    if (!card) return;
    if (b.scope === "mine") { await renderMine(card); return; }
    if (!reset && (b.loading || b.done)) return;
    var token = b.token = (b.token || 0) + 1;      // 条件一变，旧请求的响应直接丢掉
    b.loading = true;
    var page = reset ? 1 : (b.page || 1) + 1;
    try {
      var qs = new URLSearchParams({ q: b.q, letter: b.letter, page: page, size: b.size, sort: b.sort });
      var j = await api("/api/words?" + qs.toString());
      if (token !== b.token) return;
      b.page = j.page; b.total = j.total; b.pages = j.pages;
      b.done = j.page >= j.pages;
      renderAz();
      var rows = j.items.map(bookRowHtml).join("");
      if (reset) {
        card.innerHTML =
          '<table class="tbl"><thead><tr><th style="width:38%">单词 / 音标</th><th>释义</th>' +
          '<th style="width:110px">真题频次</th><th style="width:90px"></th></tr></thead>' +
          '<tbody id="bookBody">' +
          (rows || '<tr><td colspan="4"><div class="empty-line">没有符合条件的单词</div></td></tr>') +
          "</tbody></table>" +
          '<div class="table-foot"><span class="count" id="bookCount"></span>' +
          '<div class="pager" id="bookMore"></div></div>';
      } else {
        var tb = document.getElementById("bookBody");
        if (tb) tb.insertAdjacentHTML("beforeend", rows);
      }
      updateBookFoot();
      watchBookBottom();
    } finally {
      if (token === b.token) b.loading = false;
    }
  }

  function updateBookFoot() {
    var b = S.book;
    var c = document.getElementById("bookCount");
    if (c) {
      c.textContent = "共 " + fmt(b.total) + " 词 · 已加载 " +
        fmt(Math.min(b.page * b.size, b.total)) + " 词";
    }
    var more = document.getElementById("bookMore");
    if (more) {
      more.innerHTML = b.done
        ? '<span class="more-end">已经到底了</span>'
        : '<button onclick="loadMoreBook()">加载更多</button>';
    }
  }

  function watchBookBottom() {
    var b = S.book;
    if (b.obs) { b.obs.disconnect(); b.obs = null; }
    var more = document.getElementById("bookMore");
    if (!more || b.done || !("IntersectionObserver" in window)) return;
    b.obs = new IntersectionObserver(function (entries) {
      for (var i = 0; i < entries.length; i++) {
        if (entries[i].isIntersecting) { loadMoreBook(); return; }
      }
    }, { rootMargin: "400px 0px" });
    b.obs.observe(more);
  }

  function pickLetter(l) { S.book.letter = l; loadBook(); }
  function setSort(s) { S.book.sort = s; pageBook(); }

  async function renderMine(card) {
    var j = await api("/api/book");
    var rows = j.items.map(function (w) {
      var st = w.status === "mastered" ? '<span class="tag teal">已掌握</span>'
        : w.status === "learning" ? '<span class="tag amber">学习中</span>'
        : '<span class="tag grey">新词</span>';
      return '<tr onclick="openWord(' + w.id + ')">' +
        '<td><div class="wcell"><b>' + esc(w.word) + "</b>" +
          (w.starred ? '<span class="tag">收藏</span>' : "") +
          '<span class="ph">' + esc(w.phonetic) + "</span>" +
          playBtn(w.word, "us", "", "美式发音", "sm", true) + "</div></td>" +
        '<td><div class="mcell">' + esc((shortPos(w.pos) ? shortPos(w.pos) + " " : "") + w.meaning) + "</div></td>" +
        "<td>" + st + "</td>" +
        '<td><div class="ops"><button class="icon-btn" data-id="' + w.id + '" data-w="' + esc(w.word) + '" ' +
          'onclick="event.stopPropagation();removeFromBook(this.dataset.id,this.dataset.w)" title="移出单词本">' +
          '<svg class="ico" style="width:15px;height:15px"><use href="#i-close"/></svg></button></div></td></tr>';
    }).join("");
    var c = j.counts || {};
    card.innerHTML =
      '<table class="tbl"><thead><tr><th style="width:34%">单词 / 音标</th><th>释义</th>' +
      '<th style="width:110px">状态</th><th style="width:70px"></th></tr></thead><tbody>' +
      (rows || '<tr><td colspan="4"><div class="empty-line">单词本还是空的，在词库里点开任意单词加入</div></td></tr>') +
      "</tbody></table>" +
      '<div class="table-foot"><span class="count">共 ' + (c.all || 0) + " 词 · 已掌握 " + (c.mastered || 0) +
        " · 学习中 " + (c.learning || 0) + " · 学习流水 " +
        (S.overview ? fmt(S.overview.relations.logs) : "—") + " 条</span>" +
        '<div class="pager"><button onclick="setScope(\'all\')">去词库添加</button></div></div>';
  }

  async function removeFromBook(id, word) {
    try {
      await api("/api/book", { method: "POST", body: JSON.stringify({ word_id: +id, action: "remove" }) });
      toast("已移出 " + word);
      S.overview = null;
      loadBook();
    } catch (e) { toast(e.message); }
  }

  async function delWord(id, word) {
    if (!confirm("确定删除单词 " + word + " 吗？它的义项、近义词、搭配会一起级联删除。")) return;
    try {
      await api("/api/word/" + id, { method: "DELETE" });
      toast("已删除 " + word);
      closeDrawer();
      S.overview = null;
      S.book.page = 1;
      loadBook();
      S.overview = await api("/api/overview");
      updateTop();
    } catch (e) { toast(e.message); }
  }

  /* ------------------------------ 词根词缀 ------------------------------ */
  async function pageAffix(arg) {
    if (!S.affixes) S.affixes = (await api("/api/affixes")).affixes;
    var kind = S.affixTab;
    var labels = { prefix: "前缀", root: "词根", suffix: "后缀" };
    var list = S.affixes.filter(function (a) { return a.kind === kind; });
    page.innerHTML =
      '<div class="toolbar">' +
        '<div class="seg">' + ["prefix", "root", "suffix"].map(function (k) {
          return '<button class="' + (k === kind ? "on" : "") + '" onclick="setAffixTab(\'' + k + '\')">' +
            labels[k] + "</button>";
        }).join("") + "</div>" +
        '<span style="font-size:11.5px;color:var(--muted)">' + labels[kind] + "共 " + list.length + " 个 · 覆盖 " +
          fmt(S.affixes.filter(function (a) { return a.kind === kind; }).reduce(function (s, a) { return s + a.words; }, 0)) + " 条关联</span>" +
        '<div class="spacer"></div>' +
        '<div class="field-inline"><svg class="ico"><use href="#i-search"/></svg>' +
          '<input id="affixQ" placeholder="搜索词缀或含义"></div>' +
      "</div>" +
      '<div class="affix-grid" id="affixGrid"></div>' +
      '<div class="card" id="affixPanel" style="margin-top:16px"><div class="empty-line">点上方任意词根 / 词缀，查看同根同缀词</div></div>';
    renderAffixGrid(list);
    document.getElementById("affixQ").addEventListener("input", function () {
      var q = this.value.trim().toLowerCase();
      renderAffixGrid(q ? list.filter(function (a) {
        return a.affix.toLowerCase().indexOf(q) >= 0 || (a.meaning || "").indexOf(q) >= 0;
      }) : list);
    });
    if (arg) loadAffix(+arg);
  }

  function renderAffixGrid(list) {
    var grid = document.getElementById("affixGrid");
    if (!grid) return;
    var max = list.reduce(function (m, a) { return Math.max(m, a.words); }, 1);
    grid.innerHTML = list.map(function (a) {
      return '<div class="affix-card' + (a.id === S.affixId ? " on" : "") + '" data-id="' + a.id + '" onclick="loadAffix(' + a.id + ')">' +
        '<div class="af"><b>' + esc(a.affix) + '</b><span class="n">' + a.words + " 词</span></div>" +
        '<div class="mn">' + esc(a.meaning || "—") + "</div>" +
        '<div class="bar"><i style="width:' + Math.max(4, Math.round((a.words / max) * 100)) + '%"></i></div></div>';
    }).join("");
  }

  async function loadAffix(id, p) {
    S.affixId = id;
    var list = S.affixes.filter(function (a) { return a.kind === S.affixTab; });
    renderAffixGrid(list);
    var panel = document.getElementById("affixPanel");
    if (!panel) return;
    panel.innerHTML = '<div class="empty-line">加载中…</div>';
    var j = await api("/api/affix/" + id + "?page=" + (p || 1));
    var a = j.affix;
    var kindLabel = { prefix: "前缀", root: "词根", suffix: "后缀" }[a.kind] || "";
    panel.innerHTML =
      '<div class="panel-head"><h2>' + kindLabel + " " + esc(a.affix) + "</h2>" +
        '<span class="hint">' + esc(a.meaning) + " · 共 " + fmt(j.total) + " 词</span>" +
        '<div class="pager" style="margin-left:auto">' +
          '<button onclick="loadAffix(' + id + "," + (j.page - 1) + ')"' + (j.page <= 1 ? " disabled" : "") + ">上一页</button>" +
          '<span style="font-size:11.5px;color:var(--muted);padding:0 6px">' + j.page + " / " + j.pages + "</span>" +
          '<button onclick="loadAffix(' + id + "," + (j.page + 1) + ')"' + (j.page >= j.pages ? " disabled" : "") + ">下一页</button>" +
        "</div></div>" +
      '<div class="word-grid">' + j.items.map(function (w) {
        return '<div class="word-tile" onclick="openWord(' + w.id + ')"><b>' + esc(w.word) + "</b>" +
          spkSpan(w.word, "us") +
          '<span class="ph">' + esc(w.phonetic) + "</span>" +
          '<div class="mn">' + esc(cut((shortPos(w.pos) ? shortPos(w.pos) + " " : "") + w.meaning, 26)) + "</div></div>";
      }).join("") + "</div>";
  }

  function setAffixTab(k) { S.affixTab = k; S.affixId = null; pageAffix(""); }

  /* ------------------------------ 形近词 ------------------------------ */
  async function pageSimilar(arg) {
    page.innerHTML =
      '<div class="searchbar-inline">' +
        '<div class="field-inline"><svg class="ico"><use href="#i-search"/></svg>' +
          '<input id="simInput" placeholder="输入单词，实时算拼写相近的词，如 access" value="' + esc(arg || "") + '"></div>' +
        '<button class="btn primary" onclick="searchSimilar()">查形近词</button>' +
      "</div>" +
      '<div id="simResult"></div>' +
      '<div class="card" style="margin-top:16px">' +
        '<div class="card-head"><h2>形近词组</h2><span class="hint">四六级大纲 + 考研形近词资料整理，共 ' +
          '<span id="simWords">' + (S.overview ? fmt(S.overview.relations.similar_links) : "—") +
          "</span> 条词条 · 按首词字母序</span></div>" +
        '<div class="alpha-bar" id="simAlpha"></div>' +
        '<div id="simGroups"></div>' +
        '<div class="table-foot"><span class="count" id="simCount"></span></div>' +
      "</div>";
    document.getElementById("simInput").addEventListener("keydown", function (e) {
      if (e.key === "Enter") searchSimilar();
    });
    if (!S.simResizeBound) {
      window.addEventListener("resize", syncSimBarTop);
      S.simResizeBound = true;
    }
    loadSimilarGroups();
    if (arg) searchSimilar(arg);
  }

  var SIM_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ".split("");

  // 顶部导航是 sticky 的，字母条要粘在它下沿；高度按实际测量，窗口变化时重算
  function syncSimBarTop() {
    var bar = document.getElementById("simAlpha");
    if (!bar) return;
    var hdr = document.querySelector("main header");
    var h = hdr ? hdr.getBoundingClientRect().height : 0;
    bar.style.top = Math.max(0, Math.round(h) - 1) + "px";
  }

  function simStickyOffset() {
    var hdr = document.querySelector("main header");
    var bar = document.getElementById("simAlpha");
    return (hdr ? hdr.getBoundingClientRect().height : 0) +
      (bar ? bar.getBoundingClientRect().height : 0) + 12;
  }

  function simCard(g) {
    return '<div class="group-card"><div class="gh"><span class="tag grey">' +
      esc(g.reason || ("组 #" + g.id)) + "</span>" +
      '<span class="rs">' + g.words.length + " 词</span></div>" +
      '<div class="group-words">' +
      g.words.map(function (w) {
        return '<button class="gword" data-w="' + esc(w.word) + '" data-id="' + (w.word_id || "") + '">' +
          esc(w.word) + spkSpan(w.word) + "</button>";
      }).join("") + "</div></div>";
  }

  async function loadSimilarGroups() {
    var box = document.getElementById("simGroups");
    if (!box) return;
    box.innerHTML = '<div class="empty-line">加载中…</div>';
    var j = await api("/api/similar_groups?size=3000");
    if (!document.getElementById("simGroups")) return;
    var groups = j.groups || [];
    // 按首词首字母分段，段内保持后端给的字母序
    var buckets = {}, order = [];
    groups.forEach(function (g) {
      var head = (g.head || (g.words[0] ? g.words[0].word : "") || "").trim();
      var L = (head.charAt(0) || "#").toUpperCase();
      if (!/^[A-Z]$/.test(L)) L = "#";
      if (!buckets[L]) { buckets[L] = []; order.push(L); }
      buckets[L].push(g);
    });
    order.sort(function (a, b) {
      if (a === "#") return 1;
      if (b === "#") return -1;
      return a < b ? -1 : a > b ? 1 : 0;
    });
    box.innerHTML = order.map(function (L) {
      return '<section class="sim-sec" id="simSec-' + L + '">' +
        '<div class="sim-sec-h"><b>' + L + "</b><span>" + buckets[L].length + " 组</span></div>" +
        '<div class="group-grid">' + buckets[L].map(simCard).join("") + "</div></section>";
    }).join("");
    box.querySelectorAll(".gword").forEach(function (b) {
      b.addEventListener("click", function () {
        if (b.dataset.id) openWord(+b.dataset.id);
        else openWordByName(b.dataset.w);
      });
    });
    var alpha = document.getElementById("simAlpha");
    if (alpha) {
      alpha.innerHTML =
        '<button class="ab on" data-l="">全部</button>' +
        SIM_LETTERS.map(function (L) {
          return '<button class="ab" data-l="' + L + '"' + (buckets[L] ? "" : " disabled") + ">" + L + "</button>";
        }).join("");
      alpha.querySelectorAll(".ab").forEach(function (b) {
        b.addEventListener("click", function () { jumpSimLetter(b.dataset.l); });
      });
      syncSimBarTop();
    }
    var count = document.getElementById("simCount");
    if (count) count.textContent = "共 " + j.total + " 组 · 分 " + order.length + " 个首字母段 · 滚轮往下看，点字母直达";
    var wc = document.getElementById("simWords");
    if (wc) {
      var n = 0;
      groups.forEach(function (g) { n += (g.words || []).length; });
      wc.textContent = fmt(n);
    }
  }

  function jumpSimLetter(L) {
    var alpha = document.getElementById("simAlpha");
    if (alpha) {
      alpha.querySelectorAll(".ab").forEach(function (b) {
        b.classList.toggle("on", b.dataset.l === L);
      });
    }
    var target = L ? document.getElementById("simSec-" + L) : document.getElementById("simGroups");
    if (target) {
      // 顶部导航 + 字母条都是 sticky 的，跳转前按实际高度留上边距，避免分段标题被压住
      target.style.scrollMarginTop = Math.round(simStickyOffset()) + "px";
      target.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  /* ------------------------------ 词形拆解 ------------------------------ */
  // 一个词里包着另一个词，就把它摊开看：legend = leg + end（两块都是词）、
  // ending = end + ing（词 + 后缀）、agenda = ag + end + a（拆不开，纯字母凑）。
  // 这里一个都不筛不删——legend / agenda / gender 正是要看构词结构的地方。
  var CN_TYPES = {
    "two-words": "两块都是独立的词",
    "word-affix": "词 + 词缀（前后缀都算）",
    "unanalyzable": "剩下的字母块拆不开"
  };
  var CN_CLASS = { "two-words": "cn-two", "word-affix": "cn-aff", "unanalyzable": "cn-raw" };
  var CN_CACHE = null;

  async function pageContain(arg) {
    page.innerHTML =
      '<div class="searchbar-inline">' +
        '<div class="field-inline"><svg class="ico"><use href="#i-search"/></svg>' +
          '<input id="cnInput" placeholder="输短词或整词都行，如 end / legend" value="' + esc(arg || "") + '"></div>' +
        '<div class="seg" id="cnType">' +
          '<button class="on" data-t="all">全部</button>' +
          '<button data-t="two-words">两个字拼起来</button>' +
          '<button data-t="word-affix">词 + 词缀</button>' +
          '<button data-t="unanalyzable">拆不开</button>' +
        "</div>" +
      "</div>" +
      '<div class="card" id="cnCard">' +
        '<div class="card-head"><h2>词形拆解</h2><span class="hint" id="cnStat">加载中…</span></div>' +
        '<div class="cn-note">拆法只看字母怎么排：能拆开不代表词源如此（manage 拆成 man + age 是巧合），' +
          "拆不开也不代表没来历（agenda 来自拉丁语）。三种颜色 = 两个字拼起来 / 词 + 词缀 / 拆不开。</div>" +
        '<div class="alpha-bar" id="cnAlpha"></div>' +
        '<div id="cnBody"></div>' +
      "</div>";
    var input = document.getElementById("cnInput");
    input.addEventListener("input", renderContain);
    document.getElementById("cnType").querySelectorAll("button").forEach(function (b) {
      b.addEventListener("click", function () {
        document.querySelectorAll("#cnType button").forEach(function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        S.cnType = b.dataset.t;
        renderContain();
      });
    });
    if (!CN_CACHE) {
      try {
        CN_CACHE = await api("/api/contain");
      } catch (e) {
        document.getElementById("cnBody").innerHTML =
          '<div class="empty-line">加载失败：' + esc(e.message) + "</div>";
        return;
      }
    }
    renderContain();
  }

  function renderContain() {
    var box = document.getElementById("cnBody");
    if (!box || !CN_CACHE) return;
    var input = document.getElementById("cnInput");
    var q = ((input && input.value) || "").trim().toLowerCase();
    var want = S.cnType || "all";
    var buckets = {}, order = [], nShort = 0, nPair = 0;
    (CN_CACHE.groups || []).forEach(function (g) {
      var items = g.items.filter(function (it) {
        if (want !== "all" && it.type !== want) return false;
        return !q || g.short.indexOf(q) >= 0 || it.word.toLowerCase().indexOf(q) >= 0;
      });
      if (!items.length) return;
      var L = (g.short.charAt(0) || "#").toUpperCase();
      if (!/^[A-Z]$/.test(L)) L = "#";
      if (!buckets[L]) { buckets[L] = []; order.push(L); }
      buckets[L].push({ short: g.short, items: items });
      nShort += 1;
      nPair += items.length;
    });
    order.sort(function (a, b) {
      if (a === "#") return 1;
      if (b === "#") return -1;
      return a < b ? -1 : a > b ? 1 : 0;
    });
    box.innerHTML = order.length
      ? order.map(function (L) {
          return '<section class="sim-sec" id="cnSec-' + L + '">' +
            '<div class="sim-sec-h"><b>' + L + "</b><span>" + buckets[L].length + " 个短词</span></div>" +
            buckets[L].map(function (g) {
              return '<div class="cn-row"><b>' + esc(g.short) + '</b><div class="chips">' +
                g.items.map(function (it) {
                  return '<button class="chip ' + (CN_CLASS[it.type] || "") + '" data-w="' + esc(it.word) +
                    '" title="' + esc(it.word + " = " + it.formula + " · " + (CN_TYPES[it.type] || "")) + '">' +
                    esc(it.word) + '<span class="why">' + esc(it.formula) + "</span></button>";
                }).join("") + "</div></div>";
            }).join("") + "</section>";
          }).join("")
      : '<div class="empty-line">没有匹配的拆解</div>';
    box.querySelectorAll(".chip").forEach(function (b) {
      b.addEventListener("click", function () { openWordByName(b.dataset.w); });
    });
    var stat = document.getElementById("cnStat");
    if (stat) {
      stat.textContent = nShort + " 个短词 · " + nPair + " 对包含关系 · 按短词字母序" +
        (q || want !== "all" ? "（已筛选）" : "");
    }
    var alpha = document.getElementById("cnAlpha");
    if (alpha) {
      alpha.innerHTML =
        '<button class="ab on" data-l="">全部</button>' +
        SIM_LETTERS.map(function (L) {
          return '<button class="ab" data-l="' + L + '"' + (buckets[L] ? "" : " disabled") + ">" + L + "</button>";
        }).join("");
      alpha.querySelectorAll(".ab").forEach(function (b) {
        b.addEventListener("click", function () {
          alpha.querySelectorAll(".ab").forEach(function (x) { x.classList.remove("on"); });
          b.classList.add("on");
          var t = b.dataset.l ? document.getElementById("cnSec-" + b.dataset.l) : box;
          if (t) {
            t.style.scrollMarginTop = Math.round(simStickyOffset()) + "px";
            t.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        });
      });
      syncSimBarTop();
    }
  }

  async function searchSimilar(word) {
    var input = document.getElementById("simInput");
    var w = (word || (input && input.value) || "").trim();
    if (!w) { toast("先输入一个单词"); return; }
    var box = document.getElementById("simResult");
    box.innerHTML = '<div class="card"><div class="empty-line">计算中…</div></div>';
    try {
      var j = await api("/api/similar?word=" + encodeURIComponent(w));
      var groups = j.groups || [];
      var computed = j.computed || [];
      var related = j.related || [];
      // 一个词包着另一个词时，第二行换成拆法而不是释义
      var gchip = function (x) {
        var sub = x.split ? x.split.formula : cut(x.meaning, 14);
        var cls = x.split ? " " + (CN_CLASS[x.split.type] || "") : "";
        return '<button class="gword' + cls + '" data-w="' + esc(x.word) + '" data-id="' + (x.word_id || "") + '">' +
          esc(x.word) + '<span class="m">' + esc(sub) + "</span>" + spkSpan(x.word) + "</button>";
      };
      var html = '<div class="card"><div class="panel-head"><h2>' + esc(w) + " 的形近词</h2>" +
        '<span class="hint">' + (groups.length ? "命中 " + groups.length + " 个形近组"
          : related.length ? "命中 " + related.length + " 个拼写包含关系"
          : computed.length ? "未命中词组，按编辑距离现算" : "按拼写索引") + "</span></div>";
      if (groups.length) {
        html += groups.map(function (g) {
          return '<div style="padding:0 18px 14px"><div class="rs" style="font-size:10.5px;color:var(--muted);margin-bottom:6px">' +
            esc(g.reason) + '</div><div class="chips">' + g.words.map(gchip).join("") + "</div></div>";
        }).join("");
      }
      if (related.length) {
        html += '<div style="padding:0 18px 14px"><div class="rs" style="font-size:10.5px;color:var(--muted);margin-bottom:6px">' +
          "拼写里包着它 / 被它包着（拆法写在词后面）</div>" +
          '<div class="chips">' + related.map(gchip).join("") + "</div></div>";
      }
      if (computed.length) {
        html += '<div class="chips" style="padding:0 18px 16px">' + computed.map(gchip).join("") + "</div>";
      } else if (!groups.length && !related.length) {
        html += '<div class="empty-line">没有找到拼写相近的词</div>';
      }
      html += "</div>";
      box.innerHTML = html;
      box.querySelectorAll(".gword").forEach(function (b) {
        b.addEventListener("click", function () {
          if (b.dataset.id) openWord(+b.dataset.id); else openWordByName(b.dataset.w);
        });
      });
    } catch (e) {
      box.innerHTML = '<div class="card"><div class="empty-line">' + esc(e.message) + "</div></div>";
    }
  }

  /* ------------------------------ 词群图（科技版） ------------------------------ */
  var AZ = "abcdefghijklmnopqrstuvwxyz".split("");

  /* 话题网络：按文章题材给词分组的总览。同一话题的词不是近义词，但总在同一类文章里扎堆出现，
     单独成一类关系（第 5 类：同主题），每个词群图侧栏和图上都会连到它所属的话题。
     原来「天文与自然」一个话题装了 369 词，已细分成动物、植物、农业、天文、地理、天气、光火、生态八类。 */
  async function pageThemes() {
    page.innerHTML =
      '<div class="card">' +
        '<div class="card-head"><h2>考研话题网络</h2>' +
          '<span class="muted" id="themeSum">正在统计…</span></div>' +
        '<p class="hint-line">话题把词库按「文章题材」重新切了一遍，其中「天文与自然」细分成动物、植物、农业、天文、地理、天气、光火、生态八类。读经济类文章时，' +
          'allowance、tariff、deficit 这些词彼此不是近义，却总一起出现——这一层就是为此准备的。' +
          '点话题看全部词，点词进它的词群图。也可以自己新建话题、往里面挂词。</p>' +
        '<div class="theme-tools">' +
          '<span class="muted"></span>' +
          '<button class="btn sm primary" id="themeNew">+ 新建话题</button>' +
        "</div>" +
        '<div class="theme-grid" id="themeGrid"><div class="empty-line">载入中…</div></div>' +
      "</div>";
    var box = document.getElementById("themeGrid");
    var btnNew = document.getElementById("themeNew");
    if (btnNew) btnNew.addEventListener("click", function () { openThemeForm(null); });
    var j;
    try { j = await api("/api/themes"); }
    catch (e) { box.innerHTML = '<div class="empty-line">载入失败：' + esc(e.message) + "</div>"; return; }
    var themes = j.themes || [];
    var sum = document.getElementById("themeSum");
    if (sum) sum.textContent = themes.length + " 个话题 · " + fmt(j.covered) + " 词（全库 " + fmt(j.total) + "）";
    if (!themes.length) { box.innerHTML = '<div class="empty-line">还没有话题数据</div>'; return; }
    // 按父话题分组：子话题命名「父话题·子类」，未拆分的话题自身成组
    var groups = [], gmap = {};
    themes.forEach(function (t) {
      var base = t.name.split("·")[0];
      if (!gmap[base]) { gmap[base] = []; groups.push(base); }
      gmap[base].push(t);
    });
    function themeCard(t) {
      var parts = t.name.split("·");
      var short = parts.length > 1 ? parts.slice(1).join("·") : t.name;
      return '<button class="theme-card" data-theme="' + esc(t.name) + '" title="' + esc(t.name) + '">' +
        '<b>' + esc(short) + "</b>" +
        '<em>' + fmt(t.total) + " 词</em>" +
        '<span class="tc-go">查看 →</span>' +
      "</button>";
    }
    box.innerHTML = groups.map(function (base) {
      var subs = gmap[base];
      var head = (subs.length === 1 && subs[0].name === base)
        ? "" : '<h3 class="theme-group-title">' + esc(base) + "</h3>";
      return head + '<div class="theme-grid">' + subs.map(themeCard).join("") + "</div>";
    }).join("");
    box.addEventListener("click", function (e) {
      var b = e.target.closest(".theme-card");
      if (b) location.hash = "#/theme/" + encodeURIComponent(b.dataset.theme);
    });
  }

  /* 单个话题下的全部词：本地过滤 + 点词进词群图 */
  async function pageTheme(name) {
    name = (name || "").trim();
    // 镜像词不是按文章题材切的，用通用那句"共享同一个文章题材"会讲错，单独给一句
    var hintTxt = name.indexOf("镜像词") === 0
      ? "这些词互为镜像：把拼写从后往前读，就变成另一个词——dog ↔ god、evil ↔ live、drawer ↔ reward。" +
        "字母一颠倒、意思全换，读文章时最容易看串，放在一起对照记最省力。点任意词 → 进它的词群图。"
      : "这些词共享同一个文章题材，不是近义词。做这个题材的阅读时，" +
        "它们通常成片出现，连着记比单记省力。点任意词 → 进它的词群图。";
    page.innerHTML =
      '<div class="card">' +
        '<div class="card-head"><h2 id="themeTitle">' + esc(name || "话题") + "</h2>" +
          '<span class="muted" id="themeCount"></span></div>' +
        '<p class="hint-line">' + esc(hintTxt) + "</p>" +
        '<div class="theme-tools">' +
          '<input id="themeFilter" placeholder="在本话题内筛选，如 viro / 经济 / n." autocomplete="off">' +
          '<a class="btn sm" href="#/themes">← 全部话题</a>' +
        "</div>" +
        '<div class="theme-list" id="themeList"><div class="empty-line">载入中…</div></div>' +
      "</div>";
    var list = document.getElementById("themeList");
    var j;
    try { j = await api("/api/theme/" + encodeURIComponent(name)); }
    catch (e) { list.innerHTML = '<div class="empty-line">载入失败：' + esc(e.message) + "</div>"; return; }
    var words = j.words || [];
    var cnt = document.getElementById("themeCount");
    if (cnt) cnt.textContent = fmt(j.total) + " 词";
    S.themeCur = { name: name, desc: j.desc || "", builtin: !!j.builtin };

    // 工具条：添加词 / 改名 / 删除话题
    var tools = document.querySelector(".theme-tools");
    if (tools) {
      var btnAdd = document.createElement("button");
      btnAdd.className = "btn sm primary";
      btnAdd.textContent = "+ 添加词";
      btnAdd.addEventListener("click", function () { openThemeAddWords(name); });
      var btnRename = document.createElement("button");
      btnRename.className = "btn sm";
      btnRename.textContent = "改名";
      btnRename.addEventListener("click", function () {
        openThemeForm({ name: name, desc: j.desc || "", builtin: !!j.builtin });
      });
      var btnDel = document.createElement("button");
      btnDel.className = "btn sm";
      btnDel.textContent = "删除话题";
      btnDel.addEventListener("click", function () { deleteTheme(name); });
      tools.appendChild(btnAdd);
      tools.appendChild(btnRename);
      tools.appendChild(btnDel);
    }

    function paint(kw) {
      kw = (kw || "").trim().toLowerCase();
      var hit = kw ? words.filter(function (x) {
        return (x.word || "").toLowerCase().indexOf(kw) >= 0 ||
          (x.meaning || "").toLowerCase().indexOf(kw) >= 0 ||
          (x.pos || "").toLowerCase().indexOf(kw) >= 0;
      }) : words;
      if (!hit.length) {
        list.innerHTML = '<div class="empty-line">没有匹配的词</div>';
        return;
      }
      list.innerHTML = hit.map(function (x) {
        return '<button class="tw-item" data-w="' + esc(x.word) + '" title="' + esc(x.meaning || "") + '">' +
          '<b>' + esc(x.word) + "</b>" +
          '<i>' + esc(x.phonetic || "") + "</i>" + spkSpan(x.word) +
          '<span>' + esc(cut(x.meaning || "", 26)) + "</span>" +
          '<span class="tw-x" data-wremove="' + esc(x.word) + '" title="从本话题移除">×</span>' +
        "</button>";
      }).join("");
    }
    paint("");
    list.addEventListener("click", function (e) {
      var rm = e.target.closest(".tw-x");
      if (rm) { removeThemeWord(name, rm.dataset.wremove); return; }
      var b = e.target.closest(".tw-item");
      if (b) goAtlas(b.dataset.w);
    });
    var ip = document.getElementById("themeFilter");
    if (ip) ip.addEventListener("input", debounce(function () { paint(this.value); }, 120));
  }

  /* 新建 / 改名话题弹窗（item 为 null = 新建；否则改名并带上说明） */
  function openThemeForm(item) {
    var editing = !!item;
    S.themeForm = {
      name: editing ? item.name : "",
      desc: editing ? (item.desc || "") : "",
      _orig: editing ? item.name : null
    };
    document.getElementById("modalTitle").textContent = editing ? "改名话题" : "新建话题";
    document.getElementById("modalBody").innerHTML =
      '<div class="form-grid">' +
        '<div class="field full"><label>话题名 *</label><input data-tf="name" value="' + esc(S.themeForm.name) +
          '" placeholder="如 职场与就业" maxlength="40"></div>' +
        '<div class="field full"><label>说明（可选）</label><input data-tf="desc" value="' + esc(S.themeForm.desc) +
          '" placeholder="这个话题大概讲什么"></div>' +
      "</div>" +
      '<div class="modal-actions"><button class="btn" onclick="closeModal()">取消</button>' +
        '<button class="btn primary" onclick="saveThemeForm()">保存</button></div>';
    document.getElementById("modalBody").querySelectorAll("[data-tf]").forEach(function (inp) {
      inp.addEventListener("input", function () { S.themeForm[inp.dataset.tf] = inp.value; });
    });
    document.getElementById("modal").classList.add("open");
  }

  async function saveThemeForm() {
    var f = S.themeForm;
    if (!f) return;
    var name = (f.name || "").trim();
    if (!name) { toast("话题名不能为空"); return; }
    var payload = { name: name, desc: (f.desc || "").trim() };
    var res;
    try {
      if (f._orig) {
        res = await api("/api/theme/" + encodeURIComponent(f._orig), { method: "PUT", body: JSON.stringify(payload) });
      } else {
        res = await api("/api/themes", { method: "POST", body: JSON.stringify(payload) });
      }
    } catch (e) { toast(e.message); return; }
    closeModal();
    toast("已保存");
    if (f._orig) { pageTheme(res.name || name); }
    else { location.hash = "#/themes"; pageThemes(); }
  }

  /* 往话题里加词：搜词库 → 勾选 → 批量挂标签 */
  async function openThemeAddWords(themeName) {
    document.getElementById("modalTitle").textContent = "往「" + themeName + "」添加词";
    document.getElementById("modalBody").innerHTML =
      '<div class="field"><input id="twSearch" placeholder="搜英文 / 中文，如 climate、环境" autocomplete="off"></div>' +
      '<div id="twResults" class="tw-add-list"><div class="empty-line">载入本话题已有词…</div></div>' +
      '<div class="tw-new-row"><button class="btn sm" id="twNew">词库搜不到？新建词条并加入本话题</button></div>' +
      '<div class="modal-actions"><button class="btn" onclick="closeModal()">取消</button>' +
        '<button class="btn primary" id="twSave">加入话题</button></div>';
    var resBox = document.getElementById("twResults");
    var sel = {};
    // 本话题已有成员，弹窗里标记为「已加入」并禁用，避免重复勾选
    var memberSet = {};
    try {
      var cur = await api("/api/theme/" + encodeURIComponent(themeName));
      (cur.words || []).forEach(function (w) { memberSet[w.word.toLowerCase()] = true; });
    } catch (e) { /* 拿不到也不阻塞搜词 */ }

    async function search(kw) {
      if (!kw) { resBox.innerHTML = '<div class="empty-line">输入关键词搜索词库</div>'; return; }
      var j;
      try { j = await api("/api/search?q=" + encodeURIComponent(kw)); }
      catch (e) { resBox.innerHTML = '<div class="empty-line">搜索失败：' + esc(e.message) + "</div>"; return; }
      var items = j.items || [];
      if (!items.length) { resBox.innerHTML = '<div class="empty-line">没搜到词库内的词</div>'; return; }
      resBox.innerHTML = items.map(function (x) {
        var inMember = !!memberSet[x.word.toLowerCase()];
        var box = inMember
          ? '<input type="checkbox" disabled checked>'
          : '<input type="checkbox" data-w="' + esc(x.word) + '"' + (sel[x.word] ? " checked" : "") + ">";
        var tag = inMember ? '<em class="tw-in">已加入</em>' : "";
        return '<label class="tw-add-item' + (inMember ? " is-member" : "") + '">' + box +
          "<b>" + esc(x.word) + "</b><i>" + esc(x.phonetic || "") + "</i>" +
          "<span>" + esc(cut(x.meaning || "", 24)) + "</span>" + tag + "</label>";
      }).join("");
      resBox.querySelectorAll("input[data-w]").forEach(function (cb) {
        cb.addEventListener("change", function () { sel[cb.dataset.w] = cb.checked; });
      });
    }
    var ip = document.getElementById("twSearch");
    ip.addEventListener("input", debounce(function () { search(this.value.trim()); }, 150));
    document.getElementById("twSave").addEventListener("click", async function () {
      var words = Object.keys(sel).filter(function (w) { return sel[w]; });
      if (!words.length) { toast("先勾选要加入的词"); return; }
      try {
        var r = await api("/api/theme/" + encodeURIComponent(themeName) + "/words",
          { method: "PUT", body: JSON.stringify({ words: words, mode: "add" }) });
        closeModal();
        toast("已加入 " + (r.added || 0) + " 个词");
        pageTheme(themeName);
      } catch (e) { toast(e.message); }
    });
    var btnNew = document.getElementById("twNew");
    if (btnNew) btnNew.addEventListener("click", function () {
      closeModal();
      openEdit(null, { themes: [themeName], fromTheme: themeName });
    });
    document.getElementById("modal").classList.add("open");
  }

  async function removeThemeWord(themeName, word) {
    if (!confirm('把 “' + word + '” 从本话题移除？（不会删词库里的词条）')) return;
    try {
      var r = await api("/api/theme/" + encodeURIComponent(themeName) + "/words",
        { method: "PUT", body: JSON.stringify({ words: [word], mode: "remove" }) });
      toast("已移除 " + (r.removed || 0) + " 个词");
      pageTheme(themeName);
    } catch (e) { toast(e.message); }
  }

  async function deleteTheme(themeName) {
    if (!confirm("删除话题「" + themeName + "」？只是把词从这个话题摘下来，不会删词库里的词条。")) return;
    try {
      await api("/api/theme/" + encodeURIComponent(themeName), { method: "DELETE" });
      toast("话题已删除");
      location.hash = "#/themes";
      pageThemes();
    } catch (e) { toast(e.message); }
  }

  /* ------------------------------ 作文句式 ------------------------------ */
  // 分类顺序 = 写作文时的取用顺序，和接口 WRITING_CATS 保持一致
  var WR_CATS = ["开篇", "列举递进", "转折对比", "归纳收尾", "书信套语", "书信动词", "高频词块"];

  function wrCard(x) {
    var chips = (x.word_list || []).map(function (w) {
      return '<a class="s-chip" data-w="' + esc(w) + '">' + esc(w) + spkSpan(w) + "</a>";
    }).join("");
    return '<div class="wr-item" data-id="' + x.id + '">' +
      '<div class="wr-main">' +
        '<div class="wr-phrase"><span>' + esc(x.phrase) + "</span>" +
          '<button class="wr-copy" data-copy="' + esc(x.phrase) + '" title="复制这句">复制</button></div>' +
        (x.meaning ? '<div class="wr-mean">' + esc(x.meaning) + "</div>" : "") +
        (x.example ? '<div class="wr-ex"><div class="wr-ex-en"><b>例</b>' + esc(x.example) + "</div>" +
          (x.example_zh ? '<i>' + esc(x.example_zh) + "</i>" : "") + "</div>" : "") +
        (x.note ? '<div class="wr-note">' + esc(x.note) + "</div>" : "") +
        (chips ? '<div class="wr-words">' + chips + "</div>" : "") +
      "</div>" +
      '<div class="wr-acts">' +
        '<button class="icon-btn" data-wedit="' + x.id + '" title="编辑"><svg class="ico" style="width:14px;height:14px"><use href="#i-edit"/></svg></button>' +
        '<button class="icon-btn" data-wdel="' + x.id + '" title="删除"><svg class="ico" style="width:14px;height:14px"><use href="#i-trash"/></svg></button>' +
      "</div>" +
    "</div>";
  }

  async function pageWriting() {
    page.innerHTML =
      '<div class="card">' +
        '<div class="card-head"><h2>作文句式</h2>' +
          '<span class="muted" id="wrSum">正在统计…</span></div>' +
        '<p class="hint-line">按写作文的顺序排：开篇 → 列举递进 → 转折对比 → 归纳收尾，书信另有套语和常用动词，最后是几个能直接塞进句子的词块。' +
          '点「复制」把整句拿走；句子里出现、词库又收了的单词会变成下面的小标签，点进去看它的词群图。</p>' +
        '<div class="wr-tools">' +
          '<input id="wrFilter" placeholder="筛选句式 / 中文 / 备注，如 appreciate、书信" autocomplete="off">' +
          '<button class="btn sm primary" id="wrAdd">+ 新建句式</button>' +
        "</div>" +
        '<div class="wr-cats" id="wrCats"></div>' +
        '<div id="wrBody"><div class="empty-line">载入中…</div></div>' +
      "</div>";

    var box = document.getElementById("wrBody");
    var j;
    try { j = await api("/api/writing"); }
    catch (e) { box.innerHTML = '<div class="empty-line">载入失败：' + esc(e.message) + "</div>"; return; }
    var cats = j.cats || [];
    var flat = [];
    cats.forEach(function (c) { (c.items || []).forEach(function (x) { flat.push(x); }); });
    var sum = document.getElementById("wrSum");
    var curCat = "";

    function paint(kw) {
      kw = (kw || "").trim().toLowerCase();
      var hit = function (x) {
        if (!kw) return true;
        return (x.phrase + " " + x.meaning + " " + x.note + " " + x.example).toLowerCase().indexOf(kw) >= 0;
      };
      var shown = cats.filter(function (c) { return !curCat || c.name === curCat; });
      var html = shown.map(function (c) {
        var items = (c.items || []).filter(hit);
        if (!items.length) return "";
        return '<div class="wr-cat"><div class="wr-cat-h"><b>' + esc(c.name) + "</b>" +
          '<span>' + items.length + " 条</span></div>" +
          items.map(wrCard).join("") + "</div>";
      }).join("");
      box.innerHTML = html || '<div class="empty-line">没有匹配的句式</div>';

      if (sum) {
        var n = 0, g = 0;
        shown.forEach(function (c) {
          var k = (c.items || []).filter(hit).length;
          if (k) { n += k; g += 1; }
        });
        var tag = curCat ? "（" + esc(curCat) + "）" : "";
        sum.textContent = fmt(n) + " 条 · " + g + " 类" + tag;
      }
    }

    // 分类快捷按钮：全部 + 各分类，条数按全量算，切换时只变高亮
    function drawCats() {
      var bar = document.getElementById("wrCats");
      if (!bar) return;
      var def = [["", "全部", j.total || 0]].concat(
        cats.map(function (c) { return [c.name, c.name, c.total || 0]; }));
      bar.innerHTML = def.map(function (p) {
        return '<button class="tone-btn' + (curCat === p[0] ? " on" : "") +
          '" data-cat="' + esc(p[0]) + '">' + esc(p[1]) +
          "<em>" + fmt(p[2]) + "</em></button>";
      }).join("");
    }
    drawCats();
    paint("");

    var catBar = document.getElementById("wrCats");
    if (catBar) {
      catBar.addEventListener("click", function (ev) {
        var b = ev.target.closest("[data-cat]");
        if (!b) return;
        curCat = b.dataset.cat;
        drawCats();
        paint(document.getElementById("wrFilter").value);
      });
    }

    box.addEventListener("click", async function (ev) {
      var cp = ev.target.closest("[data-copy]");
      if (cp) {
        var txt = cp.dataset.copy;
        try { await navigator.clipboard.writeText(txt); toast("已复制"); }
        catch (e) { toast("浏览器不让复制，手动选一下吧"); }
        return;
      }
      var ed = ev.target.closest("[data-wedit]");
      if (ed) {
        var one = flat.filter(function (x) { return String(x.id) === ed.dataset.wedit; })[0];
        if (one) openWriting(one);
        return;
      }
      var dl = ev.target.closest("[data-wdel]");
      if (dl) {
        var tid = dl.dataset.wdel, cur = flat.filter(function (x) { return String(x.id) === tid; })[0];
        if (!confirm("删掉这条句式？\n\n" + (cur ? cur.phrase : ""))) return;
        try { await api("/api/writing/" + tid, { method: "DELETE" }); } catch (e) { toast(e.message); return; }
        toast("已删除");
        pageWriting();
        return;
      }
      var w = ev.target.closest(".s-chip");
      if (w) goAtlas(w.dataset.w);
    });

    document.getElementById("wrAdd").addEventListener("click", function () { openWriting(null); });
    var ip = document.getElementById("wrFilter");
    if (ip) ip.addEventListener("input", debounce(function () { paint(this.value); }, 120));
  }

  /* 新建 / 编辑一条作文句式：分类只能选白名单里的，句子必填 */
  function openWriting(item) {
    S.writing = item ? Object.assign({}, item) : {
      cat: "开篇", phrase: "", meaning: "", example: "", example_zh: "", note: ""
    };
    S.writing._id = item ? item.id : null;
    document.getElementById("modalTitle").textContent = item ? "编辑句式" : "新建句式";
    var e = S.writing;
    document.getElementById("modalBody").innerHTML =
      '<div class="form-grid">' +
        '<div class="field full"><label>分类 *</label><select data-wf="cat">' +
          WR_CATS.map(function (c) {
            return '<option value="' + esc(c) + '"' + (c === e.cat ? " selected" : "") + ">" + esc(c) + "</option>";
          }).join("") + "</select></div>" +
        '<div class="field full"><label>句式 *</label><input data-wf="phrase" value="' + esc(e.phrase) +
          '" placeholder="如 I would appreciate it if…"></div>' +
        '<div class="field full"><label>中文</label><input data-wf="meaning" value="' + esc(e.meaning) +
          '" placeholder="如 如果……我将不胜感激"></div>' +
        '<div class="field full"><label>例句</label><input data-wf="example" value="' + esc(e.example) +
          '" placeholder="可选，写一句能直接用的"></div>' +
        '<div class="field full"><label>例句翻译</label><input data-wf="example_zh" value="' + esc(e.example_zh) +
          '" placeholder="可选"></div>' +
        '<div class="field full"><label>备注</label><input data-wf="note" value="' + esc(e.note) +
          '" placeholder="如 书信结尾 / 语气更正式"></div>' +
      "</div>" +
      '<div class="quick-note">句子和例句里出现、词库里又收了的单词，保存时会自动挂成可点的标签，不用手填。</div>' +
      '<div class="modal-actions"><button class="btn" onclick="closeModal()">取消</button>' +
        '<button class="btn primary" onclick="saveWriting()">保存</button></div>';
    document.getElementById("modalBody").querySelectorAll("[data-wf]").forEach(function (inp) {
      inp.addEventListener("input", function () { S.writing[inp.dataset.wf] = inp.value; });
      inp.addEventListener("change", function () { S.writing[inp.dataset.wf] = inp.value; });
    });
    document.getElementById("modal").classList.add("open");
  }

  async function saveWriting() {
    var e = S.writing;
    if (!e) return;
    if (!String(e.phrase || "").trim()) { toast("句式不能为空"); return; }
    var payload = {
      cat: e.cat, phrase: e.phrase, meaning: e.meaning || "",
      example: e.example || "", example_zh: e.example_zh || "", note: e.note || ""
    };
    try {
      if (e._id) await api("/api/writing/" + e._id, { method: "PUT", body: JSON.stringify(payload) });
      else await api("/api/writing", { method: "POST", body: JSON.stringify(payload) });
    } catch (err) { toast(err.message); return; }
    closeModal();
    toast("已保存");
    pageWriting();
  }

  /* ------------------------------ 阅读替换 ------------------------------ */
  // 和话题不是一层：话题回答"文章讲什么"（动物/植物/自然），这里回答"同一个意思
  // 有几种说法"，阅读题里就是 paraphrase 的对照表。组名是中文义项，按拼音排。
  async function pageSyn(focusKw) {
    page.innerHTML =
      '<div class="card">' +
        '<div class="card-head"><h2>阅读替换</h2>' +
          '<span class="muted" id="synSum">正在统计…</span></div>' +
        '<p class="hint-line">按中文义项归拢：左边是要表达的意思，右边是文章里可能换成的各种说法。' +
          '阅读题的正确选项基本都在这张表里换词；写作文时反过来查，同一个意思别反复用同一个词。' +
          '词库收了的词点一下进它的词群图（图上青色「阅读替换」是挂在单个义项下的一两个说法，这一页是把整张对照表按中文意思归在一起）；' +
          '没收的点一下复制原文，鼠标移到词上、点小铅笔能改义项和释义，也能删。</p>' +
        '<div class="syn-tools">' +
          '<input id="synFilter" placeholder="筛选英文 / 中文 / 义项，如 critical、坚持" autocomplete="off">' +
          '<button class="btn sm primary" id="synAdd">+ 新建一条</button>' +
        "</div>" +
        '<div class="syn-tones" id="synTones"></div>' +
        '<div id="synBody"><div class="empty-line">载入中…</div></div>' +
      "</div>";

    var box = document.getElementById("synBody");
    var j;
    try { j = await api("/api/reading-syn"); }
    catch (e) { box.innerHTML = '<div class="empty-line">载入失败：' + esc(e.message) + "</div>"; return; }
    var cats = (j.cats || []).slice().sort(function (a, b) {
      return String(a.name).localeCompare(String(b.name), "zh-Hans-CN");
    });
    var flat = [];
    cats.forEach(function (c) { (c.items || []).forEach(function (x) { flat.push(x); }); });
    var tones = j.tones || {};
    var curTone = "";

    function row(x) {
      var t = x.word_id
        ? '<a class="syn-term" data-w="' + esc(x.term) + '" title="看词群图">' + esc(x.term) + "</a>"
        : '<a class="syn-term plain" data-cp="' + esc(x.term) + '" title="词库里还没收，点击复制">' + esc(x.term) + "</a>";
      return '<span class="syn-chip">' + t + spkSpan(x.term) +
        (x.zh ? '<span class="syn-zh">' + esc(x.zh) + "</span>" : "") +
        (x.note ? '<span class="syn-note">' + esc(x.note) + "</span>" : "") +
        '<button class="syn-pen" data-sedit="' + x.id + '" title="编辑 / 删除这条">' +
          '<svg class="ico" style="width:12px;height:12px"><use href="#i-edit"/></svg></button>' +
      "</span>";
    }

    function paint(kw) {
      kw = (kw || "").trim().toLowerCase();
      var hit = function (x, cat) {
        if (curTone && (x.tone || "") !== curTone) return false;
        if (!kw) return true;
        // 只撞英文、中文义和组名。备注不参与——里面常写「见「某组」」，
        // 让它参与的话，筛「危急」会把「关键」的 critical 一起拽出来
        return (x.term + " " + x.zh + " " + cat).toLowerCase().indexOf(kw) >= 0;
      };
      var html = cats.map(function (c) {
        var items = (c.items || []).filter(function (x) { return hit(x, c.name); });
        if (!items.length) return "";
        return '<div class="syn-cat"><div class="syn-cat-h"><b>' + esc(c.name) + "</b>" +
          "<em>" + items.length + " 条</em></div>" +
          '<div class="syn-chips">' + items.map(row).join("") + "</div></div>";
      }).join("");
      box.innerHTML = html
        ? '<div class="syn-list-wrap">' + html + "</div>"
        : '<div class="empty-line">没有匹配的词，换个关键词或换个语气试试</div>';

      var sum = document.getElementById("synSum");
      if (sum) {
        var n = 0, g = 0;
        cats.forEach(function (c) {
          var k = (c.items || []).filter(function (x) { return hit(x, c.name); }).length;
          if (k) { n += k; g += 1; }
        });
        var tag = curTone ? "（" + ({ "褒": "褒义", "中": "中性", "贬": "贬义", "连": "连词", "僻": "熟词僻义", "短": "短语翻译" }[curTone] || curTone) + "）" : "";
        sum.textContent = fmt(n) + " 条 · " + g + " 组" + tag;
      }
    }

    // 语气筛选条：数字按全量算，切换时只变高亮
    var TONE_DEF = [["", "全部"], ["褒", "褒义"], ["中", "中性"], ["贬", "贬义"], ["连", "连词"], ["僻", "熟词僻义"], ["短", "短语翻译"]];
    function drawTones() {
      var bar = document.getElementById("synTones");
      if (!bar) return;
      bar.innerHTML = TONE_DEF.map(function (p) {
        var n = p[0] ? (tones[p[0]] || 0) : (j.total || 0);
        return '<button class="tone-btn' + (curTone === p[0] ? " on" : "") +
          '" data-tone="' + p[0] + '">' + p[1] +
          '<em>' + fmt(n) + "</em></button>";
      }).join("");
    }
    drawTones();
    paint("");

    var toneBar = document.getElementById("synTones");
    if (toneBar) {
      toneBar.addEventListener("click", function (ev) {
        var b = ev.target.closest("[data-tone]");
        if (!b) return;
        curTone = b.dataset.tone;
        drawTones();
        paint(document.getElementById("synFilter").value);
      });
    }

    box.addEventListener("click", async function (ev) {
      var ed = ev.target.closest("[data-sedit]");
      if (ed) {
        var one = flat.filter(function (x) { return String(x.id) === ed.dataset.sedit; })[0];
        if (one) openSyn(one, cats.map(function (c) { return c.name; }));
        return;
      }
      var w = ev.target.closest(".syn-term");
      if (w) {
        if (w.dataset.w) { goAtlas(w.dataset.w); return; }
        try { await navigator.clipboard.writeText(w.dataset.cp || ""); toast("已复制 " + (w.dataset.cp || "")); }
        catch (e) { toast("浏览器不让复制，手动选一下吧"); }
      }
    });

    document.getElementById("synAdd").addEventListener("click", function () {
      openSyn(null, cats.map(function (c) { return c.name; }));
    });
    var ip = document.getElementById("synFilter");
    if (ip) ip.addEventListener("input", debounce(function () { paint(this.value); }, 120));
    if (focusKw) { // 保存后直接定位到刚存的义项组
      if (ip) ip.value = focusKw;
      paint(focusKw);
    }
  }

  /* 新建 / 编辑一条：义项用 datalist，既能在已有义项里选，也能直接敲一个新的 */
  function openSyn(item, catNames) {
    var e = item ? Object.assign({}, item) : { cat: "", term: "", zh: "", note: "" };
    S.syn = e;
    S.syn._id = item ? item.id : null;
    document.getElementById("modalTitle").textContent = item ? "编辑替换词" : "新建替换词";
    document.getElementById("modalBody").innerHTML =
      '<div class="form-grid">' +
        '<div class="field full"><label>中文义项 *</label>' +
          '<input data-sf="cat" list="synCatList" value="' + esc(e.cat) +
            '" placeholder="如 关键、坚持；敲一个新的就是新开一组">' +
          '<datalist id="synCatList">' +
            (catNames || []).map(function (c) { return '<option value="' + esc(c) + '"></option>'; }).join("") +
          "</datalist></div>" +
        '<div class="field full"><label>英文词 / 短语 *</label>' +
          '<input data-sf="term" value="' + esc(e.term) + '" placeholder="如 critical、attach importance to"></div>' +
        '<div class="field full"><label>中文释义</label>' +
          '<input data-sf="zh" value="' + esc(e.zh) + '" placeholder="如 关键的；危急的"></div>' +
        '<div class="field full"><label>备注</label>' +
          '<input data-sf="note" value="' + esc(e.note) + '" placeholder="如 褒贬看语境 / 存疑"></div>' +
        '<div class="field full"><label>语气</label>' +
          '<select data-sf="tone">' +
            [["", "未定"], ["褒", "褒义"], ["中", "中性"], ["贬", "贬义"], ["连", "连词"], ["僻", "熟词僻义"], ["短", "短语翻译"]]
              .map(function (p) {
                return '<option value="' + p[0] + '"' +
                  ((e.tone || "") === p[0] ? " selected" : "") + ">" + p[1] + "</option>";
              }).join("") +
          "</select></div>" +
      "</div>" +
      '<div class="quick-note">词库里已经收了这个词，保存后会自动挂上，点它就能进词群图；没收的就只是个纯文本，点了复制。</div>' +
      '<div class="modal-actions">' +
        (item ? '<button class="btn danger" style="margin-right:auto" onclick="delSynItem()">删除这条</button>' : "") +
        '<button class="btn" onclick="closeModal()">取消</button>' +
        '<button class="btn primary" onclick="saveSyn()">保存</button></div>';
    document.getElementById("modalBody").querySelectorAll("[data-sf]").forEach(function (inp) {
      inp.addEventListener("input", function () { S.syn[inp.dataset.sf] = inp.value; });
      inp.addEventListener("change", function () { S.syn[inp.dataset.sf] = inp.value; });
    });
    document.getElementById("modal").classList.add("open");
  }

  async function saveSyn() {
    var e = S.syn;
    if (!e) return;
    if (!String(e.cat || "").trim()) { toast("中文义项不能为空"); return; }
    if (!String(e.term || "").trim()) { toast("英文词不能为空"); return; }
    var btn = document.querySelector('.modal-actions button.btn.primary');
    if (btn && btn.disabled) return; // 防重复点击：保存中忽略再次提交
    if (btn) { btn.disabled = true; btn.textContent = "保存中…"; }
    var payload = { cat: e.cat, term: e.term, zh: e.zh || "", note: e.note || "", tone: e.tone || "" };
    try {
      if (e._id) await api("/api/reading-syn/" + e._id, { method: "PUT", body: JSON.stringify(payload) });
      else await api("/api/reading-syn", { method: "POST", body: JSON.stringify(payload) });
    } catch (err) {
      if (btn) { btn.disabled = false; btn.textContent = "保存"; }
      toast(err.message); return;
    }
    closeModal();
    toast("已保存");
    pageSyn(e.cat); // 刷新后直接筛到刚保存的义项组，方便看到
  }

  async function delSynItem() {
    var e = S.syn;
    if (!e || !e._id) return;
    if (!confirm("删掉这条？\n\n" + e.term + "（" + e.cat + "）")) return;
    try { await api("/api/reading-syn/" + e._id, { method: "DELETE" }); }
    catch (err) { toast(err.message); return; }
    closeModal();
    toast("已删除");
    pageSyn();
  }

  async function pageAtlas(arg) {
    var want = (arg || "").trim().toLowerCase() || S.atlasWord || "abandon";
    S.atlasWord = want;
    var first = want.charAt(0);
    var letter = /[a-z]/.test(first) ? first : "";
    page.innerHTML =
      '<div class="atlas-top">' +
        '<div class="atlas-row">' +
          '<button class="atlas-back" id="atlasBack" title="回到上一个界面">← 返回</button>' +
          '<div class="atlas-jump"><input id="atlasJump" autocomplete="off" ' +
            'placeholder="输入任意单词，回车跳到它的词群图"></div>' +
          '<div class="atlas-hud" id="atlasHud">BUILDING…</div>' +
        "</div>" +
        '<div class="atlas-az" id="atlasAz"><span class="chip-loading">正在统计 A-Z 索引…</span></div>' +
        '<div class="atlas-idxrow">' +
          '<div class="atlas-pairs" id="atlasPairs"></div>' +
          '<div class="atlas-chipinfo" id="atlasChipInfo"></div>' +
        "</div>" +
        '<div class="atlas-chips" id="atlasChips"></div>' +
      "</div>" +
      '<div class="atlas-body">' +
        '<div class="atlas-card" id="atlasCard"><div class="atlas-empty">正在构建关系图谱…</div></div>' +
        '<aside class="atlas-side" id="atlasSide"></aside>' +
      "</div>";

    document.getElementById("atlasBack").addEventListener("click", function () {
      if (history.length > 1) history.back();
      else location.hash = "#/home";
    });
    document.getElementById("atlasChips").addEventListener("click", function (e) {
      var b = e.target.closest(".a-chip");
      if (!b) return;
      goAtlas(b.dataset.w);
    });
    document.getElementById("atlasAz").addEventListener("click", function (e) {
      var b = e.target.closest(".az-btn");
      if (!b) return;
      atlasLoadLetter(b.dataset.l || "");
    });
    document.getElementById("atlasPairs").addEventListener("click", function (e) {
      var b = e.target.closest(".pair-btn");
      if (!b) return;
      S.atlasPair = (S.atlasPair === b.dataset.p) ? "" : b.dataset.p;
      atlasRenderPairs();
      atlasRenderChips();
    });
    var jump = document.getElementById("atlasJump");
    jump.addEventListener("keydown", function (e) {
      if (e.key !== "Enter") return;
      var v = this.value.trim().toLowerCase();
      if (!v) return;
      this.value = "";
      goAtlas(v);
    });
    atlasLoadLetter(letter);
    renderAtlas(want);
  }

  /* A-Z 索引条：首字母 + 该字母下的词数（一次 GROUP BY，前端缓存） */
  async function atlasLetters() {
    if (S.azCounts) return S.azCounts;
    try { S.azCounts = (await api("/api/letters")).letters || {}; }
    catch (e) { S.azCounts = {}; }
    return S.azCounts;
  }

  async function atlasRenderAz(cur) {
    var box = document.getElementById("atlasAz");
    if (!box) return;
    var c = await atlasLetters();
    var total = 0;
    AZ.forEach(function (l) { total += c[l] || 0; });
    box.innerHTML =
      '<button class="az-btn all' + (cur ? "" : " on") + '" data-l="" title="全部 ' + total + ' 词">全部</button>' +
      AZ.map(function (l) {
        var n = c[l] || 0;
        return '<button class="az-btn' + (cur === l ? " on" : "") + (n ? "" : " dim") +
          '" data-l="' + l + '" title="' + l.toUpperCase() + " 开头 · " + n + ' 词">' +
          l.toUpperCase() + "</button>";
      }).join("");
  }

  /* 拉某个字母下的整组词（一次拿完，最多 600），再做「前两位字母」二级索引 */
  async function atlasLoadLetter(letter) {
    letter = letter || "";
    var box = document.getElementById("atlasChips");
    atlasRenderAz(letter);
    if (!box) return;
    var info = document.getElementById("atlasChipInfo");
    var pairs = document.getElementById("atlasPairs");
    if (pairs) pairs.innerHTML = "";
    box.innerHTML = '<span class="chip-loading">正在载入 ' +
      (letter ? letter.toUpperCase() + " 开头的词" : "全部词") + "…</span>";
    if (info) info.textContent = "";
    S.atlasLetter = letter;
    var qs = new URLSearchParams({
      letter: letter || "all", sort: "alpha", page: "1", size: letter ? "600" : "200"
    });
    var j = {};
    try { j = await api("/api/words?" + qs.toString()); } catch (e) { j = {}; }
    S.atlasPool = (j.items || []).map(function (x) { return x.word; });
    S.atlasPoolTotal = j.total || S.atlasPool.length || 0;
    // 进来时按当前词的前两位字母定位（进入 method 就落在 M → me）
    var cur = (S.atlasWord || "").toLowerCase();
    var cp = cur.slice(0, 2);
    var hasPair = S.atlasPool.some(function (w) { return w.toLowerCase().indexOf(cp) === 0; });
    S.atlasPair = (letter && cur.charAt(0) === letter && hasPair) ? cp : "";
    atlasRenderPairs();
    atlasRenderChips();
  }

  function atlasPairMap() {
    var m = {};
    (S.atlasPool || []).forEach(function (w) {
      var p = w.slice(0, 2).toLowerCase();
      (m[p] = m[p] || []).push(w);
    });
    return m;
  }

  /* 二级索引：ma / me / mi …，只在词多的时候出现 */
  function atlasRenderPairs() {
    var box = document.getElementById("atlasPairs");
    if (!box) return;
    var pool = S.atlasPool || [];
    if (pool.length <= 30) { box.innerHTML = ""; return; }
    var m = atlasPairMap();
    var keys = Object.keys(m).sort();
    box.innerHTML =
      '<button class="pair-btn all' + (S.atlasPair ? "" : " on") + '" data-p="">全部<i>' + pool.length + "</i></button>" +
      keys.map(function (p) {
        return '<button class="pair-btn' + (S.atlasPair === p ? " on" : "") + '" data-p="' + p + '">' +
          p.toUpperCase() + "<i>" + m[p].length + "</i></button>";
      }).join("");
  }

  /* 词条 chip：按字母表顺序，当前词高亮；词多时横向滚动 */
  function atlasRenderChips() {
    var box = document.getElementById("atlasChips");
    var info = document.getElementById("atlasChipInfo");
    if (!box) return;
    var cur = (S.atlasWord || "").toLowerCase();
    var pool = (S.atlasPool || []).slice();
    var p = S.atlasPair;
    var words = p ? pool.filter(function (w) { return w.toLowerCase().indexOf(p) === 0; }) : pool;
    if (cur && S.atlasExists === true && words.every(function (w) { return w.toLowerCase() !== cur; })) {
      var inLetter = !S.atlasLetter || cur.charAt(0) === S.atlasLetter;
      if (inLetter && (!p || cur.indexOf(p) === 0)) words.push(S.atlasWord);
    }
    words.sort(function (a, b) { return a.localeCompare(b, "en"); });
    box.innerHTML = words.length ? words.map(function (w) {
      return '<button class="a-chip' + (w.toLowerCase() === cur ? " on" : "") +
        '" data-w="' + esc(w) + '">' + esc(w) + "</button>";
    }).join("") : '<span class="chip-loading">这个词库里没有该字母开头的单词</span>';
    // 把当前词滚到可视区中间，进 method 时一眼能看到它
    var on = box.querySelector(".a-chip.on");
    if (on) box.scrollLeft = Math.max(0, on.offsetLeft - box.clientWidth / 2 + on.offsetWidth / 2);
    else box.scrollLeft = 0;
    if (info) {
      var scope = (S.atlasLetter ? S.atlasLetter.toUpperCase() : "全部") +
        (p ? " · " + p.toUpperCase() + " 组" : "") + " · " + words.length + " 词";
      info.textContent = scope + " · 按字母序" +
        (S.atlasPoolTotal > (S.atlasPool || []).length ? " · 共 " + S.atlasPoolTotal + " 个" : "");
    }
  }

  /* 跳到某个词的词群图：写进 hash，浏览器前进 / 后退都能用 */
  function goAtlas(word) {
    var w = String(word || "").trim().toLowerCase();
    if (!w) return;
    S.atlasWord = w;
    var target = "#/atlas/" + encodeURIComponent(w);
    if (location.hash === target) renderAtlas(w);
    else location.hash = target;
  }

  async function atlasWordId(word) {
    if (S.atlasIds && S.atlasIds[word]) return S.atlasIds[word];
    var j = await api("/api/search?q=" + encodeURIComponent(word));
    var hit = (j.items || []).filter(function (it) {
      return it.word.toLowerCase() === word;
    })[0];
    if (!hit) return 0;
    S.atlasIds = S.atlasIds || {};
    S.atlasIds[word] = hit.id;
    return hit.id;
  }

  async function renderAtlas(word) {
    var card = document.getElementById("atlasCard");
    if (!card) return;
    card.innerHTML = '<div class="atlas-empty">正在构建关系图谱…</div>';
    var id = 0;
    try { id = await atlasWordId(word); } catch (e) { id = 0; }
    // 词是否真的在词库里：决定 chip 行要不要把当前词塞进去。删掉的词不该在索引里继续占一格
    S.atlasExists = !!id;
    // 记一条"图访问栈"：在 C 的图上删掉 C 之后要退回上一张图（B），而不是直接跳回索引页
    var _aw = String(word || "").trim().toLowerCase();
    S.atlasStack = S.atlasStack || [];
    if (_aw && S.atlasStack[S.atlasStack.length - 1] !== _aw) {
      S.atlasStack.push(_aw);
      if (S.atlasStack.length > 30) S.atlasStack.shift();
    }
    if (typeof atlasRenderChips === "function") atlasRenderChips();
    if (!id) {
      // 词库没收录：只摆出按钮，等用户点了才去朗文取词。
      // 不能自动取——删掉的词若还被别的词当近义引用着，点开就会被悄悄写回词库，看起来像"删不掉"
      var isPhrase = /\s/.test(word);
      card.innerHTML =
        '<div class="atlas-empty">' +
          '<div class="ae-word">' + esc(word) + "</div>" +
          '<div class="ae-tip">词库里没有这个词，它还没有自己的词群图</div>' +
          '<div class="ae-acts">' +
            '<button class="btn sm primary" data-qa="1">从朗文补全并生成词群图</button>' +
            '<button class="btn sm" data-qa="manual">手动新建</button>' +
          "</div>" +
        "</div>";
      var side0 = document.getElementById("atlasSide");
      if (side0) {
        side0.innerHTML = '<div class="side-head"><div class="sh-word">' + esc(word) + "</div>" +
          '<div class="sh-meta">未收录</div></div>' +
          '<div class="side-note">补全之后，这个词会带着音标、义项、例句一起入库，图上马上就能看到它的义项。' +
          "朗文查不到的词，可以用「手动新建」自己填。</div>";
      }
      var qb = card.querySelector('[data-qa="1"]');
      if (qb) qb.addEventListener("click", function () { atlasQuickAdd(word, qb); });
      var mb = card.querySelector('[data-qa="manual"]');
      if (mb) mb.addEventListener("click", function () { openEditPrefill(word); });
      return;
    }
    var jw = await api("/api/word/" + id);
    var w = jw.word || jw;
    S.atlasCur = w;
    paintAtlas(w);
    paintAtlasSide(w);
  }

  /* 临时调试钩子：供批量重叠检测脚本调用（不影响页面，可随时删） */
  window.__wnAtlasDebug = { paint: function (w) { return paintAtlas(w || S.atlasCur); }, side: paintAtlasSide };

  /* 把当前词库没有的词一键补全（走已有的朗文接口 + 新增单词接口），补完直接画它的词群图 */
  async function atlasQuickAdd(word, btn) {
    var w = String(word || "").trim().toLowerCase();
    if (!w) return;
    var old = btn ? btn.textContent : "";
    if (btn) { btn.disabled = true; btn.textContent = "朗文查询中…"; }
    try {
      var j = await api("/api/def/" + encodeURIComponent(w));
      var senses = j.senses || [];
      if (!senses.length) {
        toast("朗文没收录 “" + w + "”，可以点「手动新建」自己填");
        return;
      }
      var payload = {
        word: w, phonetic: j.phon || "", pos: senses[0].pos || "",
        meaning: senses[0].def || "", level: "考研",
        example: (senses[0].examples && senses[0].examples[0]) || "", example_zh: "",
        senses: senses.map(function (s, i) {
          return { sense_no: i + 1, pos: s.pos || "", meaning: s.def || "",
                   example: (s.examples && s.examples[0]) || "", example_zh: "" };
        }),
        synonyms: [], collocations: []
      };
      await api("/api/word", { method: "POST", body: JSON.stringify(payload) });
      S.atlasIds = {}; S.atlasPool = null; S.azCounts = null;
      S.overview = null;
      toast("已把 “" + w + "” 建好，正在生成它的词群图");
      var target = "#/atlas/" + encodeURIComponent(w);
      if (location.hash === target) renderAtlas(w);
      else location.hash = target;
    } catch (e) {
      if (/已存在/.test(e.message || "")) {
        S.atlasIds = {}; S.atlasPool = null; S.azCounts = null;
        renderAtlas(w);
      } else {
        toast(e.message || "补全失败，可以点「手动新建」自己填");
      }
    } finally {
      if (btn) { btn.disabled = false; btn.textContent = old; }
    }
  }

  /* 新建弹窗的预填：从图上点进来的词，直接把词名填好 */
  async function openEditPrefill(word) {
    await openEdit();
    var qi = document.getElementById("qWord");
    if (qi) {
      qi.value = String(word || "");
      qi.focus();
      qi.setSelectionRange(qi.value.length, qi.value.length);
    }
  }

  /* 词群图布局辅助：把同一类关系收成“一束”，而不是按 90° 撒满一圈 */
  function _angDist(a, b) {
    var d = Math.abs(((a - b) % 360 + 360) % 360);
    return d > 180 ? 360 - d : d;
  }
  // n 个节点、想用 gap 度间距，但整束总跨度不超过 maxSpan
  function clusterGap(n, gap, maxSpan) {
    if (n <= 1) return 0;
    return Math.min(gap, maxSpan / (n - 1));
  }
  // 给一束找方向的老办法（按角度避让）已被 paintAtlas 里的 placeCluster 取代：
  // 光比角度会漏掉"半径不同但圆压在一起"的情况，现在改成按像素距离判。

  function paintAtlas(w) {
    var card = document.getElementById("atlasCard");
    if (!card) return;
    var W = 1000, H = 600, cx = W / 2, cy = 300, KY = 0.82;
    var CIRCLED = "①②③④⑤⑥";
    var nodes = [{ key: "c", label: w.word, type: "center", r: 30, wid: w.id, meta: w.phonetic || "" }];
    var edges = [];
    var senses = (w.senses || []).slice(0, 6);
    var collos = (w.collocations || []).slice(0, 8);
    var usedCollo = {};
    var drawn = {};                       // 已画过的单词，避免同一词出现两次
    var synDegs = [];                     // 已经占用的角度（义项 + 近义扇形），形近/反向要躲开
    /* —— 占位表：按画布上的真实像素判断两个节点（含下方那行文字）会不会叠在一起 ——
       只比角度不够用：搭配（紫）挂在义项后面 34°/54°、半径 206/248，跟形近束的枝节点
       （238）几乎共线，光看角度就以为不冲突，实际是两个圆压在一起（abroad 就是这样）。
       所以改成把每个已画节点的坐标记下来，新的束按平面距离挑落点。 */
    var occ = [];
    function _xyOf(deg, rad) {
      var a = (deg * Math.PI) / 180;
      return { x: cx + Math.cos(a) * rad, y: cy + Math.sin(a) * rad * KY };
    }
    function _tw(s) {
      // 标签估宽：中文按 11.5px、西文按 6.2px（12px 字号），不这么分，
      // "②不受限制的；专制的"这种长义项会被低估一半，搭配压上去也测不出来
      var t = String(s || ""), w = 0;
      for (var i = 0; i < t.length; i++) w += t.charCodeAt(i) > 255 ? 11.5 : 6.2;
      return w;
    }
    // k：这一束整体缩小的比例（1 = 原大小）。形近特别多的词（over 34 个）要缩字才放得下，
    // 缩了以后标签更窄、行高更小，占位也得跟着缩，不然明明能放的位置会被判成打架。
    function _take(deg, rad, r, label, at, abv, k) {
      k = k || 1;
      var p = at || _xyOf(deg, rad);
      occ.push({ x: p.x, y: p.y, r: r, w: _tw(label) * k, a: !!abv, h: 12 * k });
    }
    function _clash(deg, rad, r, label, abv, k) {
      k = k || 1;
      var p = _xyOf(deg, rad);
      var lw = _tw(label) * k;
      var t0 = abv ? p.y - r - 20 * k : p.y + r + 5 * k;   // 标签文字框的上下沿
      var t1 = t0 + 12 * k;
      for (var i = 0; i < occ.length; i++) {
        var o = occ[i];
        var dx = p.x - o.x, dy = p.y - o.y;
        if (Math.sqrt(dx * dx + dy * dy) < r + o.r + 10 * k) return true;
        var ow = o.w;
        var o0 = o.a ? o.y - o.r - 20 : o.y + o.r + 5;
        var o1 = o0 + (o.h || 12);
        if (Math.abs(dx) < (lw + ow) / 2 + 4 * k && t0 < o1 && o0 < t1) return true;   // 文字框 x 文字框
        var ny = Math.max(Math.min(o.y, t1), t0);                                   // 文字框 × 对方圆
        var nx = Math.max(Math.min(o.x, p.x + lw / 2), p.x - lw / 2);
        if (Math.sqrt((nx - o.x) * (nx - o.x) + (ny - o.y) * (ny - o.y)) < o.r + 7 * k) return true;
        // 对方的文字框 × 我的圆（对称检查：abroad 的 study abroad 长标签就是这样压到「形近」上的）
        var oy2 = Math.max(Math.min(p.y, o1), o0);
        var ox2 = Math.max(Math.min(p.x, o.x + ow / 2), o.x - ow / 2);
        if (Math.sqrt((ox2 - p.x) * (ox2 - p.x) + (oy2 - p.y) * (oy2 - p.y)) < r + 7 * k) return true;
      }
      return false;
    }
    /* 中心到这个点的连线会不会穿过别的节点：
       through 的 working through 正好压在①的射线上，连线从①的圆里穿过去，
       看上去就像它挂在①下面。光比圆点距离是查不出来的。 */
    function _segBad(deg, rad, r, fx, fy) {
      var p = _xyOf(deg, rad);
      var x0 = (fx === undefined ? cx : fx), y0 = (fy === undefined ? cy : fy);
      var vx = p.x - x0, vy = p.y - y0;
      var L = Math.sqrt(vx * vx + vy * vy);
      if (!L) return false;
      // 中心那个大球也是障碍（它不在 occ 里，单独算）
      var tc = ((cx - x0) * vx + (cy - y0) * vy) / (L * L);
      if (tc > 0.18 && tc < 0.9) {
        var mqx = x0 + vx * tc, mqy = y0 + vy * tc;
        if (Math.sqrt((cx - mqx) * (cx - mqx) + (cy - mqy) * (cy - mqy)) < 30 + r + 8) return true;
      }
      for (var i = 0; i < occ.length; i++) {
        var o = occ[i];
        var t = ((o.x - x0) * vx + (o.y - y0) * vy) / (L * L);
        if (t < 0.18 || t > 0.9) continue;
        var qx = x0 + vx * t, qy = y0 + vy * t;
        if (Math.sqrt((o.x - qx) * (o.x - qx) + (o.y - qy) * (o.y - qy)) < o.r + r + 9) return true;
        var o0 = o.a ? o.y - o.r - 20 : o.y + o.r + 5;
        if (Math.abs(o.x - qx) < o.w / 2 + 6 && qy > o0 - 4 && qy < o0 + 16) return true;
      }
      return false;
    }
    function _angDiff(a, b) {
      return Math.abs(((a - b) % 360 + 540) % 360 - 180);
    }
    /* 给一束（枝节点 + n 个词）挑落点：先试首选方向，再左右微挪，最后才换方向；
       全都打架就取冲突最少那个，至少不会整束压在一起 */
    function placeCluster(n, gapMax, spanMax, bases, rHub, rWord, radHub, radWord, labels) {
      var gap = clusterGap(n, gapMax, spanMax);
      var best = bases[0], bestBad = 1e9;
      var offs = [0, -8, 8, -16, 16];
      for (var b = 0; b < bases.length; b++) {
        for (var s = 0; s < offs.length; s++) {
          var anchor = bases[b] + offs[s];
          var bad = _clash(anchor, radHub, rHub, "枝") ? 3 : 0;
          // 整束压在某条义项的射线上，看上去就像“这一束属于这个义项”，
          // 所以先按角度躲开义项方向，再按像素躲开具体节点
          for (var q = 0; q < synDegs.length; q++) {
            if (_angDiff(anchor, synDegs[q]) < 40) { bad += 4; break; }
          }
          for (var i = 0; i < n; i++) {
            if (_clash(anchor + (i - (n - 1) / 2) * gap, radWord, rWord, labels[i])) bad += 1;
          }
          if (bad === 0) return { anchor: anchor, gap: gap, bad: 0 };
          if (bad < bestBad) { bestBad = bad; best = anchor; }
        }
      }
      return { anchor: best, gap: gap, bad: bestBad };
    }

    var senseDegs = [];
    if (senses.length) {
      // 义项的位置：1 个摆正上方；2 个并排摆在正上方一带；
      // 3 个及以上才绕中心铺满一圈。
      // 2 个义项时不能再绕一圈 —— 那样第二个正好落在正下方，被形近那束围在中间，
      // 看起来就像它被归进了形近（sound 的「②香甜的」压在一堆 -ound 里就是这个原因）。
      var nS = senses.length;
      var base0 = -90;
      senses.forEach(function (s, i) {
        // 两个义项时左右各退 60°（-150 / -30），不是原来的 ±30（-120 / -60）：
        // 义项本身隔 60°，下面各挂一串近义，两串扇形必然叠在一起（handle 的
        // accomplish / achieve 就是这么压上的）。退到 ±60 之后两边各有 120° 可用。
        var deg = nS === 2 ? (base0 - 60 + 120 * i) : (base0 + (360 / nS) * i);
        senseDegs[i] = deg;
        var key = "s" + i;
        var sLabel = (CIRCLED[i] || (i + 1) + ".") + cut(s.meaning, 13);
        nodes.push({ key: key, label: sLabel, type: "sense", r: 16, deg: deg,
                     rad: 165, wid: w.id, senseIdx: i });
        _take(deg, 165, 16, sLabel);
        synDegs.push(deg);          // 义项自己的方向也登记，形近/反向束要避开
        edges.push({ a: "c", b: key, type: "sense" });

        // 近义 / 阅读替换 / 同类：一个义项最多摆 12 个，严格同义优先，剩下的位置留给另外两类。
        // 间距随数量自适应，跨度上限 110°，再多就只在侧栏列（图上不硬塞，免得字叠字）
        var KIND_TYPE = { synonym: "syn", replace: "replace", category: "category" };
        var KIND_RANK = { synonym: 0, replace: 1, category: 2 };
        var synTotalN = (s.synonyms || []).length;   // 这一义项的近义/替换总量（截断前）
        var syns = (s.synonyms || []).slice().sort(function (a, b) {
          return (KIND_RANK[a.kind] === undefined ? 9 : KIND_RANK[a.kind]) -
                 (KIND_RANK[b.kind] === undefined ? 9 : KIND_RANK[b.kind]);
        }).slice(0, 12);
        var nY = syns.length;
        var drawList = [];
        syns.forEach(function (sy) {
          var low = String(sy.syn_word || "").toLowerCase();
          if (!low || drawn[low]) return;   // 同一近义词不重复画
          drawn[low] = 1;
          drawList.push(sy);
        });
        // 这一束能占多少角度：义项多了各自收窄，两个义项时左右各一半，
        // 不然两束扇形压在同一片弧上，字就成一团（handle 的「处理」和「完成；实现」）
        var fanSpan = nS <= 1 ? 168 : (nS === 2 ? 104 : Math.min(110, (360 / nS) * 0.7));
        /* 一内一外两圈交替摆。原来只隔 12°，268 环上弦长才 50 多像素，
           两个 10 个字母的词（约 62px）并排一定连成长串，handle 一屏 11 个近义就糊了。
           现在 268 环文字朝下、300 环文字朝上，圈间错开 32px，每圈内部隔得开，
           只要词不一样长就不会压到别人身上。 */
        /* 近义改成按标签宽度排：等角度排的话，5 个字母的 account 和
           13 个字母的 consequential 占一样宽，长词必然压到隔壁那个点上。
           先量宽度算角度，超出扇形就少画几个（右侧栏本来就把全部近义列出来了）。
           统一摆在 272 环、文字朝下：一内一外交错时，外圈那行文字正好落在内圈的点上，
           全库体检里 3397 处「圆点压文字」就是这么来的。 */
        var yR = 272, yD2R = Math.PI * yR / 180;
        var yLabels = drawList.map(function (sy) { return cut(sy.syn_word, 14); });
        var yWs = yLabels.map(function (t) { return _tw(t); });
        // 两个点之间至少要隔 56px：左右两侧那块圆弧几乎是竖着排的，
        // 弦长 47px 时下一个点正好落在上一个词的字上（claw 的 paw / nail）。
        var yStepPx = function (q) {
          return Math.max(56, (yWs[q - 1] + yWs[q]) / 2 + 16);
        };
        var ySpanFor = function (n) {
          var t = 0;
          for (var q = 1; q < n; q++) t += yStepPx(q) / (Math.PI * yR / 180);
          return t;
        };
        var yKeep = drawList.length;
        while (yKeep > 1 && ySpanFor(yKeep) > fanSpan) yKeep--;
        var yOff = [0];
        for (var yq = 1; yq < yKeep; yq++) {
          yOff.push(yOff[yq - 1] + yStepPx(yq) / (Math.PI * yR / 180));
        }
        var yMid = (yOff[yKeep - 1] || 0) / 2;
        var yUsed = {};
        for (var yj = 0; yj < yKeep; yj++) {
          var ySyn = drawList[yj];
          var yKey = "y" + i + "_" + yj;
          var yType = KIND_TYPE[ySyn.kind] || "syn";
          var yDeg = deg + (yOff[yj] - yMid);
          synDegs.push(yDeg);
          yUsed[String(ySyn.syn_word || "").toLowerCase()] = 1;
          nodes.push({ key: yKey, label: yLabels[yj], type: yType, r: 11,
                       deg: yDeg, rad: yR, wid: 0, word: ySyn.syn_word,
                       meta: ySyn.syn_meaning || "", senseIdx: i });
          _take(yDeg, yR, 11, yLabels[yj], null, false);
          edges.push({ a: key, b: yKey, type: yType });
        }
        /* 没摆上图的近义/替换要给个「＋N」角标：原来 12 个截到 4 个也不吭声，
           用户会以为 attest 的「购买」只有 purchase 一个说法。角标挂在义项射线上，
           点它等于点义项 —— 右侧「关系清单」里本来就是全量，不用另开弹窗。 */
        var shownLow = {};
        for (var ys = 0; ys < yKeep; ys++) shownLow[String(drawList[ys].syn_word || "").toLowerCase()] = 1;
        var hidSyns = (s.synonyms || []).filter(function (sy) {
          var low = String(sy.syn_word || "").toLowerCase();
          return low && !shownLow[low];
        });
        if (hidSyns.length) {
          var hidTip = hidSyns.slice(0, 5).map(function (x) { return x.syn_word; }).join("、") +
                       (hidSyns.length > 5 ? "…" : "");
          var moreDeg = null, moreRad = 0;
          var tailOff = yKeep ? (yOff[yKeep - 1] - yMid) : 0;
          var moreCands = [
            [deg + tailOff + 12, yR], [deg - tailOff - 12, yR],
            [deg + fanSpan / 2 + 14, 240], [deg - fanSpan / 2 - 14, 240]
          ];
          for (var mc = 0; mc < moreCands.length; mc++) {
            if (!_clash(moreCands[mc][0], moreCands[mc][1], 11, "＋" + hidSyns.length, false, 1)) {
              moreDeg = moreCands[mc][0]; moreRad = moreCands[mc][1]; break;
            }
          }
          if (moreDeg !== null) {
            var moreKey = "yMore" + i;
            nodes.push({ key: moreKey, label: "＋" + hidSyns.length, type: "sense", r: 11,
                         deg: moreDeg, rad: moreRad, wid: 0, word: "", senseIdx: i,
                         more: hidSyns.length,
                         meta: "还有 " + hidSyns.length + " 个没上图：" + hidTip + "（点此定位右侧清单看全部）" });
            _take(moreDeg, moreRad, 11, "＋" + hidSyns.length, null, false);
            edges.push({ a: key, b: moreKey, type: KIND_TYPE[hidSyns[0].kind] || "syn" });
          }
        }
        // 这条义项下没画出来的近义（含替换、同类）也算"已出现"，
        // 免得它们在后面的反向近义里以粉色重复出现、把关系类型显示错
        (s.synonyms || []).forEach(function (sy) {
          var low = String(sy.syn_word || "").toLowerCase();
          if (low) drawn[low] = 1;
        });
        /* 搭配（紫）不再在这里落子，整词统一到义项循环之后摆成一簇，见下面的 planC 一段 */
      });

      /* 搭配（紫）：整词打成一簇，不再各贴各的义项。
         用户口径（trip）：trip over 属于「绊倒」，但和 business trip / round trip
         挨在一起更好认——紫色节点自己成片，比每条严格贴着自己的义项更好读。
         做法的关键在"锚定方向"：取有搭配的那几个义项的向量加权平均，
         所以只有①有搭配的词（abandon）平均出来就是①的方向，和以前完全一致；
         trip 这种①有两条、②有一条的，簇心落在①②之间，三个紫连成一片。
         簇内按义项顺序排、每条仍连到自己的义项，归属关系没被抹掉。 */
      var planC = [];
      senses.forEach(function (s, i) {
        collos.filter(function (c) { return c.sense_id === s.id; }).slice(0, 2)
          .forEach(function (c) { planC.push({ c: c, si: i }); });
      });
      if (planC.length) {
        var nC = planC.length;
        var cLabels = planC.map(function (p) { return cut(p.c.phrase, 15); });
        // 节点多的时候把间距收窄，免得整簇跨度超过 80° 跨到画布另一侧去
        var spreadC = nC <= 1 ? 0 : Math.min(30, 100 / (nC - 1));   // 15 个字母的短语约 93px 宽，22° 只有 80px，会叠；放到 30° 起步
        var vx = 0, vy = 0;
        planC.forEach(function (p) {
          var d = senseDegs[p.si] * Math.PI / 180;
          vx += Math.cos(d); vy += Math.sin(d);
        });
        var anchorC = (Math.abs(vx) < 1e-6 && Math.abs(vy) < 1e-6)
          ? senseDegs[planC[0].si]
          : Math.atan2(vy, vx) * 180 / Math.PI;
        var offsC = [0];
        // 最多偏 42°：再大就整簇飘到隔壁义项背后，看着像挂错了
        for (var sd = 18; sd <= 42; sd += 12) offsC.push(sd, -sd);
        // 半径由内向外一层层试，实在放不下才转角
        var radsC = [232, 250, 268, 286, 302];
        var baseC = null, radC = 232, bestC = 1e9;
        for (var oi = 0; oi < offsC.length; oi++) {
          for (var ri = 0; ri < radsC.length; ri++) {
            var bTry = anchorC + offsC[oi], badC = 0;
            for (var ci = 0; ci < nC; ci++) {
              var cDegTry = bTry + (ci - (nC - 1) / 2) * spreadC;
              if (_clash(cDegTry, radsC[ri], 9, cLabels[ci])) badC += 2;
              // 连线从这条搭配所属的义项出发，不能从别的节点里穿过去
              var sPos = _xyOf(senseDegs[planC[ci].si], 165);
              if (_segBad(cDegTry, radsC[ri], 9, sPos.x, sPos.y)) badC += 3;
            }
            if (badC < bestC) { bestC = badC; baseC = bTry; radC = radsC[ri]; }
            if (bestC === 0) break;
          }
          if (bestC === 0) break;
        }
        if (baseC === null) baseC = anchorC + 20;   // 挤到没地方：贴着簇心方向硬放
        planC.forEach(function (p, j) {
          usedCollo[p.c.id] = 1;
          var k = "p" + j;
          var pDeg = baseC + (j - (nC - 1) / 2) * spreadC;
          var nd = { key: k, label: cLabels[j], type: "collo", r: 9,
                     deg: pDeg, rad: radC, wid: 0,
                     word: p.c.phrase, senseIdx: p.si };
          nodes.push(nd);
          p.node = nd;
          _take(pDeg, radC, 9, cLabels[j]);
          edges.push({ a: "s" + p.si, b: k, type: "collo" });
        });
      }
    } else {
      // 没有义项的词（词表来源的普通词）：形近词当近义、词缀当搭配，撑起骨架
      var sims = (w.similar || []).slice(0, 5);
      sims.forEach(function (s, i) {
        drawn[String(s.word).toLowerCase()] = 1;
        var sDeg = -90 + (360 / Math.max(sims.length, 3)) * i;
        nodes.push({ key: "y0_" + i, label: s.word, type: "similar", r: 11,
                     deg: sDeg, rad: 220,
                     wid: s.word_id || 0, word: s.word, meta: s.meaning || "" });
        _take(sDeg, 220, 11, s.word);
        edges.push({ a: "c", b: "y0_" + i, type: "similar" });
      });
      var afs = (w.affixes || []).slice(0, 3);
      afs.forEach(function (a, i) {
        var aDeg = -50 + i * 30;
        nodes.push({ key: "p0_" + i, label: a.affix, type: "collo", r: 9,
                     deg: aDeg, rad: 250, wid: 0, meta: a.meaning || "" });
        _take(aDeg, 250, 9, a.affix);
        edges.push({ a: "c", b: "p0_" + i, type: "collo" });
      });
    }

    // 形近词：全部聚成一束挂在左下（避开顶部义项扇形）。
    // 结构照搬绿色那层：中心 →「形近」枝节点 → 各词沿同一段小弧排开，
    // 不再每个词按 90° 撒一圈，那样会有一个正好压在近义弧上挡住别人
    // 左侧 180° 固定摆着橙色的主题枢纽，形近/反向两束要绕开它
    // 先把"位置固定 / 已定"的点占上（主题枢纽在左侧 180°、游离搭配在两侧），
    // 形近和反向两束才知道要躲哪儿，而不是只躲绿色近义
    var themeNames = (w.theme && w.theme.name)
      ? (w.theme.names || String(w.theme.name).split(",")).filter(Boolean) : [];
    themeNames.forEach(function (t, i) {
      var dy = themeNames.length === 1 ? 0 : (i - (themeNames.length - 1) / 2) * 76;
      _take(0, 0, 20, t, { x: 228, y: 300 + dy });
    });
    /* 没挂义项的搭配：自己结成一束（「搭配」枝节点 + 各条短语），
       不贴任何义项，也不跟义项走同一条射线——否则连线从义项圆里穿过去，
       看上去就像这条搭配挂在那个义项下面（through 的 working through 就是这样）。 */
    var freePlan = null;
    var freeCollos = collos.filter(function (c) { return !usedCollo[c.id] && !c.sense_id; }).slice(0, 6);
    if (freeCollos.length) {
      var fLabels = freeCollos.map(function (c) { return cut(c.phrase, 15); });
      var nF = freeCollos.length;
      var fR = 300, fD2R = Math.PI * fR / 180;
      var fOff = [0], fSum = 0;
      for (var fq2 = 1; fq2 < nF; fq2++) {
        fSum += Math.max(20, ((_tw(fLabels[fq2 - 1]) + _tw(fLabels[fq2])) / 2 + 18) / fD2R);
        fOff.push(fSum);
      }
      for (var fo = 0; fo < nF; fo++) fOff[fo] -= fSum / 2;
      // 候选方位：左上 / 右上 / 上下两侧……都试，不在义项射线上就优先
      var fBases = [150, 30, 205, -25, 125, 55, 170, 10, 190, -10];
      var fBest = null, fBestBad = 1e9;
      for (var fb = 0; fb < fBases.length; fb++) {
        var bAng = fBases[fb], badF = 0;
        for (var sd = 0; sd < senseDegs.length; sd++) {
          if (_angDiff(bAng, senseDegs[sd]) < 34) { badF += 5; break; }
        }
        if (_angDiff(bAng, 90) < 40) badF += 4;            // 下方留给形近束
        if (_clash(bAng, 238, 13, "搭配")) badF += 3;
        if (_segBad(bAng, 238, 13)) badF += 3;
        for (var fk = 0; fk < nF; fk++) {
          var fd = bAng + fOff[fk];
          if (_clash(fd, fR, 9, fLabels[fk])) badF += 2;
          if (_segBad(fd, fR, 9)) badF += 2;
        }
        if (badF < fBestBad) { fBestBad = badF; fBest = bAng; }
        if (badF === 0) break;
      }
      freePlan = { base: fBest, offs: fOff, rad: fR };
      _take(fBest, 238, 13, "搭配");
      for (var ft = 0; ft < nF; ft++) _take(fBest + fOff[ft], fR, 9, fLabels[ft]);
    }
    var simsAll = (w.similar || []).filter(function (x) {
      var k = String(x.word || "").toLowerCase();
      return k && !drawn[k];
    });
    // 镜像词排到最前：它们是这一束里最该先看见的几个（倒读成词），
    // 落在束的起点位置，跟普通拼写形近自然分开；sort 是稳定的，其余相对顺序不变
    simsAll.sort(function (a, b) {
      var am = String(a.reason || "").indexOf("镜像词") === 0 ? 0 : 1;
      var bm = String(b.reason || "").indexOf("镜像词") === 0 ? 0 : 1;
      return am - bm;
    });
    // 形近多到一屏排不下时，点「＋N」换下一批：这里按页把顺序轮转一下再排
    var simPage = (S.atlasSim && S.atlasSim.wid === w.id) ? (S.atlasSim.page || 0) : 0;
    if (simPage && simsAll.length) {
      simPage = simPage % simsAll.length;
      simsAll = simsAll.slice(simPage).concat(simsAll.slice(0, simPage));
    }
    // 形近是双向关系，数据里两头都写全（out / care / east 这种短词能到二十几个，
    // over 更狠，34 个、个个 8–11 个字母）。以前写死只画 4 个，其余收进「＋N」。
    // 现在沿下方几条弧一个词一个词往前铺：每个词按自己标签的实际宽度找落点，
    // 撞了就往同侧滑一点，绕开枝节点、义项扇和主题球；一条弧铺满换里面一条；
    // 几条基准方向各试一遍取画得最多的。这样还放不完，就把这一束整体缩小
    // （12px → 10.1px → 8.6px）重排一遍，直到全部摊开，一个都不收。
    var SIM_HUB_R = 238;
    var simPlan = null;
    if (simsAll.length) {
      var simFill = function (arcs, hubDeg, placed, usedIdx, cnt, rw, k) {
        arcs.forEach(function (rad) {
          var sd = { R: hubDeg, L: hubDeg }, sw = { R: 26 * k, L: 26 * k };
          var D2R = Math.PI * rad / 180;
          simsAll.forEach(function (sx, si) {
            if (usedIdx[si]) return;
            var lab = sx.word, wNow = _tw(lab) * k;
            var first = (cnt % 2 === 0) ? "R" : "L", second = first === "R" ? "L" : "R";
            var deg = null;
            [first, second].forEach(function (side) {
              if (deg !== null) return;
              var sgn = side === "R" ? 1 : -1;
              var d = sd[side] + sgn * ((sw[side] + wNow) / 2 + 14 * k) / D2R;
              for (var tr = 0; tr < 42; tr++) {
                if (d > 171 || d < 9) return;
                if (!_clash(d, rad, rw, lab, false, k)) { deg = d; sd[side] = d; sw[side] = wNow; return; }
                d += sgn * 1.2;
              }
            });
            if (deg === null) return;              // 这一圈这个位置放不下，留给后面的词 / 下一圈
            _take(deg, rad, rw, lab, null, false, k);
            placed.push({ sx: sx, si: si, deg: deg, rad: rad });
            usedIdx[si] = 1;
            cnt++;
          });
        });
        return cnt;
      };
      var SIM_TIERS = [{ k: 1, rw: 10 }, { k: 0.84, rw: 8 }, { k: 0.72, rw: 7 }];
      // 形近只有几个（thought 这种 6 个）就别挤在正下方一小段：按整个下半圈均分摆开，
      // 每个词先落均分点，撞了左右各退一步挪开，画布左右两侧的空白也就用上了。
      var simSpread = function (placed, usedIdx, rw, k) {
        var n = simsAll.length;
        if (n < 2) return;
        var half = Math.min(81, 22 + 14 * (n - 1));
        var lo = 90 - half, hi = 90 + half, step = (hi - lo) / (n - 1);
        for (var si = 0; si < n; si++) {
          if (usedIdx[si]) continue;
          var lab = simsAll[si].word;
          var b0 = hi - step * si, deg = null, rr = 300;
          for (var off = 0; off <= 40 && deg === null; off += 2) {
            var cands = off ? [b0 - off, b0 + off] : [b0];
            for (var ci = 0; ci < cands.length && deg === null; ci++) {
              var d = cands[ci];
              if (d < lo || d > hi) continue;
              var RAD3 = [300, 254, 210];
              for (var ri = 0; ri < RAD3.length; ri++) {
                if (!_clash(d, RAD3[ri], rw, lab, false, k)) { deg = d; rr = RAD3[ri]; break; }
              }
            }
          }
          if (deg === null) continue;
          _take(deg, rr, rw, lab, null, false, k);
          placed.push({ sx: simsAll[si], si: si, deg: deg, rad: rr });
          usedIdx[si] = 1;
        }
      };
      var best = null;
      for (var ti = 0; ti < SIM_TIERS.length; ti++) {
        var TK = SIM_TIERS[ti].k, TRW = SIM_TIERS[ti].rw, tBest = null;
        [90, 84, 96, 78, 102, 72, 108].forEach(function (hb) {
          if (_clash(hb, SIM_HUB_R, 13, "形近", false, TK)) return;
          var before = occ.length;
          _take(hb, SIM_HUB_R, 13, "形近", null, false, TK);
          var placed = [], usedIdx = {};
          if (simsAll.length <= 10) simSpread(placed, usedIdx, TRW, TK);
          simFill([300, 254, 210], hb, placed, usedIdx, placed.length, TRW, TK);
          if (placed.length < simsAll.length) simFill([336, 296], hb, placed, usedIdx, placed.length, TRW, TK);
          occ.length = before;                      // 试完先撤占位，只落实最后选中的那套
          if (!tBest || placed.length > tBest.placed.length) tBest = { hub: hb, placed: placed };
        });
        if (!tBest) continue;
        tBest.k = TK; tBest.rw = TRW;
        best = tBest;
        if (tBest.placed.length >= simsAll.length) break;   // 这一档就全放下了，不用再缩
      }
      if (best && best.placed.length) {
        var simK = best.k, simRW = best.rw;
        var simStart = occ.length;
        var redo = function () {
          occ.length = simStart;                    // 只重排形近这一层，前面的义项 / 近义占位不动
          _take(best.hub, SIM_HUB_R, 13, "形近", null, false, simK);
          best.placed.forEach(function (p) { _take(p.deg, p.rad, simRW, p.sx.word, null, false, simK); });
        };
        redo();
        var restN = simsAll.length - best.placed.length;
        // 缩到最小还剩下几个（极罕见），照旧收在「＋N」里，点它换下一批
        var plusDeg = null, plusRad = 300;
        for (var att = 0; att < 6 && restN > 0 && best.placed.length; att++) {
          var lastP = best.placed[best.placed.length - 1];
          var sgn2 = lastP.deg >= best.hub ? 1 : -1;
          var D2Rl = Math.PI * lastP.rad / 180;
          var pd = lastP.deg + sgn2 * ((_tw(lastP.sx.word) * simK + 30 * simK) / 2 + 12 * simK) / D2Rl;
          if (pd >= 9 && pd <= 171 && !_clash(pd, lastP.rad, simRW, "＋" + restN, false, simK)) {
            plusDeg = pd; plusRad = lastP.rad;
            break;
          }
          best.placed.pop();
          restN++;
          redo();
        }
        if (restN > 0 && plusDeg === null) {
          // 兜底：贴在枝节点正下方，那里通常还空着
          [176, 150, 128].forEach(function (rr) {
            if (plusDeg === null && !_clash(best.hub, rr, simRW, "＋" + restN, false, simK)) { plusDeg = best.hub; plusRad = rr; }
          });
        }
        simPlan = { base: best.hub, placed: best.placed, n: best.placed.length, k: simK, rw: simRW,
                    plus: restN, plusDeg: plusDeg, plusRad: plusRad };
      }
    }
    if (simPlan) {
      var simFS = Math.round(1200 * simPlan.k) / 100;   // 12 / 10.08 / 8.64
      nodes.push({ key: "smHub", label: "形近", type: "similar", r: 13,
                   deg: simPlan.base, rad: SIM_HUB_R });
      edges.push({ a: "c", b: "smHub", type: "similar" });
      simPlan.placed.forEach(function (p, i) {
        var sx = p.sx;
        drawn[String(sx.word).toLowerCase()] = 1;
        var smKey = "sm" + i;
        nodes.push({ key: smKey, label: sx.word, type: "similar", r: simPlan.rw,
                     fs: simPlan.k < 1 ? simFS : 0,
                     deg: p.deg, rad: p.rad, wid: sx.word_id || 0, word: sx.word,
                     // 镜像词（倒读成词）也是形近，但关系是「字母顺序反过来」，
                     // 给它多画一圈虚线，跟普通形近区分开
                     mirror: String(sx.reason || "").indexOf("镜像词") === 0 ? 1 : 0,
                     meta: sx.split ? sx.split.formula : (sx.meaning || ""),
                     split: sx.split ? sx.split.formula : "" });
        edges.push({ a: "smHub", b: smKey, type: "similar" });
      });
      if (simPlan.plus > 0 && simPlan.plusDeg !== null) {
        nodes.push({ key: "smMore", label: "＋" + simPlan.plus, type: "similar", r: simPlan.rw,
                     fs: simPlan.k < 1 ? simFS : 0,
                     deg: simPlan.plusDeg, rad: simPlan.plusRad, wid: 0, word: "",
                     more: simPlan.plus,
                     meta: "点一下看下一批（共 " + simsAll.length + " 个形近词）" });
        _take(simPlan.plusDeg, simPlan.plusRad, simPlan.rw, "＋" + simPlan.plus, null, false, simPlan.k);
        edges.push({ a: "smHub", b: "smMore", type: "similar" });
      }
    }
    // 记住这一页的翻页状态：只有真的折叠了才给「＋N」留翻页入口
    S.atlasSim = (simPlan && simPlan.plus)
      ? { wid: w.id, total: simsAll.length, page: simPage, drawn: simPlan.n }
      : null;

    // 反向近义：同样聚成一束挂在右下，中心 →「反向」枝节点 → 各词
    var inbs = (w.inbound || []).filter(function (x) {
      var k = String(x.word || "").toLowerCase();
      return k && !drawn[k];
    });
    if (inbs.length) {
      var inLabels = inbs.map(function (x) { return x.word; });
      var inPlace = placeCluster(inbs.length, 14, 96,
        [42, 54, 30], 13, 10, 238, 296, inLabels);
      var inAnchor = inPlace.anchor, inGap = inPlace.gap;
      nodes.push({ key: "inHub", label: "反向", type: "inbound", r: 13,
                   deg: inAnchor, rad: 238 });
      _take(inAnchor, 238, 13, "反向");
      edges.push({ a: "c", b: "inHub", type: "inbound" });
      inbs.forEach(function (x, i) {
        drawn[String(x.word).toLowerCase()] = 1;
        var key = "in" + i;
        var inDeg = inAnchor + (i - (inbs.length - 1) / 2) * inGap;
        var inRad = 296 + (i % 2) * 30;          // 同形近束：一圈排不下就内外交错
        var inAbv = (i % 2) === 1;
        nodes.push({ key: key, label: x.word, type: "inbound", r: 10,
                     deg: inDeg, rad: inRad, abv: inAbv, wid: x.id || 0, word: x.word,
                     meta: x.syn_meaning || x.meaning || "" });
        _take(inDeg, inRad, 10, x.word, null, inAbv);
        edges.push({ a: "inHub", b: key, type: "inbound" });
      });
    }

    /* 搭配修位：形近 / 反向两束是在搭配之后才落的，它们可能正好压在
       某条搭配的连线上（room / subject 就是）。到这里所有节点都定了，再给每条搭配
       重找一次位置：连线不穿节点、标签不碰别人。 */
    planC.forEach(function (p, j) {
      var nd = p.node;
      if (!nd) return;
      var sPos = _xyOf(senseDegs[p.si], 165);
      if (!_segBad(nd.deg, nd.rad, 9, sPos.x, sPos.y)) return;
      var radPool = [215, 232, 250, 268, 286, 302, 318];
      var done = false;
      for (var dd = -64; dd <= 64 && !done; dd += 4) {
        for (var rr = 0; rr < radPool.length && !done; rr++) {
          var cand = (nd.deg + dd + 360) % 360, radd = radPool[rr];
          if (_clash(cand, radd, 9, nd.label)) continue;
          if (_segBad(cand, radd, 9, sPos.x, sPos.y)) continue;
          nd.deg = cand; nd.rad = radd;
          _take(cand, radd, 9, nd.label);
          done = true;
        }
      }
    });

    // 没挂义项的搭配：「搭配」枝节点 → 各条短语，独立成一束
    if (freePlan) {
      nodes.push({ key: "cHub", label: "搭配", type: "collo", r: 13,
                   deg: freePlan.base, rad: 238 });
      edges.push({ a: "c", b: "cHub", type: "collo" });
      freeCollos.forEach(function (c, i) {
        var k = "pc" + i;
        nodes.push({ key: k, label: cut(c.phrase, 15), type: "collo", r: 9,
                     deg: freePlan.base + freePlan.offs[i], rad: freePlan.rad,
                     wid: 0, word: c.phrase, meta: c.meaning || "" });
        edges.push({ a: "cHub", b: k, type: "collo" });
      });
    }

    function _clashAt(p, r, label, abv) {
      // 和 _clash 一样的判断，只是坐标直接给（话题枢纽用固定坐标，不是极坐标）
      var lw = _tw(label);
      var t0 = abv ? p.y - r - 20 : p.y + r + 5;
      var t1 = t0 + 12;
      for (var i = 0; i < occ.length; i++) {
        var o = occ[i];
        var dx = p.x - o.x, dy = p.y - o.y;
        if (Math.sqrt(dx * dx + dy * dy) < r + o.r + 12) return true;
        var o0 = o.a ? o.y - o.r - 20 : o.y + o.r + 5;
        var o1 = o0 + 12;
        if (Math.abs(dx) < (lw + o.w) / 2 + 6 && t0 < o1 && o0 < t1) return true;
      }
      return false;
    }

    // 第 5 类关系：同主题（按文章题材归类）。挂在图左侧外圈，是话题枢纽而不是近义词，
    // 所以用橙色、比近义/形近都大一号，点一下进话题词群页。
    // 位置不再写死 x=228：左边那圈也摆着近义词（chief 的 major 就被「政治与外交」压住过），
    // 这里先试原位，撞了就上下挪、再往里挪，实在没地方才放回原位。
    var themeUse = 0;
    themeNames.forEach(function (t, i) {
      var key = "th" + i;
      var dy = themeNames.length === 1 ? 0 : (i - (themeNames.length - 1) / 2) * 76;
      var spot = null;
      var YS = [0, -78, 78, -156, 156, -234, 234];
      var XS = [228, 204, 252, 180];
      for (var yi = 0; yi < YS.length && !spot; yi++) {
        for (var xi = 0; xi < XS.length; xi++) {
          var pt = { x: XS[xi], y: 300 + dy + YS[yi] };
          if (pt.y < 62 || pt.y > 545) continue;
          if (_clashAt(pt, 20, t, false)) continue;
          spot = pt; break;
        }
      }
      if (!spot) spot = { x: 228, y: 300 + dy };
      nodes.push({ key: key, label: t, type: "theme", r: 20, wid: 0, fixed: true,
                   themeName: t, x: spot.x, y: spot.y });
      _take(0, 0, 20, t, spot, false);
      edges.push({ a: "c", b: key, type: "theme" });
      themeUse++;
    });

    // 关系太少时给一个"补关系"入口节点，避免图空着（挑一个没被占的方向）
    if (nodes.length < 4) {
      var addDeg = 90;
      var addCand = [90, 60, 120, 40, 140, 20, 160];
      for (var qa = 0; qa < addCand.length; qa++) {
        if (!_clash(addCand[qa], 214, 13, "＋ 补关系")) { addDeg = addCand[qa]; break; }
      }
      nodes.push({ key: "add", label: "＋ 补关系", type: "add", r: 13, deg: addDeg, rad: 214, wid: 0 });
      _take(addDeg, 214, 13, "＋ 补关系");
      edges.push({ a: "c", b: "add", type: "add" });
    }

    var pos = {};
    nodes.forEach(function (n) {
      if (n.type === "center") { n.x = cx; n.y = cy; pos[n.key] = n; return; }
      if (n.fixed) { pos[n.key] = n; return; }   // 话题枢纽固定摆在左侧，不参与环形计算
      var rad = (n.deg * Math.PI) / 180;
      n.x = cx + Math.cos(rad) * n.rad;
      n.y = cy + Math.sin(rad) * n.rad * KY;
      pos[n.key] = n;
    });
    var byKey = {};
    nodes.forEach(function (n) { byKey[n.key] = n; });

    /* 标签自动避让：固定把文字摆在点的正下方，肯定会碰到隔壁那个点（左右两侧的
       近义径向排列、长词、中文话题名都是这么压上去的）。这里给每个标签一圈候选位置，
       从正下方开始逆时针找第一个不压任何点、也不压已经放好的标签的位置。 */
    (function placeLabels() {
      var circles = nodes.map(function (n) {
        return { x: n.x - n.r, y: n.y - n.r, w: n.r * 2, h: n.r * 2 };
      });
      var placed = [];
      var hitRect = function (rc) {
        var i, o;
        for (i = 0; i < placed.length; i++) {
          o = placed[i];
          if (rc.x < o.x + o.w + 4 && o.x < rc.x + rc.w + 4 &&
              rc.y < o.y + o.h + 4 && o.y < rc.y + rc.h + 4) return true;
        }
        for (i = 0; i < circles.length; i++) {
          o = circles[i];
          if (rc.x < o.x + o.w + 4 && o.x < rc.x + rc.w + 4 &&
              rc.y < o.y + o.h + 4 && o.y < rc.y + rc.h + 4) return true;
        }
        return false;
      };
      var DEGS = [90, 270, 60, 120, 45, 135, 25, 155, 0, 180, 70, 110, 30, 150, 15, 165];
      nodes.forEach(function (n) {
        var w = _tw(n.label);
        var cands = [];
        [n.r + 15, n.r + 27, n.r + 40, n.r + 56, n.r + 74].forEach(function (dist) {
          DEGS.forEach(function (dg) {
            var a = dg * Math.PI / 180;
            cands.push({ dx: Math.cos(a) * dist, dy: Math.sin(a) * dist });
          });
        });
        var best = null, cell = 0, bestOver = 1e9;
        for (var ci = 0; ci < cands.length; ci++) {
          var rc = { x: n.x + cands[ci].dx - w / 2, y: n.y + cands[ci].dy - 11, w: w, h: 15 };
          if (rc.x < 6 || rc.x + rc.w > W - 6 || rc.y < 6 || rc.y + rc.h > H - 6) continue;
          if (!hitRect(rc)) { best = cands[ci]; break; }
          var over = 0;
          for (var pj = 0; pj < placed.length; pj++) {
            var oj = placed[pj];
            var ox = Math.min(rc.x + rc.w, oj.x + oj.w) - Math.max(rc.x, oj.x);
            var oy = Math.min(rc.y + rc.h, oj.y + oj.h) - Math.max(rc.y, oj.y);
            if (ox > 0 && oy > 0) over += ox * oy;
          }
          if (over < bestOver) { bestOver = over; best = cands[ci]; }
        }
        if (!best) best = { dx: 0, dy: n.r + 15 };
        n.lx = best.dx; n.ly = best.dy;
        placed.push({ x: n.x + best.dx - w / 2, y: n.y + best.dy - 11, w: w, h: 15 });
      });
    })();

    var COLORS = { center: "#5aa9ff", sense: "#e7c561", syn: "#3ee08f", collo: "#b697ff",
                   similar: "#45d6e8", inbound: "#f58ab8", add: "#6c8cae", theme: "#ff9f43",
                   replace: "#2fd6a8", category: "#8aa7d6" };
    var svg = '<svg viewBox="0 0 ' + W + " " + H + '" preserveAspectRatio="xMidYMid meet">' +
      "<defs>" +
        '<radialGradient id="tgCore" cx="50%" cy="50%" r="50%">' +
          '<stop offset="0%" stop-color="#8fd0ff"/><stop offset="60%" stop-color="#3f8ef0"/>' +
          '<stop offset="100%" stop-color="#1b4f96"/></radialGradient>' +
        '<filter id="tgGlow" x="-80%" y="-80%" width="260%" height="260%">' +
          '<feGaussianBlur stdDeviation="6" result="b"/>' +
          "<feMerge><feMergeNode in=\"b\"/><feMergeNode in=\"SourceGraphic\"/></feMerge></filter>" +
      "</defs>";

    // 背景雷达环 + 十字参考线
    [165, 205, 240, 272, 302, 324].forEach(function (r) {
      svg += '<ellipse class="tg-ring" cx="' + cx + '" cy="' + cy + '" rx="' + r + '" ry="' + (r * KY).toFixed(1) + '"/>';
    });
    svg += '<line class="tg-axis" x1="' + (cx - 340) + '" y1="' + cy + '" x2="' + (cx + 340) + '" y2="' + cy + '"/>' +
      '<line class="tg-axis" x1="' + cx + '" y1="' + (cy - 268) + '" x2="' + cx + '" y2="' + (cy + 268) + '"/>';

    // 四角 HUD 括号 + 角标文字
    [[34, 30, 1, 1], [W - 34, 30, -1, 1], [34, H - 30, 1, -1], [W - 34, H - 30, -1, -1]].forEach(function (c) {
      svg += '<path class="tg-corner" d="M' + (c[0] + 26 * c[2]) + " " + c[1] +
        " L" + c[0] + " " + c[1] + " L" + c[0] + " " + (c[1] + 26 * c[3]) + '"/>';
    });
    svg += '<text class="tg-hud-txt" x="64" y="42">RELATION MAP · ' + esc(String(w.word || "").toUpperCase()) + "</text>" +
      '<text class="tg-hud-txt right" x="' + (W - 64) + '" y="42">' + esc(w.phonetic || "—") +
      " · " + (w.level || "考研") + "</text>";

    // 连线：二次贝塞尔，略微外扩
    edges.forEach(function (e) {
      var a = byKey[e.a], b = byKey[e.b];
      if (!a || !b) return;
      var mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      var dx = b.x - a.x, dy = b.y - a.y;
      var len = Math.sqrt(dx * dx + dy * dy) || 1;
      var qx = mx + (-dy / len) * len * 0.16;
      var qy = my + (dx / len) * len * 0.16;
      svg += '<path class="tg-edge ' + e.type + '" d="M' + a.x.toFixed(1) + " " + a.y.toFixed(1) +
        " Q" + qx.toFixed(1) + " " + qy.toFixed(1) + " " + b.x.toFixed(1) + " " + b.y.toFixed(1) + '"/>';
    });

    // 节点：用 g 的 translate 定位，圆与文字都相对 (0,0) 画，缩放时不会跑偏
    nodes.forEach(function (n) {
      var c = COLORS[n.type];
      var label = n.label;
      svg += '<g class="tg-node ' + n.type + '" transform="translate(' + n.x.toFixed(1) + " " + n.y.toFixed(1) + ')"' +
        ' data-key="' + n.key + '" data-wid="' + (n.wid || 0) + '" data-sense="' + (n.senseIdx == null ? "" : n.senseIdx) + '"' +
        ' data-theme="' + esc(n.themeName || "") + '"' +
        ' data-word="' + esc(n.word || "") + '">';
      if (n.type === "center") {
        svg += '<circle class="tg-halo" r="' + (n.r + 16) + '"/>' +
          '<circle class="tg-core" r="' + n.r + '" fill="url(#tgCore)" filter="url(#tgGlow)"/>';
      } else {
        svg += '<circle class="tg-halo" r="' + (n.r + 9) + '"/>' +
          '<circle r="' + n.r + '" fill="' + c + '" filter="url(#tgGlow)"/>';
        // 镜像词额外套一圈虚线：字形几乎一样、只是倒过来读，值得单独看一眼
        if (n.mirror) svg += '<circle class="tg-mirror-ring" r="' + (n.r + 5) + '"/>';
      }
      // 标签默认在节点正下方；近义节点交错时，退到外圈的那些翻到上方，避免两行文字连读
      svg += '<text x="' + (n.lx || 0).toFixed(1) + '" y="' + (n.ly || (n.r + 15)).toFixed(1) + '"' +
        (n.fs ? ' style="font-size:' + n.fs + 'px;stroke-width:2.6px"' : "") + '>' + esc(label) + "</text>";
      // 一个词包着另一个词时（legend 里的 end），悬停给出拆法，图上不加字免得挤
      if (n.split) svg += "<title>" + esc(label + " = " + n.split) + "</title>";
      svg += "</g>";
    });
    svg += "</svg>";

    var legend =
      '<div class="atlas-legend">' +
        '<span><i style="background:#5aa9ff"></i>中心词</span>' +
        '<span><i style="background:#e7c561"></i>义项（一词多义）</span>' +
        '<span><i style="background:#3ee08f"></i>近义（可互换）</span>' +
        '<span><i style="background:#2fd6a8"></i>阅读替换</span>' +
        '<span><i style="background:#8aa7d6"></i>同类词</span>' +
        '<span><i style="background:#b697ff"></i>搭配</span>' +
        '<span><i style="background:#45d6e8"></i>形近</span>' +
        '<span><i class="mir"></i>镜像词（虚线圈）</span>' +
        '<span><i style="background:#f58ab8"></i>反向近义</span>' +
        '<span><i style="background:#ff9f43"></i>同主题（话题）</span>' +
        '<span class="tip">点任意单词节点 → 进它自己的词群图 · 点义项 → 定位右侧 · 点「＋N」→ 换下一批形近词 · 悬停高亮相邻</span>' +
      "</div>";

    card.innerHTML = svg + legend;
    var hud = document.getElementById("atlasHud");
    if (hud) {
      var totalS = (w.senses || []).length;
      hud.textContent = "NODES " + nodes.length + " · EDGES " + edges.length +
        " · SENSES " + senses.length + (totalS > senses.length ? "/" + totalS : "") +
        " · " + String(w.word || "").toUpperCase();
    }

    // 悬停高亮相邻 + 点击动作
    var svgEl = card.querySelector("svg");
    var near = {};
    svgEl.querySelectorAll(".tg-node").forEach(function (g) {
      var key = g.dataset.key;
      near[key] = { key: 1 };
      edges.forEach(function (e) {
        if (e.a === key) near[key][e.b] = 1;
        if (e.b === key) near[key][e.a] = 1;
      });
      g.addEventListener("mouseenter", function () {
        svgEl.querySelectorAll(".tg-node").forEach(function (x) {
          x.classList.toggle("dim", !near[key][x.dataset.key]);
        });
        svgEl.querySelectorAll(".tg-edge").forEach(function (p, i) {
          var e = edges[i];
          p.classList.toggle("dim", !e || (e.a !== key && e.b !== key));
        });
      });
      g.addEventListener("mouseleave", function () {
        svgEl.querySelectorAll(".tg-node").forEach(function (x) { x.classList.remove("dim"); });
        svgEl.querySelectorAll(".tg-edge").forEach(function (p) { p.classList.remove("dim"); });
      });
      g.addEventListener("click", function () {
        var cls = g.getAttribute("class") || "";
        if (cls.indexOf("center") >= 0) { openWord(w.id); return; }
        if (cls.indexOf("sense") >= 0) {
          var idx = g.dataset.sense;
          var row = document.querySelector('.sense-row[data-i="' + idx + '"]');
          if (row) {
            row.scrollIntoView({ block: "nearest", behavior: "smooth" });
            row.classList.add("flash");
            setTimeout(function () { row.classList.remove("flash"); }, 1200);
          }
          return;
        }
        if (cls.indexOf("add") >= 0) { openEdit(w.id); return; }
        // 点「＋N」：换下一批形近词（一屏排不下的那部分）
        if (g.dataset.key === "smMore" && S.atlasSim && S.atlasSim.total) {
          S.atlasSim.page = (S.atlasSim.page + Math.max(1, S.atlasSim.drawn)) % S.atlasSim.total;
          paintAtlas(w);
          return;
        }
        // 话题枢纽：进这个话题的全部词
        if (cls.indexOf("theme") >= 0) {
          var tn = g.dataset.theme || "";
          if (tn) location.hash = "#/theme/" + encodeURIComponent(tn);
          return;
        }
        // 近义 / 搭配：都是"词"，点一下进它自己的词群图（词库没有的会进补全页）
        var word = g.dataset.word || "";
        if (word) { goAtlas(word); return; }
        var i2 = g.dataset.sense;
        var r2 = document.querySelector('.sense-row[data-i="' + i2 + '"]');
        if (r2) {
          r2.classList.add("flash");
          setTimeout(function () { r2.classList.remove("flash"); }, 1200);
        }
      });
    });
  }

  /* 右侧「一词多义 / 关系清单」面板：既是结构展示，也是编辑入口 */
  function paintAtlasSide(w) {
    var side = document.getElementById("atlasSide");
    if (!side) return;
    var senses = w.senses || [];
    var synTotal = 0, replTotal = 0, catTotal = 0, colloTotal = 0;
    senses.forEach(function (s) {
      (s.synonyms || []).forEach(function (x) {
        var kd = x.kind || "synonym";
        if (kd === "replace") replTotal++;
        else if (kd === "category") catTotal++;
        else synTotal++;
      });
    });
    colloTotal = (w.collocations || []).length;

    // 侧栏也按类型分开说：同义能直接换，替换词是阅读里的同义替换，同类词只是同一个语义场
    var rows = senses.map(function (s, i) {
      var nSyn = 0, nRep = 0, nCat = 0;
      (s.synonyms || []).forEach(function (x) {
        var kd = x.kind || "synonym";
        if (kd === "replace") nRep++;
        else if (kd === "category") nCat++;
        else nSyn++;
      });
      var KIND_ORDER = { syn: 0, replace: 1, category: 2 };
      var syns = (s.synonyms || []).slice().sort(function (a, b) {
        var ka = a.kind === "replace" ? "replace" : a.kind === "category" ? "category" : "syn";
        var kb = b.kind === "replace" ? "replace" : b.kind === "category" ? "category" : "syn";
        return KIND_ORDER[ka] - KIND_ORDER[kb];
      }).map(function (x) {
        var cls = x.kind === "replace" ? "replace" : x.kind === "category" ? "category" : "syn";
        var tag = cls === "replace" ? '<em class="chip-k">换</em>'
                : cls === "category" ? '<em class="chip-k">类</em>' : "";
        return '<a class="s-chip ' + cls + '" data-w="' + esc(x.syn_word) + '" title="' +
          esc(cls === "replace" ? "阅读里常用来替换" : cls === "category" ? "同类词，同一语义场" : "同义，可互换") +
          '">' + esc(x.syn_word) + tag + "</a>";
      }).join("");
      var cos = (w.collocations || []).filter(function (c) { return c.sense_id === s.id; })
        .map(function (c) {
          return '<a class="s-chip collo" data-w="' + esc(c.phrase) + '">' + esc(cut(c.phrase, 16)) + "</a>";
        }).join("");
      return '<div class="sense-row" data-i="' + i + '">' +
        '<div class="sr-head"><b>' + ("①②③④⑤⑥".charAt(i) || i + 1) + "</b>" +
          '<span class="sr-pos">' + esc(shortPos(s.pos) || "—") + "</span>" +
          '<span class="sr-cnt">近义 ' + nSyn +
            (nRep ? " · 替换 " + nRep : "") +
            (nCat ? " · 同类 " + nCat : "") + " · 搭配 " +
          (w.collocations || []).filter(function (c) { return c.sense_id === s.id; }).length + "</span></div>" +
        '<div class="sr-mean">' + esc(s.meaning) + "</div>" +
        (syns ? '<div class="sr-line">' + syns + "</div>" : "") +
        (cos ? '<div class="sr-line">' + cos + "</div>" : "") +
      "</div>";
    }).join("") || '<div class="side-empty">这个词还没有义项，点「编辑词群」补上</div>';

    // 形近 / 反向近义：图上画不下的也在这里列出，点一下就能跳过去
    // 只给侧栏这份拷贝排序，w.similar 本身不动——图上分支位置还按原来的组内顺序画
    var byWord = function (a, b) { return String(a.word).localeCompare(String(b.word), "en"); };
    var simChips = (w.similar || []).slice().sort(byWord).map(function (x) {
      return '<a class="s-chip sim" data-w="' + esc(x.word) + '">' + esc(x.word) + "</a>";
    }).join("");

    var inChips = (w.inbound || []).slice().sort(byWord).map(function (x) {
      return '<a class="s-chip inb" data-w="' + esc(x.word) + '">' + esc(x.word) + "</a>";
    }).join("");
    var relBlock = (simChips || inChips)
      ? '<div class="side-title">关联词 · 通向其他词群图</div>' +
        '<div class="rel-box">' +
          (simChips ? '<div class="rel-line"><span class="rl-t">形近</span>' + simChips + "</div>" : "") +
          (inChips ? '<div class="rel-line"><span class="rl-t">反向近义</span>' + inChips + "</div>" : "") +
        "</div>"
      : "";

    // 第 5 类关系：同主题。话题名可以点，同话题的十几个高频词也能直接跳过去。
    // 一个词挂两个话题时按话题分两行列（farmer 的「农业与畜牧」不能推荐一排总统）
    var thBlock = "";
    if (w.theme && w.theme.name) {
      var thNames = (w.theme.names || String(w.theme.name).split(",")).filter(Boolean);
      var thGroups = w.theme.groups || [];
      var thChips = function (arr) {
        // 后端按频次挑出最相关的若干个，展示时再按字母序排一遍——挑得准，找起来也方便
        return (arr || []).slice().sort(function (a, b) {
          return String(a.word).localeCompare(String(b.word), "en");
        }).map(function (x) {
          return '<a class="s-chip theme" data-w="' + esc(x.word) + '" title="' +
            esc(x.word + " · " + (x.meaning || "")) + '">' + esc(x.word) + "</a>";
        }).join("");
      };
      var thRows;
      if (thGroups.length > 1) {
        thRows = thGroups.map(function (g) {
          return '<div class="rel-line"><span class="rl-t">' + esc(g.name) + " · " +
            fmt(g.total) + "</span>" + thChips(g.words) + "</div>";
        }).join("");
      } else {
        var thChips1 = thChips(w.theme.words);
        thRows = thChips1
          ? '<div class="rel-line"><span class="rl-t">同话题</span>' + thChips1 + "</div>" : "";
      }
      thBlock = '<div class="side-title">同主题 · 第 5 类关系</div>' +
        '<div class="rel-box theme-box">' +
          '<div class="rel-line"><span class="rl-t">话题</span>' +
            thNames.map(function (t) {
              return '<a class="s-chip theme" data-theme="' + esc(t) + '">' + esc(t) + "</a>";
            }).join("") +
            '<em class="rl-n">共 ' + fmt(w.theme.total) + " 词</em></div>" +
          thRows +
        "</div>";
    }

    side.innerHTML =
      '<div class="side-head">' +
        '<div class="sh-word">' + esc(w.word) + "</div>" +
        '<div class="sh-meta">' + esc(w.phonetic || "—") +
          '<span class="phbt">' +
            playBtn(w.word, "uk", "英", "英式发音") +
            playBtn(w.word, "us", "美", "美式发音") +
          "</span>" +
          '<span class="sh-lv">· ' + esc(w.level || "考研") + "</span></div>" +
      "</div>" +
      '<div class="side-stats">' +
        '<span><b>' + senses.length + "</b>义项</span>" +
        '<span><b>' + synTotal + "</b>近义</span>" +
        (replTotal ? '<span><b>' + replTotal + "</b>替换</span>" : "") +
        (catTotal ? '<span><b>' + catTotal + "</b>同类</span>" : "") +
        '<span><b>' + colloTotal + "</b>搭配</span>" +
        '<span><b>' + (w.similar || []).length + "</b>形近</span>" +
      "</div>" +
      '<div class="side-acts">' +
        '<button class="btn sm primary" data-a="edit">编辑词群</button>' +
        '<button class="btn sm" data-a="detail">词条详情</button>' +
      "</div>" +
      '<div class="side-acts">' +
        '<button class="btn sm" data-a="new">＋ 新建单词</button>' +
        '<button class="btn sm danger" data-a="del">删除此词</button>' +
      "</div>" +
      '<div class="side-title">一词多义 · 关系清单</div>' +
      '<div class="sense-list">' + rows + "</div>" +
      thBlock +
      relBlock +
      '<div class="side-note">' + (senses.length > 6 ? "图上最多画 6 个义项，其余 " + (senses.length - 6) + " 个在下面清单里看；" : "") +
        "点义项 / 节点会联动定位；「编辑词群」里可以加义项、加近义、加搭配，保存后图上立刻更新。</div>";

    side.querySelectorAll("[data-a]").forEach(function (b) {
      b.addEventListener("click", function () {
        var a = b.dataset.a;
        if (a === "edit") openEdit(w.id);
        else if (a === "detail") openWord(w.id);
        else if (a === "new") openEdit();
        else if (a === "del") deleteAtlasWord(w);
      });
    });
    side.querySelectorAll(".s-chip").forEach(function (el) {
      el.addEventListener("click", function () {
        if (el.dataset.theme) {
          location.hash = "#/theme/" + encodeURIComponent(el.dataset.theme);
          return;
        }
        if (el.dataset.w) goAtlas(el.dataset.w);
      });
    });
  }

  async function deleteAtlasWord(w) {
    if (!confirm("确定从词库里删除「" + w.word + "」吗？它的义项、近义、搭配会一起删掉，" +
                 "别的词如果把它当近义词，那条引用也会清掉，不能撤销。")) return;
    try {
      var j = await api("/api/word/" + w.id, { method: "DELETE" });
      toast("已删除 " + w.word + (j && j.cleaned ? "（连带清掉 " + j.cleaned + " 条指向它的近义引用）" : ""));
      S.atlasIds = {}; S.atlasPool = null; S.azCounts = null;
      S.overview = null; S.atlasCur = null; S.atlasWord = "";
      // 退回到"上一张看过的图"，把这个词从访问栈里摘掉；栈空了才回索引页
      var gone = String(w.word || "").trim().toLowerCase();
      S.atlasStack = (S.atlasStack || []).filter(function (x) { return x !== gone; });
      var back = S.atlasStack[S.atlasStack.length - 1];
      if (back) goAtlas(back);
      else location.hash = "#/atlas";   // 没有上一张图，才回索引页重列
    } catch (e) { toast(e.message); }
  }

  /* ------------------------------ 商城 ------------------------------ */
  async function pageMall() {
    var o = S.overview || await api("/api/overview");
    S.overview = o;
    var books = [
      ["考研词汇", fmt(o.words) + " 词 · 考纲 + 真题", "当前使用", true],
      ["四级词汇", "3201 词 · 含真题例句", "展示页", false],
      ["六级核心词汇", "3001 词 · 高频核心", "展示页", false],
      ["KET 必背词", "841 词 · 基础", "展示页", false],
      ["PET 必背词", "1442 词 · 进阶", "展示页", false],
      ["FCE 必背词", "1613 词 · 高阶", "展示页", false]
    ];
    page.innerHTML = '<div class="mall-grid">' + books.map(function (b) {
      return '<div class="mall-card' + (b[3] ? " cur" : "") + '" onclick="' + (b[3] ? "goToBook()" : "toast(\'该词书为展示页\')") + '">' +
        '<div class="t">' + b[0] + '</div><div class="d">' + b[1] + '</div><div class="p">' + b[2] + "</div></div>";
    }).join("") + "</div>";
  }
  function goToBook() { location.hash = "#/book"; }

  /* ------------------------------ 单词详情抽屉 ------------------------------ */
  function openDrawer() {
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
    scrim.classList.add("show");
  }
  function closeDrawer() {
    drawer.classList.remove("open");
    drawer.setAttribute("aria-hidden", "true");
    scrim.classList.remove("show");
  }

  async function openWord(id) {
    if (!id) return;
    openDrawer();
    drawerBody.innerHTML = '<div class="empty-line">加载中…</div>';
    try {
      var j = await api("/api/word/" + id);
      S.cur = j.word;
      renderWord(j.word);
    } catch (e) {
      drawerBody.innerHTML = '<div class="empty-line">' + esc(e.message) + "</div>";
    }
  }

  async function openWordByName(name) {
    try {
      var j = await api("/api/search?q=" + encodeURIComponent(name));
      var exact = j.items.filter(function (x) {
        return x.word.toLowerCase() === String(name).toLowerCase();
      })[0] || j.items[0];
      if (exact) openWord(exact.id);
      else toast("词库里没有 " + name);
    } catch (e) { toast(e.message); }
  }

  // ---- 发音：先走 /api/audio（有道取一次、本地缓存），失败退回浏览器自带语音 ----
  var AUDIO_CACHE = {};   // word|accent -> Audio，避免连点时反复 new

  function speakFallback(text) {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance) {
      toast("这个浏览器不支持发音");
      return;
    }
    try {
      var u = new SpeechSynthesisUtterance(text);
      u.lang = "en-US";
      u.rate = 0.9;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    } catch (e) { toast("发音失败：" + e.message); }
  }

  function playWord(text, accent) {
    var t = String(text || "").trim();
    if (!t) return;
    var key = t.toLowerCase() + "|" + (accent || "us");
    var a = AUDIO_CACHE[key];
    if (!a) {
      a = new Audio("/api/audio/" + encodeURIComponent(t) + "?accent=" + (accent || "us"));
      a.addEventListener("error", function () { speakFallback(t); });
      AUDIO_CACHE[key] = a;
    }
    try {
      if (a.readyState > 0) a.currentTime = 0;
      var p = a.play();
      if (p && p.catch) p.catch(function () { speakFallback(t); });
    } catch (e) { speakFallback(t); }
  }

  function playBtn(word, accent, label, tip, cls, stopProp) {
    return '<button class="ph-btn' + (cls ? " " + cls : "") + '" title="' + tip +
      '" data-w="' + esc(word) + '" data-a="' + accent + '" onclick="' +
      (stopProp ? "event.stopPropagation();" : "") + 'playWord(this.dataset.w,this.dataset.a)">' +
      '<svg class="ico"><use href="#i-sound"/></svg>' +
      (label ? "<b>" + label + "</b>" : "") + "</button>";
  }

  // 迷你小喇叭：用在「整块本身可点（是 button / a）」的地方，比如形近词卡、话题词卡、
  // 词根词缀词卡、阅读替换的词块。用 span 而不是 button，避免按钮套按钮的非法结构；
  // 点击由下面 document 上的捕获监听器接管，所以不会顺带触发整块的跳转。
  function spkSpan(word, accent, tip) {
    return '<span class="gspk" title="' + (tip || "点一下发音") + '" data-spk="' +
      esc(word) + '" data-a="' + (accent || "us") + '">' +
      '<svg class="ico"><use href="#i-sound"/></svg></span>';
  }
  document.addEventListener("click", function (e) {
    var s = e.target.closest ? e.target.closest(".gspk") : null;
    if (!s) return;
    e.stopPropagation();
    e.preventDefault();
    playWord(s.dataset.spk, s.dataset.a);
  }, true);

  function renderWord(w) {
    var senses = w.senses || [];
    var syns = senses.reduce(function (n, s) { return n + (s.synonyms ? s.synonyms.length : 0); }, 0);
    var html =
      '<div class="dw-title"><div><h2>' + esc(w.word) + '</h2>' +
        '<div class="ph-line"><span class="phon">' + esc(w.phonetic) + "</span>" +
          '<span class="phbt">' +
            playBtn(w.word, "uk", "英", "英式发音") +
            playBtn(w.word, "us", "美", "美式发音") +
          "</span>" +
        "</div></div>" +
        '<div style="margin-left:auto;display:flex;gap:2px">' +
          '<button class="icon-btn ' + (w.starred ? "on" : "") + '" id="starBtn" title="收藏">' +
            '<svg class="ico"><use href="#i-star"/></svg></button>' +
          '<button class="icon-btn" title="编辑" onclick="openEdit(' + w.id + ')">' +
            '<svg class="ico"><use href="#i-edit"/></svg></button>' +
        "</div>" +
      "</div>" +
      '<div class="dw-meta">' +
        (w.level ? '<span class="tag">' + esc(w.level) + "</span>" : "") +
        (w.freq ? '<span class="tag grey">真题 ' + fmt(w.freq) + " 次</span>" : "") +
        (shortPos(w.pos) ? '<span class="tag amber">' + esc(shortPos(w.pos)) + "</span>" : "") +
        '<span class="tag teal">' + senses.length + " 个义项</span>" +
        '<span class="tag grey">' + syns + " 条近义</span>" +
      "</div>" +
      '<div class="dw-core">' + esc(w.meaning) + "</div>" +
      (w.example ? '<div class="dw-ex"><b>' + esc(w.word) + "</b> " + esc(w.example) +
        (w.example_zh ? "<br>" + esc(w.example_zh) : "") + "</div>" : "");

    if (senses.length) {
      html += '<div class="dw-sec"><h4>一词多义 <em>' + senses.length + "</em></h4>" +
        senses.map(function (s) {
          var sr = (s.synonyms || []).map(function (x) {
            return '<button class="syn" data-syn="' + esc(x.syn_word) + '">' + esc(x.syn_word) +
              '<span style="font-size:10px;color:#94a8bf">' + esc(cut(x.syn_meaning, 10)) + "</span></button>";
          }).join("");
          return '<div class="sense"><div class="st">' + (shortPos(s.pos) ? '<span class="p">' + esc(shortPos(s.pos)) + "</span>" : "") +
            esc(s.meaning) + "</div>" +
            (s.example ? '<div class="sx">' + esc(s.example) + (s.example_zh ? " — " + esc(s.example_zh) : "") + "</div>" : "") +
            (sr ? '<div class="syn-row">' + sr + "</div>" : "") + "</div>";
        }).join("") + "</div>";
    }

    if (w.collocations.length) {
      html += '<div class="dw-sec"><h4>常见搭配 <em>' + w.collocations.length + "</em></h4>" +
        w.collocations.map(function (c) {
          return '<div class="collo"><b>' + esc(c.phrase) + "</b><span class=\"cm\">" + esc(c.meaning) + "</span>" +
            (c.example ? '<div style="font-size:11.5px;color:#7a8ea6;margin-top:2px">' + esc(c.example) + "</div>" : "") + "</div>";
        }).join("") + "</div>";
    }

    if (w.affixes.length) {
      html += '<div class="dw-sec"><h4>同根同缀词 <em>' + w.affixes.length + "</em></h4><div class=\"chips\">" +
        w.affixes.map(function (a) {
          var label = a.kind === "prefix" ? a.affix + "-" : a.kind === "suffix" ? "-" + a.affix : a.affix;
          return '<button class="chip" data-affix="' + a.id + '">' + esc(label) +
            '<span class="why">' + esc(a.meaning) + "</span></button>";
        }).join("") + "</div></div>";
    }

    html += '<div class="dw-sec"><h4>形近词 <em>' + w.similar.length + "</em>" +
      '<button class="btn sm" style="margin-left:auto" onclick="openEdit(' + w.id + ')">编辑</button></h4>' +
      (w.similar.length
        ? '<div class="chips">' + w.similar.map(function (s) {
            // 字面包含的（legend / agenda / gender）把拆法写在词后面；
            // 其余显示汉语意思（截到 12 字，长释义不撑破卡片），音标挪到 title
            var sm = String(s.meaning || "")
              .replace(/^(adj|adv|n|v|vt|vi|prep|conj|pron|num|art|int)\.\s*/i, "");
            var why = s.split ? s.split.formula : cut(sm, 12);
            // 镜像词（倒读成词）跟普通形近分开：虚线边 + 后面点一个「镜像」
            var isMir = String(s.reason || "").indexOf("镜像词") === 0;
            var cls = (s.split ? " " + (CN_CLASS[s.split.type] || "") : "") + (isMir ? " mir" : "");
            return '<button class="chip' + cls + '" data-name="' + esc(s.word) + '" title="' +
              esc(s.split ? s.word + " = " + s.split.formula
                          : [s.phonetic, sm].filter(Boolean).join(" · ")) + '">' +
              esc(s.word) + (why ? '<span class="why">' + esc(why) + "</span>" : "") +
              (isMir ? '<span class="why mir-tag">镜像</span>' : "") + "</button>";
          }).join("") + "</div>"
        : '<div class="empty-line">暂无同组形近词，点上方「编辑」可以添加</div>') +
      "</div>";

    html += '<div class="dw-sec"><h4>朗文英英释义</h4><div id="ldoceBox">' +
      (w.defs && w.defs.length ? renderDefs(w.defs) + defLink(w.word) :
        '<button class="btn sm" id="ldoceBtn">查询朗文（缓存优先）</button>') + "</div></div>";

    html += '<div class="dw-actions">' +
      '<button class="btn ' + (w.saved ? "" : "primary") + '" id="saveBtn">' +
        (w.saved ? "移出单词本" : "加入单词本") + "</button>" +
      '<button class="btn" id="studyBtn">标记为学习中</button></div>';

    drawerBody.innerHTML = html;

    var starBtn = document.getElementById("starBtn");
    if (starBtn) starBtn.addEventListener("click", function () { bookOp("star"); });
    var saveBtn = document.getElementById("saveBtn");
    if (saveBtn) saveBtn.addEventListener("click", function () {
      bookOp(w.saved ? "remove" : "add");
    });
    var studyBtn = document.getElementById("studyBtn");
    if (studyBtn) studyBtn.addEventListener("click", function () { bookOp("status", "learning"); });
    var ldoceBtn = document.getElementById("ldoceBtn");
    if (ldoceBtn) ldoceBtn.addEventListener("click", function () { loadDef(w.word); });

    drawerBody.querySelectorAll("[data-syn]").forEach(function (b) {
      b.addEventListener("click", function () { openWordByName(b.dataset.syn); });
    });
    drawerBody.querySelectorAll("[data-affix]").forEach(function (b) {
      b.addEventListener("click", function () {
        closeDrawer();
        S.affixTab = "root";
        location.hash = "#/affix/" + b.dataset.affix;
      });
    });
    drawerBody.querySelectorAll("[data-name]").forEach(function (b) {
      b.addEventListener("click", function () { openWordByName(b.dataset.name); });
    });
  }

  function renderDefs(defs) {
    return defs.slice(0, 5).map(function (s) {
      return '<div class="def">' + (s.pos ? '<span class="dp">' + esc(s.pos) + "</span>" : "") + esc(s.def) +
        (s.examples && s.examples.length ? '<div class="de">' + s.examples.map(esc).join("<br>") + "</div>" : "") +
        "</div>";
    }).join("");
  }

  function defLink(word, url) {
    var u = url || ("https://www.ldoceonline.com/dictionary/" +
      encodeURIComponent(String(word || "").toLowerCase().trim().replace(/\s+/g, "-")));
    return '<a class="def-link" href="' + esc(u) + '" target="_blank" rel="noopener">在朗文官网查看 ›</a>';
  }

  async function loadDef(word) {
    var box = document.getElementById("ldoceBox");
    if (!box) return;
    box.innerHTML = '<div class="empty-line">查询中…</div>';
    try {
      var j = await api("/api/def/" + encodeURIComponent(word));
      if (!j.senses.length) { box.innerHTML = '<div class="empty-line">词典暂无该词条</div>'; return; }
      box.innerHTML = (j.phon ? '<div class="def-phon">' + esc(j.phon) + "</div>" : "") +
        renderDefs(j.senses) + defLink(word, j.url) +
        '<div style="font-size:10.5px;color:#94a8bf;margin-top:4px">' +
        (j.from_cache ? "来自本地缓存" : "实时抓取，已写入缓存") + "</div>";
    } catch (e) { box.innerHTML = '<div class="empty-line">查询失败</div>'; }
  }

  async function bookOp(action, status) {
    if (!S.cur) return;
    try {
      var j = await api("/api/book", {
        method: "POST",
        body: JSON.stringify({ word_id: S.cur.id, action: action, status: status })
      });
      S.cur.saved = j.saved;
      S.cur.status = j.status;
      S.cur.starred = j.starred;
      toast(action === "remove" ? "已移出单词本" : action === "star" ? (j.starred ? "已收藏" : "已取消收藏") : "已更新");
      renderWord(S.cur);
      S.overview = null;
    } catch (e) { toast(e.message); }
  }

  /* ------------------------------ 编辑弹窗 ------------------------------ */
  /* 话题选项：按汉字拼音首字母 A–Z 排，跟单词、单词本那套字母序一个规矩。
     话题本身是 build_themes.py 生成的一整套（现在 16 个），这里只管展示顺序；
     以后新加的话题如果没写进这张表，兜底排最后、标「#」，照样能选。 */
  var TOPIC_PY = {
    "人物与传记": "R", "社会与发展": "S", "科技与人工智能": "K", "旅游与文化": "L",
    "人文与社会思想": "R", "医学与健康": "Y", "政治与外交": "Z", "金融与经济": "J",
    "地理与地貌": "D", "动物与昆虫": "D", "农业与畜牧": "N", "天气与气候": "T",
    "生态与环境": "S", "植物与植被": "Z", "光与火": "G", "天文与宇宙": "T"
  };

  async function loadTopicOptions() {
    if (S.topicOptions) return S.topicOptions;
    var j = await api("/api/themes");
    var list = (j.themes || []).map(function (t) {
      var base = t.name.split("·")[0];
      return { name: t.name, total: t.total, py: TOPIC_PY[t.name] || TOPIC_PY[base] || "#" };
    });
    list.sort(function (a, b) {
      if (a.py !== b.py) {
        if (a.py === "#") return 1;
        if (b.py === "#") return -1;
        return a.py < b.py ? -1 : 1;
      }
      return a.name.localeCompare(b.name, "zh-Hans-CN");
    });
    S.topicOptions = list;
    return list;
  }

  async function openEdit(id, preset) {
    S.editId = id ? parseInt(id, 10) : null;
    // 从话题详情进来新建词条：直接展开手动填写，话题勾选默认带上本话题
    S.manualAdd = !!(preset && preset.fromTheme);
    var w = null;
    if (S.editId) {
      try {
        w = (await api("/api/word/" + S.editId)).word;
      } catch (e) { toast(e.message); return; }
    }
    try { await loadTopicOptions(); } catch (e) { /* 话题拿不到就不显示选择器，不影响改词 */ }
    var presetThemes = (preset && preset.themes) || [];
    var presetFrom = (preset && preset.fromTheme) || "";
    S.edit = w ? normalizeEdit(w) : {
      word: "", phonetic: "", pos: "", meaning: "", level: "考研",
      example: "", example_zh: "", themes: presetThemes,
      senses: [{ pos: "", meaning: "", example: "", example_zh: "" }],
      synonyms: [], collocations: [], similar: [], similarGroup: null
    };
    if (w && presetThemes.length) S.edit.themes = presetThemes.slice();
    S.edit.fromTheme = presetFrom;
    // 记下打开弹窗时的话题，保存时只有真改过才提交——
    // 不然每点一次保存都把这词标成「手工指定」，以后重算话题它就不跟着变了
    S.edit._themes0 = (S.edit.themes || []).slice();
    // 形近词同理：弹窗里列的是「手工组 + 按拼写补的」合集，没动弹窗就提交，
    // 会把拼写补出来的那些真写进组里（本来没有组的词还会凭空长出一个组）
    S.edit._sim0 = (S.edit.similar || []).map(function (x) { return String(x.word || "").toLowerCase(); });
    document.getElementById("modalTitle").textContent = w ? "编辑单词 · " + w.word : "新增单词";
    document.getElementById("modal").classList.add("open");
    renderEdit();
  }

  function normalizeEdit(w) {
    var senses = (w.senses || []).map(function (s, i) {
      return { sense_no: s.sense_no || i + 1, pos: s.pos || "", meaning: s.meaning || "", example: s.example || "", example_zh: s.example_zh || "" };
    });
    var synonyms = [];
    (w.senses || []).forEach(function (s, i) {
      (s.synonyms || []).forEach(function (x) {
        // meaning 用这条近义自己的（x.meaning），别拿义项释义顶替：
        // 以前用 s.meaning，一保存就把「能力」改写成义项的「能力；本领」
        synonyms.push({ sense_no: s.sense_no || i + 1, meaning: x.meaning || "",
                        syn_word: x.syn_word, syn_meaning: x.syn_meaning,
                        kind: x.kind || "synonym" });
      });
    });
    (w.orphan_synonyms || []).forEach(function (x) {
      // 以前没挂义项的近义，后端保存时一律挂到①，下拉里也就直接显示①，
      // 免得“显示①、存进去却是空的”这种对不上
      synonyms.push({ sense_no: (w.senses && w.senses.length) ? String(w.senses[0].sense_no || 1) : "",
                      meaning: x.meaning || "", syn_word: x.syn_word,
                      syn_meaning: x.syn_meaning, kind: x.kind || "synonym" });
    });
    var senseNoById = {};
    (w.senses || []).forEach(function (s, i) { senseNoById[s.id] = s.sense_no || i + 1; });
    return {
      word: w.word, phonetic: w.phonetic || "", pos: w.pos || "", meaning: w.meaning || "",
      level: w.level || "", example: w.example || "", example_zh: w.example_zh || "",
      themes: ((w.theme && (w.theme.names || String(w.theme.name || "").split(","))) || [])
        .filter(Boolean),
      senses: senses.length ? senses : [{ sense_no: 1, pos: "", meaning: "", example: "", example_zh: "" }],
      synonyms: synonyms,
      collocations: (w.collocations || []).map(function (c) {
        return { sense_no: c.sense_id && senseNoById[c.sense_id] ? senseNoById[c.sense_id] : "",
                 phrase: c.phrase || "", meaning: c.meaning || "",
                 example: c.example || "", example_zh: c.example_zh || "" };
      }),
      similar: (function () {
        var seen = {}, out = [];
        (w.similar || []).forEach(function (x) {
          var k = String(x.word || "").toLowerCase();
          if (!k || seen[k]) return;
          seen[k] = 1;
          out.push({ word: x.word || "", phonetic: x.phonetic || "", pos: x.pos || "", meaning: x.meaning || "" });
        });
        return out;
      })(),
      similarGroup: (w.similar && w.similar[0] && w.similar[0].group_id) || null,
      similarGroups: w.similar_group_ids || []
    };
  }

  function closeModal() {
    document.getElementById("modal").classList.remove("open");
    S.edit = null;
    S.editId = null;
    S.manualAdd = false;
    S.writing = null;
    S.syn = null;
    S.themeForm = null;
  }

  /* 新增模式：从朗文自动补全（音标/词性/英英释义/例句/义项），搜不到报错 */
  async function quickAddFromLdoce() {
    var inp = document.getElementById("qWord");
    var w = inp ? inp.value.trim() : "";
    if (!w) { toast("请先输入单词"); return; }
    w = w.toLowerCase();
    var btn = document.querySelector('#modalBody .modal-actions .primary');
    if (btn) { btn.disabled = true; btn.textContent = "朗文查询中…"; }
    try {
      var j = await api("/api/def/" + encodeURIComponent(w));
      var senses = j.senses || [];
      if (!senses.length) {
        toast("朗文词典未收录 “" + w + "”，请检查拼写");
        return;
      }
      var payload = {
        word: w, phonetic: j.phon || "", pos: senses[0].pos || "",
        meaning: senses[0].def || "", level: "考研",
        example: (senses[0].examples && senses[0].examples[0]) || "", example_zh: "",
        senses: senses.map(function (s, i) {
          return { sense_no: i + 1, pos: s.pos || "", meaning: s.def || "",
                   example: (s.examples && s.examples[0]) || "", example_zh: "" };
        }),
        synonyms: [], collocations: []
      };
      var res = await api("/api/word", { method: "POST", body: JSON.stringify(payload) });
      toast("已从朗文自动补全并添加 “" + w + "”（" + senses.length + " 个义项）");
      closeModal();
      S.overview = null;
      if (document.getElementById("bookCard")) { S.book.page = 1; loadBook(); }
      openWord(res.id);
    } catch (e) {
      if (/已存在/.test(e.message || "")) {
        closeModal();
        toast("“" + w + "” 已经在词库里了，直接打开它的词群图");
        S.atlasIds = {}; S.atlasPool = null; S.azCounts = null;
        var target = "#/atlas/" + encodeURIComponent(w);
        if (location.hash === target) renderAtlas(w);
        else location.hash = target;
      } else {
        toast(e.message || "自动补全失败，请重试");
      }
    }
    finally {
      if (btn) { btn.disabled = false; btn.textContent = "自动补全并添加"; }
    }
  }

  function expandManualAdd() {
    S.manualAdd = true;
    renderEdit();
  }

  function renderEdit() {
    var e = S.edit;
    var body = document.getElementById("modalBody");
    // 新增模式：只需填单词，其余自动从朗文词典补全
    if (!S.editId && !S.manualAdd) {
      body.innerHTML =
        '<div class="form-grid">' +
          '<div class="field full"><label>单词 *（必填）</label>' +
            '<input id="qWord" value="' + esc(e.word) + '" placeholder="如 access / accent，回车或点按钮自动补全"></div>' +
        '</div>' +
        '<div class="quick-note">点「自动补全并添加」后：音标、词性、英英释义、例句、一词多义将自动从朗文当代词典（ldoceonline.com）抓取并入库；词典搜不到会提示错误，不会写入。</div>' +
        '<div class="modal-actions"><button class="btn" onclick="closeModal()">取消</button>' +
          '<button class="btn" onclick="expandManualAdd()">手动填写</button>' +
          '<button class="btn primary" onclick="quickAddFromLdoce()">自动补全并添加</button></div>';
      var qi = document.getElementById("qWord");
      qi.focus();
      qi.addEventListener("keydown", function (ev) { if (ev.key === "Enter") quickAddFromLdoce(); });
      return;
    }
    body.innerHTML =
      '<div class="form-grid">' +
        field("单词 *", "word", e.word, "如 access") +
        field("音标", "phonetic", e.phonetic, "如 /ˈækses/") +
        field("词性", "pos", shortPos(e.pos),
          shortPos(e.pos) ? "如 n. / v. / adj."
            : (e.pos ? esc("留空即保留原语义类别「" + e.pos + "」") : "如 n. / v. / adj.")) +
        field("等级", "level", e.level, "如 考研") +
        '<div class="field full"><label>核心释义 *</label><input data-f="meaning" value="' + esc(e.meaning) + '" placeholder="如 通道；使用权；访问"></div>' +
        '<div class="field full"><label>例句</label><input data-f="example" value="' + esc(e.example) + '" placeholder="Students have access to the library."></div>' +
        '<div class="field full"><label>例句翻译</label><input data-f="example_zh" value="' + esc(e.example_zh) + '" placeholder="学生可以使用图书馆。"></div>' +
      "</div>" +
      '<div class="sub-head"><h4>话题分类 <span class="sub-tip">可多选，按拼音首字母排；词群图上会连到这些橙色话题，一个都不选就是不打题材标签</span></h4></div>' +
      '<div class="topic-pick" id="topicPick"></div>' +
      '<div class="sub-head"><h4>一词多义</h4><button class="btn sm" onclick="addSense()">+ 加义项</button></div>' +
      '<div id="senseRows"></div>' +
      '<div class="sub-head"><h4>一义多词（近义词）<span class="sub-tip">按义项释义自动配，也可以自己填</span></h4>' +
        '<span class="rh-acts"><button class="btn sm" onclick="matchAllSenses()">按释义全部匹配</button>' +
        '<button class="btn sm" onclick="addSyn()">+ 加近义词</button></span></div>' +
      '<div id="synRows"></div>' +
      '<div class="sub-head"><h4>常见搭配</h4><button class="btn sm" onclick="addCollo()">+ 加搭配</button></div>' +
      '<div id="colloRows"></div>' +
      '<div class="sub-head"><h4>形近词 <span class="sub-tip">' + simTip(e) +
        '</span></h4><button class="btn sm" onclick="addSim()">+ 加形近词</button></div>' +
      '<div id="simRows"></div>' +
      '<div class="modal-actions"><button class="btn" onclick="closeModal()">取消</button>' +
        '<button class="btn primary" onclick="saveEdit()">保存到数据库</button></div>';

    body.querySelectorAll("[data-f]").forEach(function (inp) {
      inp.addEventListener("input", function () { S.edit[inp.dataset.f] = inp.value; });
    });
    var tp = document.getElementById("topicPick");
    if (tp) {
      // 容器只建一次，点击用委托，重画时不用反复绑事件
      tp.addEventListener("click", function (ev) {
        var b = ev.target.closest(".tp-chip");
        if (!b) return;
        var n = b.dataset.t;
        var i = S.edit.themes.indexOf(n);
        if (i >= 0) S.edit.themes.splice(i, 1); else S.edit.themes.push(n);
        renderTopicPick();
      });
      renderTopicPick();
    }
    renderEditRows();
  }

  function renderTopicPick() {
    var box = document.getElementById("topicPick");
    if (!box) return;
    var picked = (S.edit && S.edit.themes) || [];
    var opts = S.topicOptions || [];
    if (!opts.length) {
      box.innerHTML = '<span class="tp-empty">话题列表没取到，先不管它也能保存</span>';
      return;
    }
    box.innerHTML = opts.map(function (t) {
      var on = picked.indexOf(t.name) >= 0;
      return '<button type="button" class="tp-chip' + (on ? " on" : "") +
        '" data-t="' + esc(t.name) + '" title="' + esc(t.name + " · " + fmt(t.total) + " 词") + '">' +
        '<i>' + esc(t.py) + "</i>" + esc(t.name) + "</button>";
    }).join("");
  }

  function simTip(e) {
    var n = (e.similarGroups || []).length;
    if (!n) return "还没有组，保存时新建";
    if (n > 1) return "散布在 " + n + " 个组，保存后统一归到 #" + e.similarGroups[0];
    return "同组 #" + e.similarGroups[0] + "，成员共享";
  }

  function field(label, key, val, ph) {
    return '<div class="field"><label>' + label + '</label><input data-f="' + key + '" value="' + esc(val) +
      '" placeholder="' + ph + '"></div>';
  }

  function renderEditRows() {
    var e = S.edit;
    var sr = document.getElementById("senseRows");
    sr.innerHTML = e.senses.map(function (s, i) {
      return '<div class="row-box" data-i="' + i + '"><div class="rh"><span>义项 ' + (i + 1) +
        '</span><span class="rh-acts">' +
        '<button class="mini-match" onclick="matchSense(' + i + ')" title="按这个义项的释义，从全库找同义说法">匹配近义</button>' +
        '<button class="icon-btn" onclick="delSense(' + i + ')"><svg class="ico" style="width:13px;height:13px"><use href="#i-close"/></svg></button>' +
        '</span></div>' +
        '<input data-k="pos" value="' + esc(shortPos(s.pos)) + '" placeholder="' +
          (s.pos && !shortPos(s.pos) ? esc("留空即保留「" + cut(s.pos, 14) + "」") : "词性，如 adj.") + '">' +
        '<input data-k="meaning" value="' + esc(s.meaning) + '" placeholder="释义 *，如 免疫的">' +
        '<input data-k="example" value="' + esc(s.example) + '" placeholder="例句">' +
        '<input data-k="example_zh" value="' + esc(s.example_zh) + '" placeholder="例句翻译"></div>';
    }).join("");
    bindRows(sr, "senses");

    var yr = document.getElementById("synRows");
    if (!e.synonyms.length) {
      yr.innerHTML = '<div style="font-size:11.5px;color:var(--muted);margin-bottom:8px">暂无近义词，点右上角添加</div>';
    } else {
      yr.innerHTML = e.synonyms.map(function (s, i) {
        return '<div class="row-box" data-i="' + i + '"><div class="rh"><span>近义词 ' + (i + 1) +
          '</span><button class="icon-btn" onclick="delSyn(' + i + ')"><svg class="ico" style="width:13px;height:13px"><use href="#i-close"/></svg></button></div>' +
          '<input data-k="syn_word" value="' + esc(s.syn_word) + '" placeholder="近义词 *，如 resistant">' +
          '<input data-k="syn_meaning" value="' + esc(s.syn_meaning) + '" placeholder="近义词释义，如 adj. 抵抗的">' +
          senseSel(s.sense_no, false) + "</div>";
      }).join("");
      bindRows(yr, "synonyms");
    }

    var cr = document.getElementById("colloRows");
    if (!e.collocations.length) {
      cr.innerHTML = '<div style="font-size:11.5px;color:var(--muted);margin-bottom:8px">暂无搭配，点右上角添加</div>';
    } else {
      cr.innerHTML = e.collocations.map(function (c, i) {
        return '<div class="row-box" data-i="' + i + '"><div class="rh"><span>搭配 ' + (i + 1) +
          '</span><button class="icon-btn" onclick="delCollo(' + i + ')"><svg class="ico" style="width:13px;height:13px"><use href="#i-close"/></svg></button></div>' +
          '<input data-k="phrase" value="' + esc(c.phrase) + '" placeholder="短语 *，如 be immune to">' +
          '<input data-k="meaning" value="' + esc(c.meaning) + '" placeholder="搭配释义，如 对…免疫">' +
          senseSel(c.sense_no) +
          '<input data-k="example" value="' + esc(c.example) + '" placeholder="例句">' +
          '<input data-k="example_zh" value="' + esc(c.example_zh) + '" placeholder="例句翻译（以前的版本存了却打不开，现在能改）"></div>';
      }).join("");
      bindRows(cr, "collocations");
    }

    var mr = document.getElementById("simRows");
    if (!e.similar.length) {
      mr.innerHTML = '<div style="font-size:11.5px;color:var(--muted);margin-bottom:8px">暂无形近词，点右上角「+ 加形近词」建组</div>';
    } else {
      mr.innerHTML = e.similar.map(function (s, i) {
        return '<div class="row-box" data-i="' + i + '"><div class="rh"><span>形近 ' + (i + 1) +
          '</span><button class="icon-btn" onclick="delSim(' + i + ')"><svg class="ico" style="width:13px;height:13px"><use href="#i-close"/></svg></button></div>' +
          '<input data-k="word" value="' + esc(s.word) + '" placeholder="形近词 *，如 desert">' +
          '<input data-k="phonetic" value="' + esc(s.phonetic) + '" placeholder="音标，如 /dɪˈzɜːt/">' +
          '<input data-k="meaning" value="' + esc(s.meaning) + '" placeholder="释义，如 v. 抛弃；n. 沙漠"></div>';
      }).join("");
      bindRows(mr, "similar");
    }
  }

  function bindRows(box, key) {
    // select（选义项）走 change，其余输入框走 input
    box.querySelectorAll("input,select").forEach(function (inp) {
      inp.addEventListener(inp.tagName === "SELECT" ? "change" : "input", function () {
        var i = +inp.closest(".row-box").dataset.i;
        S.edit[key][i][inp.dataset.k] = inp.value;
      });
    });
  }

  /* 近义 / 搭配挂在第几个义项：以前是让用户填数字，搭配行干脆没有这一项，
     新加的搭配就永远悬在图上不归位。改成下拉，直接按义项释义挑，选完图上立刻归到那边。
     近义不给「不指定」：图上没有孤立的近义圈，选了也会被后端挂回①——
     那样就成了“点了保存却没按我选的来”，所以干脆不提供这个选项（搭配仍然可以） */
  function senseSel(val, allowFree) {
    var circle = "①②③④⑤⑥⑦⑧";
    var cur = val === 0 || val ? String(val) : "";
    var opts = allowFree === false ? "" : '<option value="">不指定（图上单独一束）</option>';
    (S.edit && S.edit.senses || []).forEach(function (s, i) {
      var no = String(i + 1);
      var txt = (s.meaning || "").trim() || "（第 " + no + " 个义项还没填）";
      opts += '<option value="' + no + '"' + (cur === no ? " selected" : "") + ">" +
        (circle.charAt(i) || no + ".") + " " + esc(cut(txt, 12)) + "</option>";
    });
    return '<select data-k="sense_no" class="sel-sense" title="这条挂在哪个义项下">' + opts + "</select>";
  }

  function addSense() {
    S.edit.senses.push({ pos: "", meaning: "", example: "", example_zh: "" });
    renderEditRows();
  }
  function delSense(i) {
    S.edit.senses.splice(i, 1);
    // 下拉里存的是“第几个义项”，删一个之后后面的编号全要往前挪一格，
    // 否则原本挂③的搭配会指向已经不存在的义项，保存后掉回“不指定”（图上就换位置了）
    var gone = i + 1;
    ["synonyms", "collocations"].forEach(function (k) {
      (S.edit[k] || []).forEach(function (x) {
        var n = parseInt(x.sense_no, 10);
        if (!n) return;
        if (n === gone) x.sense_no = "";
        else if (n > gone) x.sense_no = String(n - 1);
      });
    });
    // 形近/话题与义项无关，不用动
    renderEditRows();
  }
  /* 按释义配近义：近义表是从朗文按英文词条抓的，只覆盖了当年抓到的那个义项，
     后来补的义项（fashion 的「制定」）一支空白，syn_meaning 里也搜不到「制定」。
     后端用 data/zh_syn_clusters.json 的中文语义簇来配，这里只管取回来填上。 */
  async function suggestFor(i) {
    var s = S.edit.senses[i] || {};
    var m = (s.meaning || "").trim();
    if (!m) return { items: [], msg: "先把这个义项的释义填上" };
    var q = "/api/sense-suggest?meaning=" + encodeURIComponent(m) + "&limit=12";
    if (S.editId) q += "&wid=" + S.editId;
    return await api(q);
  }

  function addSuggest(i, items, no) {
    var have = {};
    (S.edit.synonyms || []).forEach(function (y) {
      if (String(y.sense_no) === String(no)) have[String(y.syn_word || "").toLowerCase()] = 1;
    });
    var n = 0;
    (items || []).forEach(function (x) {
      var k = String(x.word || "").toLowerCase();
      if (!k || have[k]) return;
      have[k] = 1;
      S.edit.synonyms.push({ sense_no: no, syn_word: x.word, syn_meaning: x.meaning || "" });
      n += 1;
    });
    return n;
  }

  async function matchSense(i) {
    try {
      var j = await suggestFor(i);
      if (!(j.items || []).length) { toast(j.msg || "词库里没有跟这条同义的说法，手动补就好"); return; }
      var n = addSuggest(i, j.items, String(i + 1));
      renderEditRows();
      toast(n ? "按「" + cut(S.edit.senses[i].meaning, 10) + "」补了 " + n + " 条近义"
              : "这个义项的近义已经齐了");
    } catch (e) { toast(e.message || "匹配失败"); }
  }

  async function matchAllSenses() {
    var total = 0, hit = 0;
    for (var i = 0; i < S.edit.senses.length; i++) {
      if (!(S.edit.senses[i].meaning || "").trim()) continue;
      try {
        var j = await suggestFor(i);
        var n = addSuggest(i, j.items || [], String(i + 1));
        if (n) hit += 1;
        total += n;
      } catch (e) { /* 一个义项失败不影响其他 */ }
    }
    renderEditRows();
    toast(total ? "共 " + hit + " 个义项补了 " + total + " 条近义，保存后上图"
               : "各义项的近义都已经齐了");
  }

  function addSyn() {
    // 近义必须挂在义项下（图上没有孤立的近义圈），单义项直接给①，多义项也先给①由用户改
    S.edit.synonyms.push({ sense_no: "1", syn_word: "", syn_meaning: "", meaning: "" });
    renderEditRows();
  }
  function delSyn(i) { S.edit.synonyms.splice(i, 1); renderEditRows(); }
  function addCollo() {
    S.edit.collocations.push({ sense_no: S.edit.senses.length === 1 ? "1" : "",
                               phrase: "", meaning: "", example: "" });
    renderEditRows();
  }
  function delCollo(i) { S.edit.collocations.splice(i, 1); renderEditRows(); }
  function addSim() {
    S.edit.similar.push({ word: "", phonetic: "", pos: "", meaning: "" });
    renderEditRows();
  }
  function delSim(i) {
    // 只从弹窗里摘掉，落库要等点「保存到数据库」——不提示的话会以为已经删了
    var gone = ((S.edit.similar[i] || {}).word || "").trim();
    S.edit.similar.splice(i, 1);
    renderEditRows();
    toast(gone ? "已移除 " + gone + "，点「保存到数据库」才会真正删掉" : "已移除，记得点「保存到数据库」");
  }

  async function saveEdit() {
    var e = S.edit;
    if (!e) return;
    if (!e.word.trim() || !e.meaning.trim()) { toast("单词和核心释义不能为空"); return; }
    // 先记下来源话题：closeModal() 会把 S.edit 置空，之后再读 S.edit.fromTheme 就报 null
    var fromTheme = e.fromTheme || "";
    var payload = {
      word: e.word.trim(), phonetic: e.phonetic.trim(), pos: e.pos.trim(),
      meaning: e.meaning.trim(), level: e.level.trim(),
      example: e.example.trim(), example_zh: e.example_zh.trim(),
      themes: (function () {
        var now = (e.themes || []).slice();
        var before = e._themes0 || [];
        var same = now.length === before.length && now.every(function (x, i) { return x === before[i]; });
        return same ? undefined : now;   // 没动过就不传，后端也就不会记成手工覆盖
      })(),
      // 编号按“弹窗里第几行”算，不能先过滤再重排：中间留空的义项被跳过之后，
      // 后面义项的编号会往前窜，挂在上面的近义/搭配就指到别人身上去了
      senses: e.senses.map(function (s, i) { return { no: i + 1, s: s }; })
        .filter(function (o) { return (o.s.meaning || "").trim(); })
        .map(function (o) {
          return { sense_no: o.no, pos: o.s.pos, meaning: o.s.meaning,
                   example: o.s.example, example_zh: o.s.example_zh };
        }),
      synonyms: e.synonyms.filter(function (s) { return (s.syn_word || "").trim(); }).map(function (s) {
        // 新加的近义词没填 meaning，就用它挂的那个义项的释义补上（后端也要求这一列有点内容）
        var m = s.meaning;
        if (!m) {
          var k = parseInt(s.sense_no, 10);
          m = (k && e.senses[k - 1] && e.senses[k - 1].meaning) || "";
        }
        return { sense_no: s.sense_no, meaning: m || "", syn_word: s.syn_word,
                 syn_meaning: s.syn_meaning, kind: s.kind || "synonym" };
      }),
      collocations: e.collocations.filter(function (c) { return (c.phrase || "").trim(); }).map(function (c) {
        return { sense_no: c.sense_no, phrase: c.phrase, meaning: c.meaning,
                 example: c.example, example_zh: c.example_zh };
      }),
      // 形近词：没改过就整个不传（后端 items=None 直接返回，组原样保留）
      similar: (function () {
        var now = (e.similar || []).filter(function (s) { return (s.word || "").trim(); })
          .map(function (s) { return String(s.word).toLowerCase(); });
        var before = e._sim0 || [];
        var same = now.length === before.length && now.every(function (x, i) { return x === before[i]; });
        if (same) return undefined;
        return e.similar.filter(function (s) { return (s.word || "").trim(); }).map(function (s) {
          return { word: s.word, phonetic: s.phonetic, pos: s.pos, meaning: s.meaning };
        });
      })()
    };
    try {
      var res = S.editId
        ? await api("/api/word/" + S.editId, { method: "PUT", body: JSON.stringify(payload) })
        : await api("/api/word", { method: "POST", body: JSON.stringify(payload) });
      toast(S.editId ? "已保存修改" : "已新增单词");
      var newId = S.editId || res.id;
      closeModal();
      S.overview = null;
      S.atlasIds = {}; S.atlasPool = null; S.azCounts = null;
      if (document.getElementById("bookCard")) {
        S.book.page = 1;
        loadBook();
      }
      // 在词群图里编辑完，留在词群图并换成最新的词（图上立刻能看到新加的义项/近义/搭配）
      if (fromTheme) {
        pageTheme(fromTheme);
      } else if ((location.hash || "").indexOf("#/atlas") === 0) {
        var hn = "#/atlas/" + encodeURIComponent(payload.word);
        if (location.hash === hn) renderAtlas(payload.word);
        else location.hash = hn;
      } else {
        openWord(newId);
      }
    } catch (err) { toast(err.message); }
  }

  /* ------------------------------ 全局搜索 ------------------------------ */
  function initSearch() {
    var input = document.getElementById("globalSearch");
    var box = document.getElementById("suggest");
    var run = debounce(async function (q) {
      if (!q) { box.classList.remove("show"); box.innerHTML = ""; return; }
      try {
        var j = await api("/api/search?q=" + encodeURIComponent(q));
        if (!j.items.length) {
          box.innerHTML = '<div class="suggest-empty">没有匹配的词</div>';
        } else {
          // 命中在哪一层就说清是哪一层：搜「购买」命中的是 attain 的第②个义项
          var HITLABEL = { meaning: "释义", sense: "义项", synonym: "替换", fuzzy: "拼写相近" };
          var head = j.fuzzy ? '<div class="suggest-empty">原词没找到，按拼写相近匹配</div>' : "";
          box.innerHTML = head + j.items.slice(0, 10).map(function (w) {
            var tag = HITLABEL[w.hit];
            var sub = (tag && w.hit_text)
              ? tag + "：" + cut(w.hit_text, 26)
              : cut((shortPos(w.pos) ? shortPos(w.pos) + " " : "") + w.meaning, 30);
            return '<div class="suggest-item" data-id="' + w.id + '"><b>' + esc(w.word) + "</b>" +
              "<span>" + esc(sub) + "</span></div>";
          }).join("");
        }
        box.classList.add("show");
        box.querySelectorAll(".suggest-item").forEach(function (el) {
          el.addEventListener("click", function () {
            box.classList.remove("show");
            input.value = "";
            openWord(+el.dataset.id);
          });
        });
      } catch (e) { /* 静默 */ }
    }, 220);

    input.addEventListener("input", function () { run(this.value.trim()); });
    input.addEventListener("keydown", function (ev) {
      if (ev.key === "Enter") {
        var q = this.value.trim();
        if (!q) return;
        box.classList.remove("show");
        location.hash = "#/book?q=" + encodeURIComponent(q);
      }
      if (ev.key === "Escape") box.classList.remove("show");
    });
    document.addEventListener("click", function (ev) {
      if (!document.getElementById("searchbox").contains(ev.target)) box.classList.remove("show");
    });
  }

  /* ------------------------------ 上一步 / 下一步 ------------------------------ */
  // 浏览轨迹都在浏览器历史里（哈希路由），改错了点一下就能退回刚才那个界面
  function goBack() { if (history.length > 1) history.back(); }
  function goForward() { history.forward(); }

  /* ------------------------------ 快捷键 ------------------------------ */
  function initKeys() {
    document.addEventListener("keydown", function (e) {
      if (document.getElementById("modal").classList.contains("open")) return;
      if (document.activeElement && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
      if (e.altKey && e.key === "ArrowLeft") { e.preventDefault(); goBack(); return; }
      if (e.altKey && e.key === "ArrowRight") { e.preventDefault(); goForward(); return; }
      if (e.key === "Escape") closeDrawer();
    });
  }

  /* ------------------------------ 启动 ------------------------------ */
  async function boot() {
    initSearch();
    initKeys();
    try {
      S.overview = await api("/api/overview");
      updateTop();
    } catch (e) {
      page.innerHTML = '<div class="card"><div class="empty-line">加载失败：' + esc(e.message) +
        '<br><a href="/login" style="color:#2f6fe0">重新登录</a></div></div>';
      return;
    }
    if (!location.hash) location.hash = "#/home";
    window.addEventListener("hashchange", route);
    route();
  }

  /* 暴露给内联事件 */
  Object.assign(window, {
    openWord: openWord, openWordByName: openWordByName, closeDrawer: closeDrawer,
    openEdit: openEdit, closeModal: closeModal, saveEdit: saveEdit,
    delWord: delWord, pickLetter: pickLetter, loadMoreBook: loadMoreBook, setSort: setSort,
    loadAffix: loadAffix, setAffixTab: setAffixTab, searchSimilar: searchSimilar,
    loadSimilarGroups: loadSimilarGroups,
    goToBook: goToBook,
    addSense: addSense, delSense: delSense, addSyn: addSyn, delSyn: delSyn,
    matchSense: matchSense, matchAllSenses: matchAllSenses,
    addCollo: addCollo, delCollo: delCollo, addSim: addSim, delSim: delSim, toast: toast,
    setScope: setScope, removeFromBook: removeFromBook,
    quickAddFromLdoce: quickAddFromLdoce, expandManualAdd: expandManualAdd,
    openWriting: openWriting, saveWriting: saveWriting,
    openThemeForm: openThemeForm, saveThemeForm: saveThemeForm,
    openThemeAddWords: openThemeAddWords, removeThemeWord: removeThemeWord, deleteTheme: deleteTheme,
    openSyn: openSyn, saveSyn: saveSyn, delSynItem: delSynItem, playWord: playWord,
    goBack: goBack, goForward: goForward
  });

  boot();
})();