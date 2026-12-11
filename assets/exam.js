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
  var navPage = 0, NG_PAGE = 100, loaded = 0, pendingRestore = null, searchTimer = null, idb = null, certSlots = {};
  var userMoved = false;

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

  /* ---------- data load: progressive ingest + IndexedDB cache ---------- */
  function idbOpen() {
    return new Promise(function (res) {
      if (!window.indexedDB) return res(null);
      var rq;
      try { rq = indexedDB.open("nv-exam-cache", 1); } catch (e) { return res(null); }
      rq.onupgradeneeded = function () { rq.result.createObjectStore("parts"); };
      rq.onsuccess = function () { res(rq.result); };
      rq.onerror = function () { res(null); };
      rq.onblocked = function () { res(null); };
    });
  }
  function idbGet(db, key) {
    return new Promise(function (res) {
      if (!db) return res(null);
      try {
        var rq = db.transaction("parts", "readonly").objectStore("parts").get(key);
        rq.onsuccess = function () { res(rq.result || null); };
        rq.onerror = function () { res(null); };
      } catch (e) { res(null); }
    });
  }
  function idbPut(db, key, val) {
    if (!db) return;
    try { db.transaction("parts", "readwrite").objectStore("parts").put(val, key); } catch (e) {}
  }
  function loadMsgHtml() {
    var pct = meta.total ? (loaded / meta.total * 100).toFixed(1) : 0;
    return '<div class="loading"><div class="spinner"></div><div id="load-msg">正在加载题库… 已载入 ' + loaded + ' / ' + meta.total + '</div>'
      + '<div class="load-bar"><i id="load-fill" style="width:' + pct + '%"></i></div></div>';
  }
  function setLoad() {
    var msg = $("load-msg"), fill = $("load-fill"), chip = $("loadchip");
    if (msg) msg.textContent = "正在加载题库… 已载入 " + loaded + " / " + meta.total;
    if (fill) fill.style.width = (meta.total ? loaded / meta.total * 100 : 0) + "%";
    if (chip) {
      chip.hidden = loaded >= meta.total;
      chip.textContent = "加载中 " + loaded + " / " + meta.total;
    }
    var dl = $("bank-download"), hint = $("dl-hint");
    if (dl) dl.disabled = loaded < meta.total;
    if (hint) hint.textContent = loaded < meta.total
      ? "加载中 " + loaded + " / " + meta.total + "…"
      : meta.certs.length + " 科目 · " + meta.total + " 题 · JSON + Markdown + 说明";
  }
  function failLoad(err) {
    if (!questions.length) {
      $("card-host").innerHTML = '<div class="empty"><div class="em">⚠</div><h3>题库加载失败</h3><p>' + esc(err.message) + '</p><p style="margin-top:8px;font-size:12px">请通过本地服务器（python -m http.server）或线上站点访问本页，直接双击打开 file:// 会因浏览器安全策略无法加载数据。</p></div>';
    } else {
      var chip = $("loadchip");
      if (chip) { chip.hidden = false; chip.classList.add("err"); chip.textContent = "部分题库加载失败"; }
      toast("题库加载不完整：" + err.message);
    }
  }
  function ingest(c, pi, qs) {
    certSlots[c][pi] = qs;
    questions = []; byId = {};
    meta.certs.forEach(function (cc) {
      (certSlots[cc.id] || []).forEach(function (part) {
        if (!part) return;
        part.forEach(function (q) { questions.push(q); byId[q.id] = q; });
      });
    });
    loaded = questions.length;
    if (pendingRestore && byId[pendingRestore]) {
      state.lastId = pendingRestore; pendingRestore = null;
      computeList(true);
    } else computeList(false, !userMoved);
    setLoad();
    renderStats();
  }
  function loadAll() {
    var order = meta.certs.map(function (c) { return c.id; });
    var prio = state.filters.cert !== "all" ? state.filters.cert : null;
    if (!prio && state.lastId) order.forEach(function (c) { if (state.lastId.indexOf(c + "-") === 0) prio = c; });
    order.sort(function (a, b) {
      var pa = a === prio ? 0 : 1, pb = b === prio ? 0 : 1;
      if (pa !== pb) return pa - pb;
      return meta.files[a].bytes - meta.files[b].bytes;
    });
    order.forEach(function (c) {
      var parts = meta.files[c].parts;
      certSlots[c] = parts.map(function () { return null; });
      parts.forEach(function (p, pi) {
        var ver = meta.generated + "|" + p.bytes + "|" + p.count;
        idbGet(idb, p.file).then(function (rec) {
          if (rec && rec.v === ver && rec.questions) return rec.questions;
          return fetch("data/" + p.file).then(function (r) { if (!r.ok) throw new Error(p.file + " " + r.status); return r.json(); })
            .then(function (j) { idbPut(idb, p.file, { v: ver, questions: j.questions }); return j.questions; });
        }).then(function (qs) { ingest(c, pi, qs); }).catch(failLoad);
      });
    });
  }
  function boot() {
    fetch("data/exam_index.json").then(function (r) { if (!r.ok) throw new Error("index " + r.status); return r.json(); })
      .then(function (idx) {
        meta = idx;
        loadState();
        bind();
        buildFilters();
        buildGlossary();
        if (window.matchMedia("(max-width: 1080px)").matches) {
          $("deck").classList.add("collapsed");
          $("deck-toggle").setAttribute("aria-expanded", "false");
        }
        $("count-total").textContent = meta.total;
        $("prog-total").textContent = meta.total;
        $("count-shown").textContent = "…";
        pendingRestore = state.lastId;
        renderStats();
        setLoad();
        return idbOpen().then(function (db) { idb = db; loadAll(); });
      })
      .catch(failLoad);
  }

  /* ---------- filters UI ---------- */
  var CERT_EN = {
    "NCA-GENL": "NVIDIA-Certified Associate: Generative AI LLMs",
    "NCA-GENM": "NVIDIA-Certified Associate: Multimodal Generative AI",
    "NCA-AMAD": "NVIDIA-Certified Associate: AI Model and Application Development",
    "NCP-AAI": "NVIDIA-Certified Professional: Agentic AI",
    "NCP-GENL": "NVIDIA-Certified Professional: Generative AI LLMs"
  };
  function buildGlossary() {
    var host = $("glossary-certs");
    if (!host) return;
    host.innerHTML = meta.certs.map(function (c) {
      var en = CERT_EN[c.id] || "";
      var zh = c.label.split("· ")[1] || c.label;
      if (zh.slice(-c.level.length) === c.level) zh = zh.slice(0, -c.level.length).trim();
      return '<div class="gl-row" title="' + esc(en) + '"><span class="gl-code">' + esc(c.id) + '</span><div><b>'
        + esc(en.replace(/^NVIDIA-Certified (Associate|Professional): /, "")) + '</b><span>'
        + esc(zh) + " · " + esc(c.level) + " · " + c.count + " 题</span></div></div>";
    }).join("");
  }
  function pill(kind, val, label, count, extra) {
    return '<button type="button" class="pill' + (extra ? " " + extra : "") + (state.filters[kind] === val ? " on" : "") + '" data-kind="' + kind + '" data-val="' + esc(val) + '">' + esc(label) + (count != null ? '<span class="c">' + count + '</span>' : "") + '</button>';
  }
  function buildFilters() {
    var lv = { "入门级": 0, "工作级": 0 };
    meta.certs.forEach(function (c) { lv[c.level] += c.count; });
    $("f-level").innerHTML = pill("level", "all", "全部", meta.total) + pill("level", "入门级", "入门级 NCA", lv["入门级"]) + pill("level", "工作级", "工作级 NCP", lv["工作级"]);
    var ch = pill("cert", "all", "全部", meta.total);
    meta.certs.forEach(function (c) { ch += pill("cert", c.id, c.id, c.count); });
    $("f-cert").innerHTML = ch;
    document.querySelectorAll("#f-cert .pill").forEach(function (p) { if (CERT_EN[p.dataset.val]) p.title = CERT_EN[p.dataset.val]; });
    var tp = pill("topic", "all", "全部", meta.total);
    meta.topics.forEach(function (t) { tp += pill("topic", t.id, t.id, t.count, "topic"); });
    $("f-topic").innerHTML = tp;
    $("f-type").innerHTML = pill("type", "all", "全部", meta.total) + pill("type", "single", "单选", meta.counts.single) + pill("type", "multi", "多选", meta.counts.multi) + pill("type", "open", "开放", meta.counts.open);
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
  function hay(q) {
    if (q._hay == null) {
      q._hay = (q.stem + " " + q.options.map(function (o) { return o.text; }).join(" ") + " " + q.tag + " " + (q.explanation || "") + " " + q.topic + " " + q.cert + " " + q.reference_points.join(" ")).toLowerCase();
    }
    return q._hay;
  }
  function computeList(restore, pinFirst) {
    var prevId = filtered[cur] ? filtered[cur].id : null;
    var f = state.filters, terms = (f.q || "").trim().toLowerCase().split(/\s+/).filter(Boolean);
    var arr = questions;
    if (state.view === "wrong") arr = arr.filter(isWrong);
    else if (state.view === "star") arr = arr.filter(function (q) { return !!state.stars[q.id]; });
    if (f.level !== "all") arr = arr.filter(function (q) { return q.level === f.level; });
    if (f.cert !== "all") arr = arr.filter(function (q) { return q.cert === f.cert; });
    if (f.topic !== "all") arr = arr.filter(function (q) { return q.topic === f.topic; });
    if (f.type !== "all") arr = arr.filter(function (q) { return q.type === f.type; });
    if (terms.length) arr = arr.filter(function (q) { return terms.every(function (t) { return hay(q).indexOf(t) !== -1; }); });
    filtered = arr;
    var want = restore ? state.lastId : (pinFirst ? null : prevId);
    var idx = want ? filtered.findIndex(function (q) { return q.id === want; }) : -1;
    cur = idx >= 0 ? idx : 0;
    navPage = Math.floor(cur / NG_PAGE);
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
    var pages = Math.max(1, Math.ceil(filtered.length / NG_PAGE));
    if (navPage > pages - 1) navPage = pages - 1;
    if (navPage < 0) navPage = 0;
    var start = navPage * NG_PAGE, end = Math.min(filtered.length, start + NG_PAGE);
    for (var i = start; i < end; i++) {
      var q = filtered[i];
      var b = document.createElement("button");
      b.type = "button"; b.className = "ng"; b.dataset.idx = i;
      b.textContent = i + 1;
      b.title = q.id + " · " + q.stem.slice(0, 40);
      ngClass(b, q, i);
      frag.appendChild(b); ngEls.push(b);
    }
    host.innerHTML = ""; host.appendChild(frag);
    var pg = $("ng-page");
    if (pg) pg.textContent = filtered.length ? (start + 1) + "–" + end + " / " + filtered.length : "0 / 0";
    var pp = $("ng-prev"), pn = $("ng-next");
    if (pp) pp.disabled = navPage <= 0;
    if (pn) pn.disabled = navPage >= pages - 1;
  }
  function ngClass(b, q, i) {
    b.className = "ng";
    if (isCorrect(q)) b.classList.add("done-ok");
    else if (isWrong(q)) b.classList.add("done-bad");
    if (state.stars[q.id]) b.classList.add("starred");
    if (i === cur) b.classList.add("cur");
  }
  function updateNav(i) { var j = i - navPage * NG_PAGE; if (ngEls[j] && filtered[i]) ngClass(ngEls[j], filtered[i], i); }
  function updateNavActive() {
    var page = Math.floor(cur / NG_PAGE);
    if (page !== navPage) { navPage = page; buildNav(); }
    ngEls.forEach(function (b, j) { b.classList.toggle("cur", navPage * NG_PAGE + j === cur); });
    var q = current();
    var lbl = filtered.length ? (cur + 1) + " / " + filtered.length : "0 / 0";
    $("idx-label").textContent = lbl; $("idx-label-m").textContent = lbl;
    $("prev").disabled = cur <= 0; $("next").disabled = cur >= filtered.length - 1;
    document.querySelectorAll('.mobilenav [data-action="prev"]').forEach(function (b) { b.disabled = cur <= 0; });
    document.querySelectorAll('.mobilenav [data-action="next"]').forEach(function (b) { b.disabled = cur >= filtered.length - 1; });
    var st = $("star");
    if (q) { st.classList.toggle("on", !!state.stars[q.id]); st.textContent = state.stars[q.id] ? "★" : "☆"; st.disabled = false; }
    else st.disabled = true;
    var el = ngEls[cur - navPage * NG_PAGE];
    if (el) el.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  function jump(i) {
    if (i < 0 || i >= filtered.length) return;
    userMoved = true;
    cur = i; navPage = Math.floor(i / NG_PAGE);
    buildNav(); renderCard(); updateNavActive(); save();
  }
  function nav(d) { jump(cur + d); }

  /* ---------- card ---------- */
  function renderCard() {
    var host = $("card-host"), q = current();
    if (!q) {
      if (meta && loaded < meta.total) { host.innerHTML = loadMsgHtml(); return; }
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

  /* ---------- stats (derived from saved state, independent of load progress) ---------- */
  function renderStats() {
    var done = 0, ok = 0, k;
    for (k in state.attempts) { var a = state.attempts[k]; if (a && a.graded) { done++; if (a.correct) ok++; } }
    for (k in state.open) { done++; if (state.open[k] === "mastered") ok++; }
    var bad = Object.keys(state.wrong).length;
    var star = Object.keys(state.stars).length;
    var total = meta ? meta.total : questions.length;
    var todo = Math.max(0, total - done);
    $("prog-done").textContent = done;
    $("prog-acc").textContent = (ok + bad) ? Math.round(ok / (ok + bad) * 100) + "%" : "—";
    $("prog-bar").style.width = (total ? done / total * 100 : 0) + "%";
    $("lg-ok").textContent = ok; $("lg-bad").textContent = bad; $("lg-star").textContent = star; $("lg-todo").textContent = todo;
    $("mini-star").textContent = star; $("mini-bad").textContent = bad;
    $("seg-all").textContent = total; $("seg-wrong").textContent = bad; $("seg-star").textContent = star;
  }

  /* ---------- mutations ---------- */
  function selectKey(key) {
    var q = current(); if (!q || q.type === "open") return;
    userMoved = true;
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
    userMoved = true;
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
    userMoved = true;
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
    userMoved = true;
    state.view = v; save(); computeList(false); renderStats();
    $("practice").scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function setFilter(kind, val) {
    userMoved = true;
    state.filters[kind] = (state.filters[kind] === val) ? "all" : val;
    save(); computeList(false);
  }
  function setSearch(v) {
    userMoved = true;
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

  /* ---------- bank zip export (no deps; deflate-raw when available, store fallback) ---------- */
  var CRC_T = (function () {
    var t = new Uint32Array(256);
    for (var n = 0; n < 256; n++) {
      var c = n;
      for (var k = 0; k < 8; k++) c = (c & 1) ? (0xEDB88320 ^ (c >>> 1)) : (c >>> 1);
      t[n] = c >>> 0;
    }
    return t;
  })();
  function crc32(u8) {
    var c = 0xFFFFFFFF;
    for (var i = 0; i < u8.length; i++) c = CRC_T[(c ^ u8[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
  }
  function dosDateTime(d) {
    return {
      time: (d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1),
      date: ((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate()
    };
  }
  function deflateRaw(u8) {
    if (typeof CompressionStream === "undefined") return Promise.resolve(null);
    try {
      var stream = new Blob([u8]).stream().pipeThrough(new CompressionStream("deflate-raw"));
      return new Response(stream).arrayBuffer().then(function (buf) { return new Uint8Array(buf); })
        .catch(function () { return null; });
    } catch (e) { return Promise.resolve(null); }
  }
  function buildZip(entries) {
    var now = dosDateTime(new Date());
    var enc = new TextEncoder();
    return Promise.all(entries.map(function (en) {
      var data = typeof en.data === "string" ? enc.encode(en.data) : en.data;
      return deflateRaw(data).then(function (comp) {
        var useDeflate = comp && comp.length < data.length;
        return { name: enc.encode(en.name), data: data, payload: useDeflate ? comp : data, method: useDeflate ? 8 : 0, crc: crc32(data) };
      });
    })).then(function (files) {
      var chunks = [], central = [], offset = 0;
      files.forEach(function (f) {
        var lh = new DataView(new ArrayBuffer(30));
        lh.setUint32(0, 0x04034b50, true); lh.setUint16(4, 20, true); lh.setUint16(6, 0x0800, true);
        lh.setUint16(8, f.method, true); lh.setUint16(10, now.time, true); lh.setUint16(12, now.date, true);
        lh.setUint32(14, f.crc, true); lh.setUint32(18, f.payload.length, true); lh.setUint32(22, f.data.length, true);
        lh.setUint16(26, f.name.length, true); lh.setUint16(28, 0, true);
        chunks.push(new Uint8Array(lh.buffer), f.name, f.payload);
        var ch = new DataView(new ArrayBuffer(46));
        ch.setUint32(0, 0x02014b50, true); ch.setUint16(4, 20, true); ch.setUint16(6, 20, true); ch.setUint16(8, 0x0800, true);
        ch.setUint16(10, f.method, true); ch.setUint16(12, now.time, true); ch.setUint16(14, now.date, true);
        ch.setUint32(16, f.crc, true); ch.setUint32(20, f.payload.length, true); ch.setUint32(24, f.data.length, true);
        ch.setUint16(28, f.name.length, true);
        ch.setUint32(42, offset, true);
        central.push(new Uint8Array(ch.buffer), f.name);
        offset += 30 + f.name.length + f.payload.length;
      });
      var cdSize = central.reduce(function (s, c) { return s + c.length; }, 0);
      var eo = new DataView(new ArrayBuffer(22));
      eo.setUint32(0, 0x06054b50, true); eo.setUint16(8, files.length, true); eo.setUint16(10, files.length, true);
      eo.setUint32(12, cdSize, true); eo.setUint32(16, offset, true);
      return new Blob(chunks.concat(central, [new Uint8Array(eo.buffer)]), { type: "application/zip" });
    });
  }
  function bankMarkdown(c, qs) {
    var h = "# " + c.label + "\n\n> 非官方社区回忆·模拟题，仅供学习参考；科目代码对照 NVIDIA 官方认证。\n\n";
    qs.forEach(function (q, i) {
      h += "### " + (i + 1) + ". [" + q.topic + "] " + q.stem + "\n";
      if (q.type === "open") {
        h += "参考要点：\n" + q.reference_points.map(function (r) { return "- " + r; }).join("\n") + "\n\n";
      } else {
        h += q.options.map(function (o) { return "- " + o.key + ". " + o.text; }).join("\n") + "\n";
        h += "答案：" + q.answer.join("、") + "\n";
        h += (q.explanation ? "解析：" + q.explanation : "解析：（暂无）") + "\n\n";
      }
    });
    return h;
  }
  function bankReadme() {
    var L = [];
    L.push("NVIDIA AI 应用认证 · 社区题库打包");
    L.push("生成日期：" + meta.generated + "　总计 " + meta.total + " 题（单选 " + meta.counts.single + " / 多选 " + meta.counts.multi + " / 开放 " + meta.counts.open + "；带解析 " + meta.counts.with_explanation + "）");
    L.push("");
    L.push("科目与代码释义：");
    L.push("  NCA = NVIDIA-Certified Associate（助理级·入门）；NCP = NVIDIA-Certified Professional（专业级·中级）");
    L.push("  GENL = Generative AI LLMs；GENM = Multimodal Generative AI；AMAD = AI Model and Application Development；AAI = Agentic AI");
    meta.certs.forEach(function (c) {
      L.push("  " + c.id + "　" + (CERT_EN[c.id] || "") + "　" + c.level + "　" + c.count + " 题");
    });
    L.push("");
    L.push("文件说明：json/ 每科目一个 JSON（cert/count/questions）；md/ 每科目一个可读 Markdown（题干/选项/答案/解析）；exam_index.json 为索引与计数。");
    L.push("");
    L.push("免责声明：" + meta.disclaimer);
    L.push("官方认证：https://www.nvidia.cn/training/certification/");
    L.push("在线练习：https://weicyang.github.io/NV-courses/exam.html");
    return L.join("\n") + "\n";
  }
  function downloadBank() {
    if (loaded < meta.total) { toast("题库仍在加载，请稍候…"); return; }
    var btn = $("bank-download");
    btn.disabled = true; btn.textContent = "… 打包中";
    setTimeout(function () {
      var entries = [
        { name: "nv-exam-bank/README.txt", data: bankReadme() },
        { name: "nv-exam-bank/exam_index.json", data: JSON.stringify(meta) }
      ];
      meta.certs.forEach(function (c) {
        var qs = questions.filter(function (q) { return q.cert === c.id; });
        entries.push({ name: "nv-exam-bank/json/" + c.id + ".json", data: JSON.stringify({ cert: c.id, count: qs.length, questions: qs }) });
        entries.push({ name: "nv-exam-bank/md/" + c.id + ".md", data: bankMarkdown(c, qs) });
      });
      buildZip(entries).then(function (blob) {
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url; a.download = "nv-exam-bank-" + meta.generated.replace(/-/g, "") + ".zip";
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(url); }, 4000);
        toast("已开始下载题库包（约 " + (blob.size / 1048576).toFixed(1) + " MB）");
      }).catch(function (e) {
        toast("打包失败：" + e.message);
      }).then(function () {
        btn.disabled = false; btn.textContent = "⬇ 下载题库 ZIP";
      });
    }, 30);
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
      case "ng-prev": if (navPage > 0) { navPage--; buildNav(); } break;
      case "ng-next": if ((navPage + 1) * NG_PAGE < filtered.length) { navPage++; buildNav(); } break;
      case "ng-cur": navPage = Math.floor(cur / NG_PAGE); buildNav(); updateNavActive(); break;
      case "glossary": var g = $("glossary"); g.hidden = !g.hidden; el.setAttribute("aria-expanded", String(!g.hidden)); el.classList.toggle("on", !g.hidden); break;
      case "download-bank": downloadBank(); break;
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
    s.addEventListener("input", function () {
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(function () { setSearch(s.value); }, 140);
    });
    s.addEventListener("keydown", function (e) { if (e.key === "Escape") { if (searchTimer) clearTimeout(searchTimer); s.value = ""; setSearch(""); s.blur(); } });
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
    window.addEventListener("resize", function () { var el = ngEls[cur - navPage * NG_PAGE]; if (el) el.scrollIntoView({ block: "nearest" }); });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();