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
    book: { page: 1, letter: "all", q: "", sort: "alpha", size: 20, total: 0, pages: 1, scope: "all" },
    study: null,
    quiz: null,
    affixes: null,
    affixTab: "prefix",
    affixId: null,
    edit: null,
    editId: null,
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

  async function api(path, opts) {
    var o = Object.assign({ headers: { "Content-Type": "application/json" } }, opts || {});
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
    study: ["学习卡片", "按词频排序，认识 / 模糊 / 不认识 都会记录"],
    quiz: ["训练场", "四选一，干扰项由后端从同词性词条抽取"],
    affix: ["词根词缀", "前缀 / 词根 / 后缀，点开看同根词"],
    similar: ["形近词", "按拼写相近分组，也可现算任意单词"],
    read: ["阅读点词", "文章与单词多对多关联，点高亮词查义"],
    together: ["一起背", "打卡热力图与本周排行，数据来自学习流水"],
    atlas: ["词群图", "中心词 → 义项 → 近义 / 搭配，按关系类型着色"],
    themes: ["话题网络", "九大考研话题，同一题材的词互相串联"],
    theme: ["话题词群", "某个话题下的全部词，点词进它自己的词群图"],
    mall: ["词书商城", "词书展示页"],
    word: ["单词详情", "义项 · 近义 · 搭配 · 词根 · 形近 · 词典释义"],
    edit: ["编辑单词", "主表 + 义项 + 近义 + 搭配，一次提交整体落库"]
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
      home: pageHome, book: pageBook, study: pageStudy, quiz: pageQuiz,
      affix: pageAffix, similar: pageSimilar, read: pageRead,
      together: pageTogether, mall: pageMall, atlas: pageAtlas,
      themes: pageThemes, theme: pageTheme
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
  }

  async function drawGraph() {
    var box = document.getElementById("graph");
    if (!box) return;
    var g;
    try { g = await api("/api/graph"); }
    catch (e) { box.innerHTML = '<div class="graph-empty">词群图加载失败</div>'; return; }
    if (!g.nodes.length) { box.innerHTML = '<div class="graph-empty">暂无词群数据</div>'; return; }
    var w = 680, h = 300;
    var nodes = g.nodes.map(function (n) { return Object.assign({}, n); });
    var ids = {};
    nodes.forEach(function (n) { ids[n.id] = 1; });
    var edges = g.edges.filter(function (e) { return ids[e.a] && ids[e.b]; });
    layout(nodes, edges, w, h);
    var pos = {};
    nodes.forEach(function (n) { pos[n.id] = n; });
    var svg = '<svg viewBox="0 0 ' + w + " " + h + '" preserveAspectRatio="xMidYMid meet">';
    edges.forEach(function (e) {
      var a = pos[e.a], b = pos[e.b];
      svg += '<line class="edge ' + e.type + '" x1="' + a.x.toFixed(1) + '" y1="' + a.y.toFixed(1) +
        '" x2="' + b.x.toFixed(1) + '" y2="' + b.y.toFixed(1) + '"/>';
    });
    nodes.forEach(function (n) {
      svg += '<g class="node' + (n.degree >= 6 ? " hub" : "") + '" data-id="' + n.id +
        '" transform="translate(' + n.x.toFixed(1) + "," + n.y.toFixed(1) + ')">' +
        '<circle r="' + n.size + '"/><text y="' + (n.size + 13) + '">' + esc(n.word) + "</text></g>";
    });
    svg += "</svg>";
    box.innerHTML = svg;
    box.querySelectorAll(".node").forEach(function (el) {
      el.addEventListener("click", function () { openWord(+el.dataset.id); });
      el.addEventListener("mouseenter", function () {
        var id = +el.dataset.id;
        var near = {};
        near[id] = 1;
        edges.forEach(function (e) {
          if (e.a === id) near[e.b] = 1;
          if (e.b === id) near[e.a] = 1;
        });
        box.querySelectorAll(".node").forEach(function (nd) {
          nd.classList.toggle("dim", !near[+nd.dataset.id]);
        });
      });
      el.addEventListener("mouseleave", function () {
        box.querySelectorAll(".node").forEach(function (nd) { nd.classList.remove("dim"); });
      });
    });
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
      ["单词本掌握", u.mastered, Math.max(1, u.saved)],
      ["训练场答题", u.quiz_total, Math.max(10, u.quiz_total)]
    ];

    page.innerHTML =
      '<section class="grid-home">' +
        '<div class="col-main">' +
          '<div class="hero">' +
            '<div class="hero-top"><span class="pill">考研核心词库 · 全栈版</span><span class="hero-date">' + dateLabel + "</span></div>" +
            '<div class="hero-num"><b>' + fmt(o.words) + "</b><em>个词条 · " + fmt(o.senses) +
              " 个义项 · " + fmt(o.affixes) + " 个词根词缀</em></div>" +
            '<p class="hero-desc">词、义项、近义、搭配、词根、形近六层关系都落在同一套外键上；接口按页取数，首页只拉统计，不再把整库 5.9MB 丢给浏览器。</p>' +
            '<div class="hero-actions"><a class="btn ghost-light" href="#/study">开始学习</a>' +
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
            statCard("训练正确率", u.quiz_accuracy + "%", "共 " + u.quiz_total + " 题", "i-chart", "#fdeef2", "#ef5b6b") +
          "</div>" +
          '<div class="card">' +
            '<div class="card-head"><h2>词群图</h2><span class="hint">形近组为骨架，近义 / 同根自动补充；点击节点看详情</span></div>' +
            '<div class="graph" id="graph"><div class="graph-empty">正在计算布局…</div></div>' +
            '<div class="legend"><span><i class="l-sim"></i>同一形近组</span><span><i class="l-syn"></i>近义 / 替换 / 同类</span>' +
              '<span><i class="l-root"></i>同根词</span><span>共 ' + fmt(o.relations.similar_links) + " 条形近词条 · " +
              fmt(o.relations.affix_links) + " 条词根关联</span></div>" +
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
            '<div class="card-head"><h2>最近学习</h2><a class="link" href="#/study">继续</a></div>' +
            '<ul class="recent">' +
              (o.recent.length ? o.recent.map(function (r) {
                return '<li onclick="openWord(' + r.word_id + ')"><span class="rw">' + esc(r.word) + "</span>" +
                  '<span class="rm">' + esc(r.meaning) + "</span>" + resultTag(r.result) + "</li>";
              }).join("") : '<li><span class="rm">还没有学习记录，去学习卡片开始</span></li>') +
            "</ul>" +
          "</div>" +
        "</div>" +
      "</section>";
    drawGraph();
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

  async function loadBook() {
    var b = S.book;
    var card = document.getElementById("bookCard");
    if (!card) return;
    if (b.scope === "mine") { await renderMine(card); return; }
    var qs = new URLSearchParams({ q: b.q, letter: b.letter, page: b.page, size: b.size, sort: b.sort });
    var j = await api("/api/words?" + qs.toString());
    b.total = j.total; b.pages = j.pages; b.page = j.page;
    renderAz();
    var card = document.getElementById("bookCard");
    if (!card) return;
    var rows = j.items.map(function (w) {
      return '<tr onclick="openWord(' + w.id + ')">' +
        '<td><div class="wcell"><b>' + esc(w.word) + "</b>" +
          (w.saved ? '<span class="tag teal">已存</span>' : "") +
          '<span class="ph">' + esc(w.phonetic) + "</span></div></td>" +
        '<td><div class="mcell">' + esc((shortPos(w.pos) ? shortPos(w.pos) + " " : "") + w.meaning) + "</div></td>" +
        '<td class="fcell">' + (w.freq ? fmt(w.freq) : "—") + "</td>" +
        '<td><div class="ops">' +
          '<button class="icon-btn" data-id="' + w.id + '" onclick="event.stopPropagation();openEdit(' + w.id + ')" title="编辑">' +
            '<svg class="ico" style="width:15px;height:15px"><use href="#i-edit"/></svg></button>' +
          '<button class="icon-btn" data-id="' + w.id + '" data-w="' + esc(w.word) + '" ' +
            'onclick="event.stopPropagation();delWord(this.dataset.id,this.dataset.w)" title="删除">' +
            '<svg class="ico" style="width:15px;height:15px"><use href="#i-trash"/></svg></button>' +
        "</div></td></tr>";
    }).join("");
    card.innerHTML =
      '<table class="tbl"><thead><tr><th style="width:38%">单词 / 音标</th><th>释义</th>' +
      '<th style="width:110px">真题频次</th><th style="width:90px"></th></tr></thead>' +
      "<tbody>" + (rows || '<tr><td colspan="4"><div class="empty-line">没有符合条件的单词</div></td></tr>') + "</tbody></table>" +
      '<div class="table-foot"><span class="count">共 ' + fmt(j.total) + " 词 · 第 " + j.page + " / " + j.pages + " 页</span>" +
        '<div class="pager">' + pagerHtml(j.page, j.pages) + "</div></div>";
  }

  function pagerHtml(cur, total) {
    var html = '<button onclick="goBookPage(' + (cur - 1) + ')"' + (cur <= 1 ? " disabled" : "") + ">上一页</button>";
    var start = Math.max(1, cur - 2), end = Math.min(total, start + 4);
    start = Math.max(1, end - 4);
    for (var i = start; i <= end; i++) {
      html += '<button class="' + (i === cur ? "on" : "") + '" onclick="goBookPage(' + i + ')">' + i + "</button>";
    }
    html += '<button onclick="goBookPage(' + (cur + 1) + ')"' + (cur >= total ? " disabled" : "") + ">下一页</button>";
    return html;
  }

  function pickLetter(l) { S.book.letter = l; S.book.page = 1; loadBook(); }
  function goBookPage(p) {
    if (p < 1 || p > S.book.pages) return;
    S.book.page = p; loadBook();
  }
  function setSort(s) { S.book.sort = s; S.book.page = 1; pageBook(); }

  async function renderMine(card) {
    var j = await api("/api/book");
    var rows = j.items.map(function (w) {
      var st = w.status === "mastered" ? '<span class="tag teal">已掌握</span>'
        : w.status === "learning" ? '<span class="tag amber">学习中</span>'
        : '<span class="tag grey">新词</span>';
      return '<tr onclick="openWord(' + w.id + ')">' +
        '<td><div class="wcell"><b>' + esc(w.word) + "</b>" +
          (w.starred ? '<span class="tag">收藏</span>' : "") +
          '<span class="ph">' + esc(w.phonetic) + "</span></div></td>" +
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

  /* ------------------------------ 学习卡片 ------------------------------ */
  async function pageStudy() {
    if (!S.study) {
      var j = await api("/api/study?size=30");
      S.study = { items: j.items, i: 0, total: j.total, done: 0 };
    }
    renderStudy();
  }

  function renderStudy() {
    var st = S.study;
    var w = st.items[st.i];
    if (!w) {
      page.innerHTML = '<div class="card"><div class="empty-line">暂时没有要学的词，去单词本看看吧</div></div>';
      return;
    }
    var pct = Math.round(((st.i) / st.items.length) * 100);
    page.innerHTML =
      '<div class="study-wrap">' +
        '<div class="study-main">' +
          '<div class="study-bar"><span>第 ' + (st.i + 1) + " / " + st.items.length + " 张 · 队列剩余 " +
            fmt(st.total) + ' 词</span><span class="mono">已学 ' + st.done + "</span></div>" +
          '<div class="progress"><i style="width:' + pct + '%"></i></div>' +
          '<div class="flip-card" id="flash" onclick="flipCard()">' +
            '<div class="flash-inner">' +
              '<div class="face"><span class="fw">' + esc(w.word) + "</span>" +
                '<span class="phon">' + esc(w.phonetic) + "</span>" +
                '<span class="pos">' + esc(shortPos(w.pos) || "—") + "</span>" +
                '<span class="tap">点击卡片看释义</span></div>' +
              '<div class="face back" id="flashBack">' +
                '<span class="bw">' + esc(w.word) + "</span>" +
                '<span class="bm">' + esc(w.meaning) + "</span>" +
                '<span class="bx" id="fcBackExtra">正在加载义项与例句…</span>' +
              "</div>" +
            "</div>" +
          "</div>" +
          '<div class="rate-row">' +
            '<button class="btn unknown" onclick="rate(\'unknown\')">不认识 · 1</button>' +
            '<button class="btn fuzzy" onclick="rate(\'fuzzy\')">模糊 · 2</button>' +
            '<button class="btn known" onclick="rate(\'known\')">认识 · 3</button>' +
          "</div>" +
        "</div>" +
        '<aside class="study-side card">' +
          "<h3>这一轮怎么用</h3>" +
          "<p>先看正面回忆词义，再翻面核对义项与例句；按真实感觉点按钮，记录会写进 study_logs，同时更新单词本状态。</p>" +
          '<div class="kbd-row"><span>空格 翻面</span><span>1 不认识</span><span>2 模糊</span><span>3 认识</span></div>' +
          "<h3>本词关联</h3>" +
          "<p>义项 " + (w.sense_count || 1) + " 个" + (w.saved ? " · 已在单词本" : "") +
          "<br>真题频次 " + (w.freq ? fmt(w.freq) + " 次" : "暂无") + "</p>" +
        "</aside>" +
      "</div>";
    loadStudyExtra(w.id);
  }

  async function loadStudyExtra(id) {
    var box = document.getElementById("fcBackExtra");
    if (!box) return;
    try {
      var j = await api("/api/word/" + id);
      var w = j.word;
      var html = "";
      if (w.senses.length) {
        html += w.senses.slice(0, 3).map(function (s) {
          return "<div><b>" + esc(s.pos || "") + "</b> " + esc(s.meaning) +
            (s.example ? '<div style="color:#7a8ea6;font-size:12px;margin-top:2px">' + esc(s.example) + "</div>" : "") +
            "</div>";
        }).join("");
      }
      if (w.collocations.length) {
        html += '<div style="margin-top:8px;color:#2f6fe0">搭配：' +
          esc(w.collocations.slice(0, 2).map(function (c) { return c.phrase; }).join(" / ")) + "</div>";
      }
      box.innerHTML = html || esc(w.example || "暂无更多义项");
    } catch (e) { box.textContent = "义项加载失败"; }
  }

  function flipCard() {
    var f = document.getElementById("flash");
    if (f) f.classList.toggle("flip");
  }

  async function rate(result) {
    var st = S.study;
    var w = st.items[st.i];
    if (!w) return;
    try {
      var j = await api("/api/study/log", { method: "POST", body: JSON.stringify({ word_id: w.id, result: result }) });
      if (S.overview) S.overview.user = j.stats;
      updateTop();
      st.done++;
      st.i++;
      if (st.i >= st.items.length) {
        st.items = [];
        page.innerHTML = '<div class="card"><div class="quiz-done"><div class="big">' + st.done + "</div>" +
          "<p>这一轮 30 张卡片学完了，记录已写入数据库</p>" +
          '<button class="btn primary" onclick="restartStudy()">再来一轮</button></div></div>';
        return;
      }
      renderStudy();
    } catch (e) { toast(e.message); }
  }

  /* ------------------------------ 训练场 ------------------------------ */
  async function pageQuiz() {
    if (!S.quiz) {
      var j = await api("/api/quiz?n=10");
      S.quiz = { items: j.items, i: 0, score: 0, locked: false };
    }
    if (!S.ov) { try { S.ov = await api("/api/overview"); } catch (e) {} }
    renderQuiz();
  }

  function renderQuiz() {
    var q = S.quiz;
    if (q.i >= q.items.length) {
      page.innerHTML = '<div class="card quiz-card"><div class="quiz-done"><div class="big">' + q.score + "</div>" +
        "<p>满分 " + q.items.length + " · 答对 " + q.score + " 题，答题记录已入库</p>" +
        '<button class="btn primary" onclick="restartQuiz()">再来一轮</button></div></div>';
      return;
    }
    var it = q.items[q.i];
    var o = S.ov || {};
    var u = o.user || {};
    var hist = Math.round(u.quiz_accuracy || 0);
    page.innerHTML =
      '<div class="study-wrap">' +
      '<div class="card quiz-card">' +
        '<div class="quiz-top"><span>第 ' + (q.i + 1) + " / " + q.items.length + " 题</span>" +
          '<span class="score">得分 ' + q.score + "</span></div>" +
        '<div class="progress"><i style="width:' + Math.round((q.i / q.items.length) * 100) + '%"></i></div>' +
        '<div class="quiz-word">' + esc(it.word) + "</div>" +
        '<div class="quiz-sub">' + esc([it.phonetic || "", shortPos(it.pos), "选出正确释义"].filter(Boolean).join(" · ")) + "</div>" +
        '<div class="options" id="options">' +
          it.options.map(function (m, i) {
            return '<button class="opt" data-i="' + i + '"><span class="k">' + "ABCD"[i] + "</span><span>" + esc(m) + "</span></button>";
          }).join("") +
        "</div>" +
      "</div>" +
      '<div class="card study-side">' +
        "<h3>本轮进度</h3>" +
        "<p>第 " + (q.i + 1) + " / " + q.items.length + " 题，已答对 " + q.score + " 题</p>" +
        '<div class="progress" style="margin:10px 0 16px"><i style="width:' +
          Math.round((q.i / q.items.length) * 100) + '%"></i></div>' +
        "<h3>历史训练</h3>" +
        "<p>累计 " + (u.quiz_total || 0) + " 题，答对 " + (u.quiz_ok || 0) + " 题，正确率 " + hist + "%</p>" +
        "<h3 style='margin-top:16px'>题目怎么出的</h3>" +
        "<p>从词库按词性分组抽词，三个干扰项取同词性的其它释义；每题选完立刻写进 quiz_records。</p>" +
      "</div>" +
      "</div>";
    document.querySelectorAll("#options .opt").forEach(function (btn) {
      btn.addEventListener("click", function () { pickQuiz(+btn.dataset.i); });
    });
  }

  async function pickQuiz(idx) {
    var q = S.quiz;
    if (q.locked) return;
    q.locked = true;
    var it = q.items[q.i];
    var opts = document.querySelectorAll("#options .opt");
    var ok = idx === it.answer;
    if (ok) { q.score++; opts[idx].classList.add("right"); }
    else {
      opts[idx].classList.add("wrong");
      opts[it.answer].classList.add("right");
    }
    try {
      var j = await api("/api/quiz/log", { method: "POST", body: JSON.stringify({ word_id: it.word_id, correct: ok }) });
      if (S.overview) S.overview.user = j.stats;
      updateTop();
    } catch (e) { /* 记录失败不阻断答题 */ }
    setTimeout(function () {
      q.i++;
      q.locked = false;
      renderQuiz();
    }, ok ? 520 : 950);
  }

  function restartQuiz() { S.quiz = null; pageQuiz(); }
  function restartStudy() { S.study = null; pageStudy(); }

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
          (S.overview ? fmt(S.overview.relations.similar_links) : "—") + " 条词条</span></div>" +
        '<div class="group-grid" id="simGroups" style="padding:0 16px 10px"></div>' +
        '<div class="table-foot"><span class="count" id="simCount"></span><div class="pager" id="simPager"></div></div>' +
      "</div>";
    document.getElementById("simInput").addEventListener("keydown", function (e) {
      if (e.key === "Enter") searchSimilar();
    });
    loadSimilarGroups(1);
    if (arg) searchSimilar(arg);
  }

  async function loadSimilarGroups(p) {
    var j = await api("/api/similar_groups?page=" + (p || 1));
    var box = document.getElementById("simGroups");
    if (!box) return;
    box.innerHTML = j.groups.map(function (g) {
      return '<div class="group-card"><div class="gh"><span class="tag grey">' + esc(g.reason || ("组 #" + g.id)) + "</span>" +
        '<span class="rs">' + g.words.length + " 词</span></div><div class=\"group-words\">" +
        g.words.map(function (w) {
          return '<button class="gword" data-w="' + esc(w.word) + '" data-id="' + (w.word_id || "") + '">' + esc(w.word) + "</button>";
        }).join("") + "</div></div>";
    }).join("");
    box.querySelectorAll(".gword").forEach(function (b) {
      b.addEventListener("click", function () {
        if (b.dataset.id) openWord(+b.dataset.id);
        else openWordByName(b.dataset.w);
      });
    });
    var count = document.getElementById("simCount");
    if (count) count.textContent = "共 " + j.total + " 组 · 第 " + j.page + " / " + j.pages + " 页";
    var pager = document.getElementById("simPager");
    if (pager) {
      pager.innerHTML = '<button onclick="loadSimilarGroups(' + (j.page - 1) + ')"' + (j.page <= 1 ? " disabled" : "") + ">上一页</button>" +
        '<button onclick="loadSimilarGroups(' + (j.page + 1) + ')"' + (j.page >= j.pages ? " disabled" : "") + ">下一页</button>";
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
      var html = '<div class="card"><div class="panel-head"><h2>' + esc(w) + " 的形近词</h2>" +
        '<span class="hint">' + (groups.length ? "命中 " + groups.length + " 个形近组" : "未命中词组，按编辑距离现算") + "</span></div>";
      if (groups.length) {
        html += groups.map(function (g) {
          return '<div style="padding:0 18px 14px"><div class="rs" style="font-size:10.5px;color:var(--muted);margin-bottom:6px">' +
            esc(g.reason) + '</div><div class="chips">' + g.words.map(function (x) {
              return '<button class="gword" data-w="' + esc(x.word) + '" data-id="' + (x.word_id || "") + '">' +
                esc(x.word) + '<span class="m">' + esc(cut(x.meaning, 14)) + "</span></button>";
            }).join("") + "</div></div>";
        }).join("");
      } else if (computed.length) {
        html += '<div class="chips" style="padding:0 18px 16px">' + computed.map(function (x) {
          return '<button class="gword" data-w="' + esc(x.word) + '" data-id="' + (x.word_id || "") + '">' +
            esc(x.word) + '<span class="m">' + esc(cut(x.meaning, 14)) + "</span></button>";
        }).join("") + "</div>";
      } else {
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

  /* ------------------------------ 阅读 ------------------------------ */
  async function pageRead(arg) {
    var id = parseInt(arg || "1", 10) || 1;
    var j = await api("/api/article/" + id);
    var marks = {};
    j.marks.forEach(function (m) { marks[m.token.toLowerCase()] = m; });
    var body = j.article.body.replace(/\[\[([^\]]+)\]\]/g, function (_, w) {
      var m = marks[w.toLowerCase()];
      return '<mark data-w="' + esc(w) + '" data-id="' + (m ? m.word_id : "") + '">' + esc(w) + "</mark>";
    });
    page.innerHTML =
      '<div class="read-grid">' +
        '<article class="card article">' +
          '<div class="toolbar" style="margin-bottom:6px">' +
            '<div class="seg">' +
              '<button class="' + (id === 1 ? "on" : "") + '" onclick="pageRead(1)">第 1 篇</button>' +
              '<button class="' + (id === 2 ? "on" : "") + '" onclick="pageRead(2)">第 2 篇</button>' +
            "</div></div>" +
          "<h2>" + esc(j.article.title) + "</h2>" +
          '<p class="meta">' + esc(j.article.subtitle) + " · 可点词 " + j.count + " 个</p>" +
          '<div class="body">' + body + "</div>" +
        "</article>" +
        '<aside class="card read-side">' +
          "<h3>本篇可点词</h3>" +
          '<div class="chips">' + j.marks.map(function (m) {
            return '<button class="chip" data-id="' + m.word_id + '">' + esc(m.word) + "</button>";
          }).join("") + "</div>" +
          '<h3 style="padding-top:6px">说明</h3>' +
          '<p style="padding:0 16px 18px;font-size:11.5px;color:var(--muted);line-height:1.9">' +
            "文章与单词通过 article_words 表关联，点任意高亮词直接打开详情抽屉，不必离开阅读页。</p>" +
        "</aside>" +
      "</div>";
    page.querySelectorAll("mark").forEach(function (m) {
      m.addEventListener("click", function () {
        if (m.dataset.id) openWord(+m.dataset.id); else openWordByName(m.dataset.w);
      });
    });
    page.querySelectorAll(".read-side .chip").forEach(function (c) {
      c.addEventListener("click", function () { openWord(+c.dataset.id); });
    });
  }

  /* ------------------------------ 一起背 ------------------------------ */
  async function pageTogether() {
    var j = await api("/api/together");
    var max = Math.max.apply(null, j.heatmap.map(function (d) { return d.count; }).concat([1]));
    var cells = j.heatmap.map(function (d) {
      var lv = d.count === 0 ? 0 : d.count >= max * 0.75 ? 4 : d.count >= max * 0.45 ? 3 : d.count >= max * 0.2 ? 2 : 1;
      return '<i class="' + (lv ? "l" + lv : "") + '" title="' + d.day + " · " + d.count + ' 词"></i>';
    }).join("");
    var total = j.heatmap.reduce(function (s, d) { return s + d.count; }, 0);
    page.innerHTML =
      '<div class="grid-2">' +
        '<div class="card">' +
          '<div class="card-head"><h2>最近 28 天打卡</h2><span class="hint">近 4 周共 ' + fmt(total) + " 词</span></div>" +
          '<div class="heat">' + cells + "</div>" +
          '<div class="heat-legend"><span>少</span><i style="background:#eef4fb"></i><i style="background:#d7e9ff"></i>' +
            '<i style="background:#a9d1ff"></i><i style="background:#6da9f6"></i><i style="background:#2f6fe0"></i><span>多</span>' +
            '<span style="margin-left:auto">数据来自 study_logs 按天聚合</span></div>' +
        "</div>" +
        '<div class="card">' +
          '<div class="card-head"><h2>本周排行</h2><span class="hint">演示账号 · 按本周学习词数</span></div>' +
          '<table class="rank">' + j.board.map(function (b, i) {
            return '<tr class="' + (b.id === j.me ? "me" : "") + '"><td class="no"><span class="' + (i < 3 ? "g" : "") + '">' + (i + 1) + "</span></td>" +
              '<td class="nm">' + esc(b.nickname) + (b.id === j.me ? ' <span class="tag">我</span>' : "") + "</td>" +
              '<td class="n"><b>' + b.week + "</b> 本周</td><td class=\"n\">" + b.total + " 累计</td></tr>";
          }).join("") + "</table>" +
        "</div>" +
      "</div>";
  }

  /* ------------------------------ 词群图（科技版） ------------------------------ */
  var AZ = "abcdefghijklmnopqrstuvwxyz".split("");

  /* 话题网络：九大考研话题的总览。同一话题的词不是近义词，但总在同一类文章里扎堆出现，
     单独成一类关系（第 5 类：同主题），每个词群图侧栏和图上都会连到它所属的话题。 */
  async function pageThemes() {
    page.innerHTML =
      '<div class="card">' +
        '<div class="card-head"><h2>考研话题网络</h2>' +
          '<span class="muted" id="themeSum">正在统计…</span></div>' +
        '<p class="hint-line">九个话题把词库按「文章题材」重新切了一遍。读经济类文章时，' +
          'allowance、tariff、deficit 这些词彼此不是近义，却总一起出现——这一层就是为此准备的。' +
          '点话题看全部词，点词进它的词群图。</p>' +
        '<div class="theme-grid" id="themeGrid"><div class="empty-line">载入中…</div></div>' +
      "</div>";
    var box = document.getElementById("themeGrid");
    var j;
    try { j = await api("/api/themes"); }
    catch (e) { box.innerHTML = '<div class="empty-line">载入失败：' + esc(e.message) + "</div>"; return; }
    var themes = j.themes || [];
    var sum = document.getElementById("themeSum");
    if (sum) sum.textContent = themes.length + " 个话题 · " + fmt(j.covered) + " 词（全库 " + fmt(j.total) + "）";
    if (!themes.length) { box.innerHTML = '<div class="empty-line">还没有话题数据</div>'; return; }
    box.innerHTML = themes.map(function (t) {
      return '<button class="theme-card" data-theme="' + esc(t.name) + '">' +
        '<b>' + esc(t.name) + "</b>" +
        '<em>' + fmt(t.total) + " 词</em>" +
        '<span class="tc-go">查看 →</span>' +
      "</button>";
    }).join("");
    box.addEventListener("click", function (e) {
      var b = e.target.closest(".theme-card");
      if (b) location.hash = "#/theme/" + encodeURIComponent(b.dataset.theme);
    });
  }

  /* 单个话题下的全部词：本地过滤 + 点词进词群图 */
  async function pageTheme(name) {
    name = (name || "").trim();
    page.innerHTML =
      '<div class="card">' +
        '<div class="card-head"><h2 id="themeTitle">' + esc(name || "话题") + "</h2>" +
          '<span class="muted" id="themeCount"></span></div>' +
        '<p class="hint-line">这些词共享同一个文章题材，不是近义词。做这个题材的阅读时，' +
          '它们通常成片出现，连着记比单记省力。点任意词 → 进它的词群图。</p>' +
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
          '<i>' + esc(x.phonetic || "") + "</i>" +
          '<span>' + esc(cut(x.meaning || "", 26)) + "</span>" +
        "</button>";
      }).join("");
    }
    paint("");
    list.addEventListener("click", function (e) {
      var b = e.target.closest(".tw-item");
      if (b) goAtlas(b.dataset.w);
    });
    var ip = document.getElementById("themeFilter");
    if (ip) ip.addEventListener("input", debounce(function () { paint(this.value); }, 120));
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
    function _take(deg, rad, r, label, at, abv) {
      var p = at || _xyOf(deg, rad);
      occ.push({ x: p.x, y: p.y, r: r, w: _tw(label), a: !!abv });
    }
    function _clash(deg, rad, r, label, abv) {
      var p = _xyOf(deg, rad);
      var lw = _tw(label);
      var t0 = abv ? p.y - r - 20 : p.y + r + 5;   // 标签文字框的上下沿
      var t1 = t0 + 12;
      for (var i = 0; i < occ.length; i++) {
        var o = occ[i];
        var dx = p.x - o.x, dy = p.y - o.y;
        if (Math.sqrt(dx * dx + dy * dy) < r + o.r + 10) return true;
        var ow = o.w;
        var o0 = o.a ? o.y - o.r - 20 : o.y + o.r + 5;
        var o1 = o0 + 12;
        if (Math.abs(dx) < (lw + ow) / 2 + 4 && t0 < o1 && o0 < t1) return true;   // 文字框 × 文字框
        var ny = Math.max(Math.min(o.y, t1), t0);                                   // 文字框 × 对方圆
        var nx = Math.max(Math.min(o.x, p.x + lw / 2), p.x - lw / 2);
        if (Math.sqrt((nx - o.x) * (nx - o.x) + (ny - o.y) * (ny - o.y)) < o.r + 7) return true;
        // 对方的文字框 × 我的圆（对称检查：abroad 的 study abroad 长标签就是这样压到「形近」上的）
        var oy2 = Math.max(Math.min(p.y, o1), o0);
        var ox2 = Math.max(Math.min(p.x, o.x + ow / 2), o.x - ow / 2);
        if (Math.sqrt((ox2 - p.x) * (ox2 - p.x) + (oy2 - p.y) * (oy2 - p.y)) < r + 7) return true;
      }
      return false;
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
          for (var i = 0; i < n; i++) {
            if (_clash(anchor + (i - (n - 1) / 2) * gap, radWord, rWord, labels[i])) bad += 1;
          }
          if (bad === 0) return { anchor: anchor, gap: gap, bad: 0 };
          if (bad < bestBad) { bestBad = bad; best = anchor; }
        }
      }
      return { anchor: best, gap: gap, bad: bestBad };
    }

    if (senses.length) {
      // 义项绕中心均匀铺开，近义 / 搭配沿同方向继续向外
      var nS = senses.length;
      var base0 = nS === 1 ? -90 : -90;
      senses.forEach(function (s, i) {
        var deg = base0 + (360 / nS) * i;
        var key = "s" + i;
        var sLabel = (CIRCLED[i] || (i + 1) + ".") + cut(s.meaning, 13);
        nodes.push({ key: key, label: sLabel, type: "sense", r: 16, deg: deg,
                     rad: 165, wid: w.id, senseIdx: i });
        _take(deg, 165, 16, sLabel);
        edges.push({ a: "c", b: key, type: "sense" });

        // 近义 / 阅读替换 / 同类：一个义项最多摆 8 个，严格同义优先，剩下的位置留给另外两类。
        // 间距随数量自适应，跨度上限 90°，再多就只在侧栏列（图上不硬塞，免得字叠字）
        var KIND_TYPE = { synonym: "syn", replace: "replace", category: "category" };
        var KIND_RANK = { synonym: 0, replace: 1, category: 2 };
        var syns = (s.synonyms || []).slice().sort(function (a, b) {
          return (KIND_RANK[a.kind] === undefined ? 9 : KIND_RANK[a.kind]) -
                 (KIND_RANK[b.kind] === undefined ? 9 : KIND_RANK[b.kind]);
        }).slice(0, 8);
        var nY = syns.length;
        var yGap = nY <= 1 ? 0 : Math.min(15, 90 / (nY - 1));
        syns.forEach(function (sy, j) {
          var low = String(sy.syn_word || "").toLowerCase();
          if (!low || drawn[low]) return;   // 同一近义词不重复画
          drawn[low] = 1;
          var k = "y" + i + "_" + j;
          var off = nY <= 1 ? 0 : (j - (nY - 1) / 2) * yGap;
          var ty = KIND_TYPE[sy.kind] || "syn";
          synDegs.push(deg + off);
          var yLabel = cut(sy.syn_word, 14);
          // 相邻两个词本来只隔 12°（弦长约 60px），13 个字母的标签有 85px 宽，
          // 一行排下来文字一定连在一起。所以一内一外交错摆：偶数贴 272 环、文字在下，
          // 奇数退到 298 环、文字翻到上方，两行错开就不会连读成一片
          var yRad = 272 + (j % 2) * 26;
          var yAbv = (j % 2) === 1;
          // 跨义项边界偶尔会跟隔壁义项的近义撞上（considerable 的 significant / important）：
          // 先把文字翻到另一侧，还撞才往外退一档，最多退到 320（外面是形近那圈 324）
          if (_clash(deg + off, yRad, 11, yLabel, yAbv)) {
            if (!_clash(deg + off, yRad, 11, yLabel, !yAbv)) yAbv = !yAbv;
            else { yRad = Math.min(320, yRad + 24); yAbv = !yAbv; }
          }
          nodes.push({ key: k, label: yLabel, type: ty, r: 11,
                       deg: deg + off, rad: yRad, abv: yAbv, wid: 0,
                       word: sy.syn_word, meta: sy.syn_meaning || "", senseIdx: i });
          _take(deg + off, yRad, 11, yLabel, null, yAbv);
          edges.push({ a: key, b: k, type: ty });
        });
        // 这条义项下没画出来的近义（含替换、同类）也算"已出现"，
        // 免得它们在后面的反向近义里以粉色重复出现、把关系类型显示错
        (s.synonyms || []).forEach(function (sy) {
          var low = String(sy.syn_word || "").toLowerCase();
          if (low) drawn[low] = 1;
        });
        var mc = collos.filter(function (c) { return c.sense_id === s.id; }).slice(0, 2);
        mc.forEach(function (c, j) {
          usedCollo[c.id] = 1;
          var k = "p" + i + "_" + j;
          var pLabel = cut(c.phrase, 15);
          // 搭配挂在义项旁边，但近义扇形和义项文字都在这一带，撞了就往外让
          var pCand = [[deg + 72 + j * 18, 206],
                       [deg - 72 - j * 18, 206],
                       [deg + 92 + j * 14, 232],
                       [deg - 92 - j * 14, 232],
                       [deg + 50 + j * 20, 248],
                       [deg - 50 - j * 20, 248]];
          var pDeg = pCand[0][0], pRad = pCand[0][1], pOk = false;
          for (var pc = 0; pc < pCand.length; pc++) {
            if (!_clash(pCand[pc][0], pCand[pc][1], 9, pLabel)) {
              pDeg = pCand[pc][0]; pRad = pCand[pc][1]; pOk = true; break;
            }
          }
          if (!pOk) {   // 常规位全撞：绕一圈找空位，宁可远一点也不压字
            for (var pa = 0; pa < 360; pa += 15) {
              if (!_clash(pa, 252, 9, pLabel)) { pDeg = pa; pRad = 252; break; }
            }
          }
          nodes.push({ key: k, label: pLabel, type: "collo", r: 9,
                       deg: pDeg, rad: pRad, wid: 0,
                       word: c.phrase, senseIdx: i });
          _take(pDeg, pRad, 9, pLabel);
          edges.push({ a: key, b: k, type: "collo" });
        });
      });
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
    var freeCollos = collos.filter(function (c) { return !usedCollo[c.id] && !c.sense_id; }).slice(0, 3);
    freeCollos.forEach(function (c, i) {
      var lb = cut(c.phrase, 15);
      var cand = [118, 42, 160, 200, 20, 240, 300, 340];
      var pick = cand[i % cand.length], pri = 206, ok = false;
      for (var q = 0; q < cand.length; q++) {
        if (!_clash(cand[q], 206, 9, lb)) { pick = cand[q]; ok = true; break; }
      }
      if (!ok) {   // 常规角度全被义项/近义占满：外扩一圈再绕整圈找空位
        var rrs = [232, 252, 272];
        for (var t2 = 0; t2 < rrs.length && !ok; t2++) {
          for (var a2 = 0; a2 < 360; a2 += 15) {
            if (!_clash(a2, rrs[t2], 9, lb)) { pick = a2; pri = rrs[t2]; ok = true; break; }
          }
        }
      }
      c.__deg = pick; c.__rad = pri;
      _take(pick, pri, 9, lb);
    });
    var simsAdd = (w.similar || []).filter(function (x) {
      var k = String(x.word || "").toLowerCase();
      return k && !drawn[k];
    });
    if (simsAdd.length) {
      var smLabels = simsAdd.map(function (x) { return x.word; });
      var smPlace = placeCluster(simsAdd.length, 14, 90,
        [118, 104, 132, 90, 148, 76, 162, 42, 58, 26, 200, 180, 0],
        13, 10, 238, 324, smLabels);
      var smAnchor = smPlace.anchor, smGap = smPlace.gap;
      nodes.push({ key: "smHub", label: "形近", type: "similar", r: 13,
                   deg: smAnchor, rad: 238 });
      _take(smAnchor, 238, 13, "形近");
      edges.push({ a: "c", b: "smHub", type: "similar" });
      simsAdd.forEach(function (x, i) {
        drawn[String(x.word).toLowerCase()] = 1;
        var key = "sm" + i;
        var smDeg = smAnchor + (i - (simsAdd.length - 1) / 2) * smGap;
        nodes.push({ key: key, label: x.word, type: "similar", r: 10,
                     deg: smDeg, rad: 324, wid: x.word_id || 0, word: x.word, meta: x.meaning || "" });
        _take(smDeg, 324, 10, x.word);
        edges.push({ a: "smHub", b: key, type: "similar" });
      });
    }

    // 反向近义：同样聚成一束挂在右下，中心 →「反向」枝节点 → 各词
    var inbs = (w.inbound || []).filter(function (x) {
      var k = String(x.word || "").toLowerCase();
      return k && !drawn[k];
    });
    if (inbs.length) {
      var inLabels = inbs.map(function (x) { return x.word; });
      var inPlace = placeCluster(inbs.length, 14, 96,
        [42, 56, 28, 70, 14, 84, 0, 118, 104, 132, 200, 180, 150],
        13, 10, 238, 324, inLabels);
      var inAnchor = inPlace.anchor, inGap = inPlace.gap;
      nodes.push({ key: "inHub", label: "反向", type: "inbound", r: 13,
                   deg: inAnchor, rad: 238 });
      _take(inAnchor, 238, 13, "反向");
      edges.push({ a: "c", b: "inHub", type: "inbound" });
      inbs.forEach(function (x, i) {
        drawn[String(x.word).toLowerCase()] = 1;
        var key = "in" + i;
        var inDeg = inAnchor + (i - (inbs.length - 1) / 2) * inGap;
        nodes.push({ key: key, label: x.word, type: "inbound", r: 10,
                     deg: inDeg, rad: 324, wid: x.id || 0, word: x.word,
                     meta: x.syn_meaning || x.meaning || "" });
        _take(inDeg, 324, 10, x.word);
        edges.push({ a: "inHub", b: key, type: "inbound" });
      });
    }

    // 游离搭配（没挂 sense_id）挂到中心：角度在上面已经挑好（c.__deg），这里只管画
    freeCollos.forEach(function (c, i) {
      var k = "pc" + i;
      nodes.push({ key: k, label: cut(c.phrase, 15), type: "collo", r: 9,
                   deg: (c.__deg === undefined ? 118 + i * 24 : c.__deg),
                   rad: (c.__rad === undefined ? 206 : c.__rad),
                   wid: 0, word: c.phrase });
      edges.push({ a: "c", b: k, type: "collo" });
    });

    // 第 5 类关系：同主题（按文章题材归类）。挂在图左侧外圈，是话题枢纽而不是近义词，
    // 所以用橙色、比近义/形近都大一号，点一下进话题词群页
    themeNames.forEach(function (t, i) {
      var key = "th" + i;
      var dy = themeNames.length === 1 ? 0 : (i - (themeNames.length - 1) / 2) * 76;
      nodes.push({ key: key, label: t, type: "theme", r: 20, wid: 0, fixed: true,
                   themeName: t, x: 228, y: 300 + dy });
      edges.push({ a: "c", b: key, type: "theme" });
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
      }
      // 标签默认在节点正下方；近义节点交错时，退到外圈的那些翻到上方，避免两行文字连读
      svg += '<text y="' + (n.abv ? -(n.r + 8) : (n.r + 17)) + '">' + esc(label) + "</text>";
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
        '<span><i style="background:#f58ab8"></i>反向近义</span>' +
        '<span><i style="background:#ff9f43"></i>同主题（话题）</span>' +
        '<span class="tip">点任意单词节点 → 进它自己的词群图 · 点义项 → 定位右侧 · 悬停高亮相邻</span>' +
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
    var simChips = (w.similar || []).map(function (x) {
      return '<a class="s-chip sim" data-w="' + esc(x.word) + '">' + esc(x.word) + "</a>";
    }).join("");
    var inChips = (w.inbound || []).map(function (x) {
      return '<a class="s-chip inb" data-w="' + esc(x.word) + '">' + esc(x.word) + "</a>";
    }).join("");
    var relBlock = (simChips || inChips)
      ? '<div class="side-title">关联词 · 通向其他词群图</div>' +
        '<div class="rel-box">' +
          (simChips ? '<div class="rel-line"><span class="rl-t">形近</span>' + simChips + "</div>" : "") +
          (inChips ? '<div class="rel-line"><span class="rl-t">反向近义</span>' + inChips + "</div>" : "") +
        "</div>"
      : "";

    // 第 5 类关系：同主题。话题名可以点，同话题的十几个高频词也能直接跳过去
    var thBlock = "";
    if (w.theme && w.theme.name) {
      var thNames = (w.theme.names || String(w.theme.name).split(",")).filter(Boolean);
      var thChips = (w.theme.words || []).map(function (x) {
        return '<a class="s-chip theme" data-w="' + esc(x.word) + '" title="' + esc(x.word + " · " + (x.meaning || "")) + '">' +
          esc(x.word) + "</a>";
      }).join("");
      thBlock = '<div class="side-title">同主题 · 第 5 类关系</div>' +
        '<div class="rel-box theme-box">' +
          '<div class="rel-line"><span class="rl-t">话题</span>' +
            thNames.map(function (t) {
              return '<a class="s-chip theme" data-theme="' + esc(t) + '">' + esc(t) + "</a>";
            }).join("") +
            '<em class="rl-n">共 ' + fmt(w.theme.total) + " 词</em></div>" +
          (thChips ? '<div class="rel-line"><span class="rl-t">同话题</span>' + thChips + "</div>" : "") +
        "</div>";
    }

    side.innerHTML =
      '<div class="side-head">' +
        '<div class="sh-word">' + esc(w.word) + "</div>" +
        '<div class="sh-meta">' + esc(w.phonetic || "—") + " · " + esc(w.level || "考研") + "</div>" +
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

  function renderWord(w) {
    var senses = w.senses || [];
    var syns = senses.reduce(function (n, s) { return n + (s.synonyms ? s.synonyms.length : 0); }, 0);
    var html =
      '<div class="dw-title"><div><h2>' + esc(w.word) + '</h2><div class="phon">' + esc(w.phonetic) + "</div></div>" +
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
          return '<div class="sense"><div class="st">' + (s.pos ? '<span class="p">' + esc(s.pos) + "</span>" : "") +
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
            return '<button class="chip" data-name="' + esc(s.word) + '" title="' + esc(s.meaning || "") + '">' +
              esc(s.word) + (s.phonetic ? '<span class="why">' + esc(s.phonetic) + "</span>" : "") + "</button>";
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
  async function openEdit(id) {
    S.editId = id ? parseInt(id, 10) : null;
    S.manualAdd = false;
    var w = null;
    if (S.editId) {
      try {
        w = (await api("/api/word/" + S.editId)).word;
      } catch (e) { toast(e.message); return; }
    }
    S.edit = w ? normalizeEdit(w) : {
      word: "", phonetic: "", pos: "", meaning: "", level: "考研",
      example: "", example_zh: "", senses: [{ pos: "", meaning: "", example: "", example_zh: "" }],
      synonyms: [], collocations: [], similar: [], similarGroup: null
    };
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
        synonyms.push({ sense_no: s.sense_no || i + 1, meaning: s.meaning, syn_word: x.syn_word, syn_meaning: x.syn_meaning });
      });
    });
    (w.orphan_synonyms || []).forEach(function (x) {
      synonyms.push({ sense_no: "", meaning: x.meaning, syn_word: x.syn_word, syn_meaning: x.syn_meaning });
    });
    var senseNoById = {};
    (w.senses || []).forEach(function (s, i) { senseNoById[s.id] = s.sense_no || i + 1; });
    return {
      word: w.word, phonetic: w.phonetic || "", pos: w.pos || "", meaning: w.meaning || "",
      level: w.level || "考研", example: w.example || "", example_zh: w.example_zh || "",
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
        field("词性", "pos", e.pos, "如 n. / v. / adj.") +
        field("等级", "level", e.level, "如 考研") +
        '<div class="field full"><label>核心释义 *</label><input data-f="meaning" value="' + esc(e.meaning) + '" placeholder="如 通道；使用权；访问"></div>' +
        '<div class="field full"><label>例句</label><input data-f="example" value="' + esc(e.example) + '" placeholder="Students have access to the library."></div>' +
        '<div class="field full"><label>例句翻译</label><input data-f="example_zh" value="' + esc(e.example_zh) + '" placeholder="学生可以使用图书馆。"></div>' +
      "</div>" +
      '<div class="sub-head"><h4>一词多义</h4><button class="btn sm" onclick="addSense()">+ 加义项</button></div>' +
      '<div id="senseRows"></div>' +
      '<div class="sub-head"><h4>一义多词（近义词）</h4><button class="btn sm" onclick="addSyn()">+ 加近义词</button></div>' +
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
    renderEditRows();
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
        '</span><button class="icon-btn" onclick="delSense(' + i + ')"><svg class="ico" style="width:13px;height:13px"><use href="#i-close"/></svg></button></div>' +
        '<input data-k="pos" value="' + esc(s.pos) + '" placeholder="词性，如 adj.">' +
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
          '<input data-k="sense_no" value="' + esc(s.sense_no) + '" placeholder="挂到第几个义项（填 1 2 3，可空）"></div>';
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
          '<input data-k="example" value="' + esc(c.example) + '" placeholder="例句"></div>';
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
    box.querySelectorAll("input").forEach(function (inp) {
      inp.addEventListener("input", function () {
        var i = +inp.closest(".row-box").dataset.i;
        S.edit[key][i][inp.dataset.k] = inp.value;
      });
    });
  }

  function addSense() {
    S.edit.senses.push({ pos: "", meaning: "", example: "", example_zh: "" });
    renderEditRows();
  }
  function delSense(i) { S.edit.senses.splice(i, 1); renderEditRows(); }
  function addSyn() {
    S.edit.synonyms.push({ sense_no: S.edit.senses.length ? "1" : "", syn_word: "", syn_meaning: "" });
    renderEditRows();
  }
  function delSyn(i) { S.edit.synonyms.splice(i, 1); renderEditRows(); }
  function addCollo() {
    S.edit.collocations.push({ phrase: "", meaning: "", example: "" });
    renderEditRows();
  }
  function delCollo(i) { S.edit.collocations.splice(i, 1); renderEditRows(); }
  function addSim() {
    S.edit.similar.push({ word: "", phonetic: "", pos: "", meaning: "" });
    renderEditRows();
  }
  function delSim(i) { S.edit.similar.splice(i, 1); renderEditRows(); }

  async function saveEdit() {
    var e = S.edit;
    if (!e) return;
    if (!e.word.trim() || !e.meaning.trim()) { toast("单词和核心释义不能为空"); return; }
    var payload = {
      word: e.word.trim(), phonetic: e.phonetic.trim(), pos: e.pos.trim(),
      meaning: e.meaning.trim(), level: e.level.trim() || "考研",
      example: e.example.trim(), example_zh: e.example_zh.trim(),
      senses: e.senses.filter(function (s) { return (s.meaning || "").trim(); }).map(function (s, i) {
        return { sense_no: i + 1, pos: s.pos, meaning: s.meaning, example: s.example, example_zh: s.example_zh };
      }),
      synonyms: e.synonyms.filter(function (s) { return (s.syn_word || "").trim(); }).map(function (s) {
        return { sense_no: s.sense_no, meaning: s.meaning || "", syn_word: s.syn_word, syn_meaning: s.syn_meaning };
      }),
      collocations: e.collocations.filter(function (c) { return (c.phrase || "").trim(); }).map(function (c) {
        return { sense_no: c.sense_no, phrase: c.phrase, meaning: c.meaning, example: c.example };
      }),
      similar: e.similar.filter(function (s) { return (s.word || "").trim(); }).map(function (s) {
        return { word: s.word, phonetic: s.phonetic, pos: s.pos, meaning: s.meaning };
      })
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
      if ((location.hash || "").indexOf("#/atlas") === 0) {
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
          box.innerHTML = j.items.slice(0, 7).map(function (w) {
            return '<div class="suggest-item" data-id="' + w.id + '"><b>' + esc(w.word) + "</b>" +
              "<span>" + esc(cut((shortPos(w.pos) ? shortPos(w.pos) + " " : "") + w.meaning, 30)) + "</span></div>";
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

  /* ------------------------------ 快捷键 ------------------------------ */
  function initKeys() {
    document.addEventListener("keydown", function (e) {
      if (document.getElementById("modal").classList.contains("open")) return;
      if (document.activeElement && /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
      var hash = location.hash || "#/home";
      if (hash.indexOf("#/study") === 0) {
        if (e.code === "Space") { e.preventDefault(); flipCard(); }
        if (e.key === "1") rate("unknown");
        if (e.key === "2") rate("fuzzy");
        if (e.key === "3") rate("known");
      }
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
    delWord: delWord, pickLetter: pickLetter, goBookPage: goBookPage, setSort: setSort,
    flipCard: flipCard, rate: rate, pickQuiz: pickQuiz, restartQuiz: restartQuiz,
    loadAffix: loadAffix, setAffixTab: setAffixTab, searchSimilar: searchSimilar,
    loadSimilarGroups: loadSimilarGroups, pageRead: function (id) { location.hash = "#/read/" + id; },
    pageStudy: pageStudy, goToBook: goToBook,
    addSense: addSense, delSense: delSense, addSyn: addSyn, delSyn: delSyn,
    addCollo: addCollo, delCollo: delCollo, addSim: addSim, delSim: delSim, toast: toast,
    setScope: setScope, removeFromBook: removeFromBook, restartStudy: restartStudy,
    quickAddFromLdoce: quickAddFromLdoce, expandManualAdd: expandManualAdd
  });

  boot();
})();