/* NV 在线做题 · practice engine (vanilla JS, no deps). Reuses site.js for theme. */
(function () {
  "use strict";
  var LS = "nv-exam-v1";
  var $ = function (id) { return document.getElementById(id); };
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  /* ---------- state ---------- */
  var questions = [], byId = {}, meta = null;
  var state = { attempts: {}, open: {}, stars: {}, wrong: {}, view: "all", filters: { level: "all", cert: "all", topic: "all", type: "all", q: "" }, lastId: null };
  var filtered = [], cur = 0, revealed = {}, ngEls = [];
  var flashTimer = null, toastTimer = null, undoSnapshot = null;

  function loadState() {
    try {
      var raw = localStorage.getItem(LS);
      if (raw) {
        var s = JSON.parse(raw);
        if (s && typeof s === "object") {
          state.attempts = s.attempts || {}; state.open = s.open || {}; state.stars = s.stars || {}; state.wrong = s.wrong || {};
          state.view = s.view || "all"; state.lastId = s.lastId || null;
          if (s.filters) state.filters = Object.assign(state.filters, s.filters);
        }
      }
    } catch (e) {}
  }
  function save() {
    state.lastId = filtered[cur] ? filtered[cur].id : state.lastId;
    try { localStorage.setItem(LS, JSON.stringify(state)); } catch (e) {}
  }

  /* ---------- derived helpers ---------- */
  function attempt(id) { return state.attempts[id]; }
  function isAnswered(q) {
    if (q.type === "open") return !!state.open[q.id];
    var a = attempt(q.id); return !!(a && a.graded);
  }
  function isCorrect(q) {
    if (q.type === "open") return state.open[q.id] === "mastered";
    var a = attempt(q.id); return !!(a && a.graded && a.correct);
  }
  function isWrong(q) { return !!state.wrong[q.id]; }
  function setEq(a, b) {
    if (a.length !== b.length) return false;
    var s = {}; a.forEach(function (k) { s[k] = 1; });
    return b.every(function (k) { return s[k]; });
  }
  function current() { return filtered[cur]; }

  /* ---------- data load ---------- */
  function boot() {
    fetch("data/exam_index.json").then(function (r) { if (!r.ok) throw new Error("index " + r.status); return r.json(); })
      .then(function (idx) {
        meta = idx;
        var certs = Object.keys(idx.files);
        return Promise.all(certs.map(function (c) {
          return fetch("data/" + idx.files[c].file).then(function (r) { if (!r.ok) throw new Error(c + " " + r.status); return r.json(); });
        }));
      })
      .then(function (parts) {
        parts.forEach(function (p) { p.questions.forEach(function (q) { questions.push(q); }); });
        questions.forEach(function (q) {
          byId[q.id] = q;
          q._hay = (q.stem + " " + q.options.map(function (o) { return o.text; }).join(" ") + " " + q.tag + " " + (q.explanation || "") + " " + q.topic + " " + q.cert + " " + q.reference_points.join(" ")).toLowerCase();
        });
        loadState();
        buildFilters();
        bind();
        if (window.matchMedia("(max-width: 1080px)").matches) {
          $("deck").classList.add("collapsed");
          $("deck-toggle").setAttribute("aria-expanded", "false");
        }
        computeList(true);
        renderStats();
        $("count-total").textContent = meta.total;
        $("prog-total").textContent = meta.total;
      })
      .catch(function (err) {
        $("card-host").innerHTML = '<div class="empty"><div class="em">⚠</div><h3>题库加载失败</h3><p>' + esc(err.message) + '</p><p style="margin-top:8px;font-size:12px">请通过本地服务器（python -m http.server）或线上站点访问本页，直接双击打开 file:// 会因浏览器安全策略无法加载数据。</p></div>';
      });
  }

  /* ---------- filters UI ---------- */
  function pill(kind, val, label, count, extra) {
    return '<button type="button" class="pill' + (extra ? " " + extra : "") + (state.filters[kind] === val ? " on" : "") + '" data-kind="' + kind + '" data-val="' + esc(val) + '">' + esc(label) + (count != null ? '<span class="c">' + count + '</span>' : "") + '</button>';
  }
  function buildFilters() {
    var lv = { "all": 0, "入门级": 0, "工作级": 0 };
    questions.forEach(function (q) { lv[q.level]++; });
    $("f-level").innerHTML = pill("level", "all", "全部", meta.total) + pill("level", "入门级", "入门级 NCA", lv["入门级"]) + pill("level", "工作级", "工作级 NCP", lv["工作级"]);
    var ch = pill("cert", "all", "全部", meta.total);
    meta.certs.forEach(function (c) { ch += pill("cert", c.id, c.id, c.count); });
    $("f-cert").innerHTML = ch;
    var tp = pill("topic", "all", "全部", meta.total);
    meta.topics.forEach(function (t) { tp += pill("topic", t.id, t.id, t.count, "topic"); });
    $("f-topic").innerHTML = tp;
    var ty = { single: 0, multi: 0, open: 0 };
    questions.forEach(function (q) { ty[q.type]++; });
    $("f-type").innerHTML = pill("type", "all", "全部", meta.total) + pill("type", "single", "单选", ty.single) + pill("type", "multi", "多选", ty.multi) + pill("type", "open", "开放", ty.open);
    $("search").value = state.filters.q || "";
    $("search-wrap").classList.toggle("has", !!state.filters.q);
  }
  function refreshFilterActive() {
    document.querySelectorAll(".pill").forEach(function (p) {
      p.classList.toggle("on", state.filters[p.dataset.kind] === p.dataset.val);
    });
    document.querySelectorAll("#seg button").forEach(function (b) { b.classList.toggle("on", b.dataset.view === state.view); });
    document.querySelectorAll(".top nav [data-view]").forEach(function (a) {
      a.classList.toggle("active", a.dataset.view === state.view);
      a.style.color = a.dataset.view === state.view ? "var(--nv-deep)" : "";
      a.style.fontWeight = a.dataset.view === state.view ? "650" : "";
    });
  }

  /* ---------- list / navigation ---------- */
  function computeList(restore) {
    var prevId = filtered[cur] ? filtered[cur].id : null;
    var f = state.filters, terms = (f.q || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
    var arr = questions;
    if (state.view === "wrong") arr = arr.filter(isWrong);
    else if (state.view === "star") arr = arr.filter(function (q) { return !!state.stars[q.id]; });
    if (f.level !== "all") arr = arr.filter(function (q) { return q.level === f.level; });
    if (f.cert !== "all") arr = arr.filter(function (q) { return q.cert === f.cert; });
    if (f.topic !== "all") arr = arr.filter(function (q) { return q.topic === f.topic; });
    if (f.type !== "all") arr = arr.filter(function (q) { return q.type === f.type; });
    if (terms.length) arr = arr.filter(function (q) { return terms.every(function (t) { return q._hay.indexOf(t) !== -1; }); });
    filtered = arr;
    var want = restore ? state.lastId : prevId;
    var idx = want ? filtered.findIndex(function (q) { return q.id === want; }) : -1;
    cur = idx >= 0 ? idx : 0;
    buildNav();
    $("count-shown").textContent = filtered.length;
    $("navgrid-wrap").hidden = filtered.length === 0;
    renderCard();
    refreshFilterActive();
    updateNavActive();
  }
  function buildNav() {
    var host = $("navgrid"), frag = document.createDocumentFragment();
    ngEls = [];
    filtered.forEach(function (q, i) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "ng"; b.dataset.idx = i;
      b.textContent = i + 1;
      b.title = q.id + " · " + q.stem.slice(0, 40);
      ngClass(b, q, i);
      frag.appendChild(b); ngEls.push(b);
    });
    host.innerHTML = ""; host.appendChild(frag);
  }
  function ngClass(b, q, i) {
    b.className = "ng";
    if (isCorrect(q)) b.classList.add("done-ok");
    else if (isWrong(q)) b.classList.add("done-bad");
    if (state.stars[q.id]) b.classList.add("starred");
    if (i === cur) b.classList.add("cur");
  }
  function updateNav(i) { if (ngEls[i]) ngClass(ngEls[i], filtered[i], i); }
  function updateNavActive() {
    ngEls.forEach(function (b, i) { b.classList.toggle("cur", i === cur); });
    var q = current();
    var lbl = filtered.length ? (cur + 1) + " / " + filtered.length : "0 / 0";
    $("idx-label").textContent = lbl; $("idx-label-m").textContent = lbl;
    $("prev").disabled = cur <= 0; $("next").disabled = cur >= filtered.length - 1;
    document.querySelectorAll('.mobilenav [data-action="prev"]').forEach(function (b) { b.disabled = cur <= 0; });
    document.querySelectorAll('.mobilenav [data-action="next"]').forEach(function (b) { b.disabled = cur >= filtered.length - 1; });
    var st = $("star");
    if (q) { st.classList.toggle("on", !!state.stars[q.id]); st.textContent = state.stars[q.id] ? "★" : "☆"; st.disabled = false; }
    else st.disabled = true;
    if (ngEls[cur]) ngEls[cur].scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  function jump(i) { if (i < 0 || i >= filtered.length) return; cur = i; renderCard(); updateNavActive(); save(); }
  function nav(d) { jump(cur + d); }

  /* ---------- card ---------- */
  function renderCard() {
    var host = $("card-host"), q = current();
    if (!q) {
      var msg = state.view === "wrong" ? "错题本是空的——答错的题会自动收进来。" : state.view === "star" ? "还没有收藏题——点右上角 ☆ 收藏本题。" : "没有符合筛选条件的题目，试试放宽筛选或清空搜索。";
      host.innerHTML = '<div class="empty"><div class="em">' + (state.view === "star" ? "☆" : state.view === "wrong" ? "✓" : "⌕") + '</div><h3>这里空空如也</h3><p>' + msg + '</p></div>';
      return;
    }
    var a = attempt(q.id), graded = q.type !== "open" && a && a.graded;
    var typeLabel = q.type === "single" ? "单选" : q.type === "multi" ? "多选" : "开放";
    var h = '<article class="card in" data-id="' + esc(q.id) + '">';
    h += '<div class="meta">'
      + '<span class="mchip id">' + esc(q.id) + '</span>'
      + '<span class="mchip cert">' + esc(q.cert) + '</span>'
      + '<span class="mchip topic">' + esc(q.topic) + '</span>'
      + (q.tag ? '<span class="mchip">' + esc(q.tag) + '</span>' : "")
      + '<span class="mchip type ' + q.type + '">' + typeLabel + '</span>'
      + '</div>';
    h += '<div class="stem">' + esc(q.stem) + '</div>';

    if (q.type === "open") {
      var assessed = state.open[q.id];
      var show = revealed[q.id] || assessed;
      if (!show) {
        h += '<div class="actions"><button class="btn primary" type="button" data-action="reveal">显示参考要点</button><span class="hint">开放题 · 自评掌握程度</span></div>';
      } else {
        h += '<div class="refwrap"><h4>参考要点</h4><ul>' + q.reference_points.map(function (r) { return "<li>" + esc(r) + "</li>"; }).join("") + '</ul></div>';
        h += '<div class="selfrow">'
          + '<button class="btn' + (assessed === "mastered" ? " primary" : "") + '" type="button" data-action="assess" data-val="mastered">✓ 已掌握</button>'
          + '<button class="btn' + (assessed === "review" ? " primary" : "") + '" type="button" data-action="assess" data-val="review">↻ 待复习</button>'
          + (assessed ? '<button class="btn" type="button" data-action="retry">清除自评</button>' : "")
          + '</div>';
        if (assessed) h += '<div class="verdict ' + (assessed === "mastered" ? "ok" : "bad") + '"><span class="big">' + (assessed === "mastered" ? "✓" : "↻") + '</span>' + (assessed === "mastered" ? "已标记为掌握" : "已加入错题本，稍后复习") + '</div>';
      }
    } else {
      var sel = (a && a.sel) || [];
      h += '<div class="opts">';
      q.options.forEach(function (o) {
        var cls = "opt", mark = "";
        if (graded) {
          cls += " locked";
          var isAns = q.answer.indexOf(o.key) !== -1, isSel = sel.indexOf(o.key) !== -1;
          if (isAns) { cls += " correct"; mark = "✓"; }
          else if (isSel) { cls += " wrong"; mark = "✗"; }
          else cls += " dim";
        } else if (sel.indexOf(o.key) !== -1) cls += " sel";
        h += '<button type="button" class="' + cls + '" data-key="' + o.key + '">'
          + '<span class="key">' + o.key + '</span><span class="txt">' + esc(o.text) + '</span>'
          + (mark ? '<span class="mark">' + mark + '</span>' : "") + '</button>';
      });
      h += '</div>';
      h += '<div class="actions">';
      if (q.type === "multi" && !graded) h += '<button class="btn primary" type="button" data-action="submit"' + (sel.length ? "" : " disabled") + '>提交本题</button><span class="hint">可多选 · 数字键 1–' + q.options.length + ' 切换 · Enter 提交</span>';
      else if (graded) h += '<button class="btn" type="button" data-action="retry">重做本题</button><span class="hint">← / → 翻题 · B 收藏</span>';
      else h += '<span class="hint">点击选项即判分 · 数字键 1–' + q.options.length + ' 快速作答</span>';
      h += '</div>';
      if (graded) {
        var ok = a.correct;
        h += '<div class="verdict ' + (ok ? "ok" : "bad") + '"><span class="big">' + (ok ? "✓" : "✗") + '</span>' + (ok ? "回答正确" : "回答错误") + ' · 正确答案 ' + q.answer.join("、") + '</div>';
        if (q.explanation) h += '<div class="expl"><span class="lab">解析</span>' + esc(q.explanation) + '</div>';
        else h += '<div class="expl none"><span class="lab">解析</span>本题暂无解析，正确答案已高亮。</div>';
      }
    }
    h += '</article>';
    host.innerHTML = h;
  }
  function flash(ok) {
    var c = $("card-host").querySelector(".card");
    if (!c) return;
    c.classList.remove("ok-flash", "bad-flash");
    void c.offsetWidth;
    c.classList.add(ok ? "ok-flash" : "bad-flash");
    if (flashTimer) clearTimeout(flashTimer);
    flashTimer = setTimeout(function () { c.classList.remove("ok-flash", "bad-flash"); }, 600);
  }

  /* ---------- stats ---------- */
  function renderStats() {
    var done = 0, ok = 0, bad = 0, star = 0;
    questions.forEach(function (q) {
      if (isAnswered(q)) done++;
      if (isCorrect(q)) ok++;
      if (isWrong(q)) bad++;
    });
    star = Object.keys(state.stars).length;
    var todo = questions.length - done;
    $("prog-done").textContent = done;
    $("prog-acc").textContent = (ok + bad) ? Math.round(ok / (ok + bad) * 100) + "%" : "—";
    $("prog-bar").style.width = (questions.length ? done / questions.length * 100 : 0) + "%";
    $("lg-ok").textContent = ok; $("lg-bad").textContent = bad; $("lg-star").textContent = star; $("lg-todo").textContent = todo;
    $("mini-star").textContent = star; $("mini-bad").textContent = bad;
    $("seg-all").textContent = questions.length; $("seg-wrong").textContent = bad; $("seg-star").textContent = star;
  }

  /* ---------- mutations ---------- */
  function selectKey(key) {
    var q = current(); if (!q || q.type === "open") return;
    var a = attempt(q.id);
    if (a && a.graded) return;
    if (q.type === "single") {
      state.attempts[q.id] = { sel: [key], graded: true, correct: q.answer.indexOf(key) !== -1 && q.answer.length === 1 };
      afterAnswer(q);
    } else {
      if (!a) a = state.attempts[q.id] = { sel: [], graded: false, correct: false };
      var i = a.sel.indexOf(key);
      if (i === -1) a.sel.push(key); else a.sel.splice(i, 1);
      a.sel.sort();
      save(); renderCard();
    }
  }
  function submitMulti() {
    var q = current(); if (!q || q.type !== "multi") return;
    var a = attempt(q.id); if (!a || !a.sel.length || a.graded) return;
    a.graded = true; a.correct = setEq(a.sel, q.answer);
    afterAnswer(q);
  }
  function afterAnswer(q) {
    if (isCorrect(q)) delete state.wrong[q.id]; else state.wrong[q.id] = 1;
    save();
    var wasWrongView = state.view === "wrong";
    renderCard(); updateNav(cur); renderStats();
    flash(isCorrect(q));
    if (wasWrongView && !isWrong(q)) { computeList(false); }
    updateNavActive();
  }
  function retry() {
    var q = current(); if (!q) return;
    delete state.attempts[q.id]; delete state.open[q.id]; delete revealed[q.id];
    save();
    if (state.view === "wrong" || state.view === "star") computeList(false);
    else { renderCard(); updateNav(cur); updateNavActive(); }
    renderStats();
  }
  function reveal() { var q = current(); if (q) { revealed[q.id] = true; renderCard(); } }
  function assess(val) {
    var q = current(); if (!q || q.type !== "open") return;
    state.open[q.id] = val; revealed[q.id] = true;
    if (val === "mastered") delete state.wrong[q.id]; else state.wrong[q.id] = 1;
    save();
    var wasWrong = state.view === "wrong";
    renderCard(); updateNav(cur); renderStats(); flash(val === "mastered");
    if (wasWrong && val === "mastered") computeList(false);
    updateNavActive();
  }
  function toggleStar() {
    var q = current(); if (!q) return;
    var on = !state.stars[q.id];
    if (on) state.stars[q.id] = 1; else delete state.stars[q.id];
    save(); updateNav(cur); renderStats(); updateNavActive();
    if (state.view === "star" && !on) computeList(false);
    toast(on ? "已收藏 ★" : "已取消收藏");
  }
  function setView(v) {
    if (state.view === v) return;
    state.view = v; save(); computeList(false); renderStats();
    $("practice").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function setFilter(kind, val) {
    state.filters[kind] = (state.filters[kind] === val) ? "all" : val;
    save(); computeList(false);
  }
  function setSearch(v) {
    state.filters.q = v; $("search-wrap").classList.toggle("has", !!v);
    save(); computeList(false);
  }
  function resetAll() {
    undoSnapshot = JSON.stringify({ attempts: state.attempts, open: state.open, wrong: state.wrong });
    state.attempts = {}; state.open = {}; state.wrong = {}; revealed = {};
    save(); computeList(false); renderStats();
    toast("已重置练习进度（收藏保留）", function () {
      if (undoSnapshot) { var s = JSON.parse(undoSnapshot); state.attempts = s.attempts; state.open = s.open; state.wrong = s.wrong || {}; undoSnapshot = null; save(); computeList(false); renderStats(); toast("已恢复进度"); }
    });
  }

  /* ---------- toast ---------- */
  function toast(msg, undo) {
    var t = $("toast");
    t.innerHTML = esc(msg) + (undo ? ' <span class="undo" id="toast-undo">撤销</span>' : "");
    t.classList.add("show");
    if (undo) { var u = $("toast-undo"); if (u) u.onclick = function () { undo(); t.classList.remove("show"); }; }
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, undo ? 6000 : 2200);
  }

  /* ---------- events ---------- */
  function doAction(act, el) {
    switch (act) {
      case "prev": nav(-1); break;
      case "next": nav(1); break;
      case "star": toggleStar(); break;
      case "submit": submitMulti(); break;
      case "retry": retry(); break;
      case "reveal": reveal(); break;
      case "assess": assess(el.dataset.val); break;
      case "reset": resetAll(); break;
      case "clear-search": setSearch(""); $("search").value = ""; $("search").focus(); break;
      case "ribbon": $("ribbon").hidden = true; document.body.classList.add("ribbon-off"); break;
      case "deck": var d = $("deck"); d.classList.toggle("collapsed"); el.setAttribute("aria-expanded", String(!d.classList.contains("collapsed"))); break;
    }
  }
  function bind() {
    document.addEventListener("click", function (e) {
      var opt = e.target.closest(".opt");
      if (opt && !opt.classList.contains("locked")) { selectKey(opt.dataset.key); return; }
      var ng = e.target.closest(".ng"); if (ng) { jump(+ng.dataset.idx); return; }
      var pill = e.target.closest(".pill"); if (pill) { setFilter(pill.dataset.kind, pill.dataset.val); return; }
      var act = e.target.closest("[data-action]"); if (act) { doAction(act.dataset.action, act); return; }
      var vw = e.target.closest("[data-view]"); if (vw) { e.preventDefault(); setView(vw.dataset.view); return; }
    });
    var s = $("search");
    s.addEventListener("input", function () { setSearch(s.value); });
    s.addEventListener("keydown", function (e) { if (e.key === "Escape") { s.value = ""; setSearch(""); s.blur(); } });
    document.addEventListener("keydown", function (e) {
      var tag = (e.target.tagName || "").toLowerCase();
      if (tag === "input" || tag === "textarea" || e.metaKey || e.ctrlKey || e.altKey) {
        if (e.key === "Escape" && tag === "input") { /* handled above */ }
        return;
      }
      var q = current();
      if (e.key === "/") { e.preventDefault(); s.focus(); return; }
      if (e.key === "ArrowLeft") { e.preventDefault(); nav(-1); return; }
      if (e.key === "ArrowRight") { e.preventDefault(); nav(1); return; }
      if (e.key === "b" || e.key === "B") { toggleStar(); return; }
      if (!q) return;
      if (e.key === "Enter") {
        if (q.type === "multi") { var a = attempt(q.id); if (a && !a.graded && a.sel.length) { submitMulti(); } else nav(1); }
        else if (q.type === "open") { if (!revealed[q.id] && !state.open[q.id]) reveal(); else nav(1); }
        else { var a2 = attempt(q.id); if (a2 && a2.graded) nav(1); }
        return;
      }
      if (/^[1-9]$/.test(e.key) && q.type !== "open") {
        var i = +e.key - 1;
        if (i < q.options.length) { e.preventDefault(); selectKey(q.options[i].key); }
      }
    });
    window.addEventListener("resize", function () { if (ngEls[cur]) ngEls[cur].scrollIntoView({ block: "nearest" }); });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();