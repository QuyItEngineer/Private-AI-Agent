/* ============================================================
   Cung AI Agent — AI Document Agent (wired to FastAPI backend)
   ============================================================ */
(function () {
  "use strict";

  /* ---------------------------------------------------------- i18n */
  const STR = {
    vi: {
      kicker: "Trợ lý tài liệu",
      greetingA: "Hỏi gì", greetingB: "cũng được.",
      sub: "Đặt câu hỏi bằng ngôn ngữ tự nhiên — Cung AI Agent tìm trong kho tài liệu đã lập chỉ mục và trả lời kèm nguồn.",
      placeholder: "Hỏi về tài liệu của bạn…",
      followup: "Hỏi tiếp…",
      send: "Hỏi", suggestions: "Gợi ý", sources: "Nguồn tham khảo",
      indexed: (n) => `${n} tài liệu đã lập chỉ mục`,
      updated: "cập nhật", reindex: "Lập chỉ mục lại",
      reindexing: "Đang lập chỉ mục…", reindexed: "Đã cập nhật chỉ mục",
      copy: "Sao chép", copied: "Đã chép", helpful: "Câu trả lời này hữu ích?",
      thinking: "Đang đọc tài liệu…",
      errTitle: "Không thể trả lời",
      errBody: "Đã xảy ra lỗi khi xử lý câu hỏi. Thử lại sau giây lát.",
      newQ: "Câu hỏi mới", ago: "vừa xong", min: "phút trước",
    },
    en: {
      kicker: "Document agent",
      greetingA: "Ask", greetingB: "anything.",
      sub: "Ask in plain language — Cung AI Agent searches your indexed corpus and answers with sources.",
      placeholder: "Ask about your documents…",
      followup: "Ask a follow-up…",
      send: "Ask", suggestions: "Suggested", sources: "Sources",
      indexed: (n) => `${n} documents indexed`,
      updated: "updated", reindex: "Re-index",
      reindexing: "Re-indexing…", reindexed: "Index updated",
      copy: "Copy", copied: "Copied", helpful: "Was this helpful?",
      thinking: "Reading documents…",
      errTitle: "Couldn't answer",
      errBody: "Something went wrong while processing your question. Please try again.",
      newQ: "New question", ago: "just now", min: "min ago",
    },
  };

  const SUGGESTIONS = {
    vi: ["API authentication hoạt động thế nào?", "API rate limit là bao nhiêu?", "Quy trình deploy gồm những bước nào?"],
    en: ["How does API authentication work?", "What is the API rate limit?", "What are the deployment steps?"],
  };

  const KIND_DOT = { md: "#5C7250", docx: "#3E6CA8", xlsx: "#7E7A4E", Default: "#6E6557" };

  /* ---------------------------------------------------------- icons */
  const IC = {
    arrowUp: '<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V6M6 11l6-6 6 6"/></svg>',
    refresh: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-1.6 5"/><path d="M20 4v5h-5"/></svg>',
    check: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12.5l5 5 11-11"/></svg>',
    checkSm: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12.5l5 5 11-11"/></svg>',
    alert: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8.5v4.2"/><circle cx="12" cy="16.4" r="0.4" fill="currentColor" stroke="none"/><path d="M10.3 3.9 2.6 17.5a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>',
    alertSm: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11a8 8 0 1 0-1.6 5"/><path d="M20 4v5h-5"/></svg>',
    copy: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2.5"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/></svg>',
    doc: '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 16.5h4"/></svg>',
    spark: '<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2c.5 4.2 1.8 5.5 6 6-4.2.5-5.5 1.8-6 6-.5-4.2-1.8-5.5-6-6 4.2-.5 5.5-1.8 6-6Z"/></svg>',
    up: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 11v9H4a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3Z"/><path d="M7 11l4-7a2 2 0 0 1 2 1.5L12.5 9H18a2 2 0 0 1 2 2.3l-1.1 6A2 2 0 0 1 17 19H7"/></svg>',
    down: '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" style="transform:rotate(180deg)"><path d="M7 11v9H4a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3Z"/><path d="M7 11l4-7a2 2 0 0 1 2 1.5L12.5 9H18a2 2 0 0 1 2 2.3l-1.1 6A2 2 0 0 1 17 19H7"/></svg>',
    spin: '<span class="send-spin"></span>',
  };

  /* ---------------------------------------------------------- helpers */
  const $ = (s) => document.querySelector(s);
  const esc = (s) => s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));

  function toSegments(text) {
    const out = [];
    text.split(/(\*\*[^*]+\*\*)/g).forEach((p) => {
      if (!p) return;
      if (p.startsWith("**") && p.endsWith("**")) out.push({ t: p.slice(2, -2), b: true });
      else out.push({ t: p, b: false });
    });
    return out;
  }

  function fileExt(name) {
    const dot = name.lastIndexOf(".");
    return dot >= 0 ? name.slice(dot + 1).toLowerCase() : "";
  }

  /* ---------------------------------------------------------- state */
  const state = {
    lang: "vi", phase: "idle",
    answerText: "",        // raw answer string from backend
    answerChunks: [],      // source chunks from backend
    revealed: 0, total: 0, submitted: "",
    reindex: "idle", updatedMin: 2,
    errDetail: "",
  };
  let streamTimer = null, shakeT = null;
  const STREAM_CPS = 7;
  const STREAM_TICK = 16;

  const clearTimers = () => {
    if (streamTimer) { clearInterval(streamTimer); streamTimer = null; }
  };

  const els = {};
  const T = () => STR[state.lang];

  /* ---------------------------------------------------------- render: chrome */
  function applyLang() {
    const s = T();
    document.documentElement.lang = state.lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = s[el.dataset.i18n]; });
    els.sendLabel.textContent = s.send;
    els.newqLabel.textContent = s.newQ;
    els.input.placeholder = isActive() ? s.followup : s.placeholder;
    els.input.setAttribute("aria-label", s.placeholder);
    renderReindex();
    renderChips();
    if (isActive()) els.heroTitle.textContent = state.submitted;
    else els.heroTitle.innerHTML = `${esc(s.greetingA)}<br/>${esc(s.greetingB)}`;
    els.langToggle.querySelectorAll(".seg-btn").forEach((b) => {
      const on = b.dataset.lang === state.lang;
      b.classList.toggle("on", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
    });
  }

  function isActive() { return state.phase !== "idle"; }

  function renderChips() {
    els.chipsRow.innerHTML = "";
    SUGGESTIONS[state.lang].forEach((text) => {
      const b = document.createElement("button");
      b.className = "chip";
      b.type = "button";
      b.textContent = text;
      b.addEventListener("click", () => { els.input.value = text; askBackend(text); });
      els.chipsRow.appendChild(b);
    });
  }

  function renderReindex() {
    const s = T();
    const st = state.reindex;
    els.reindex.classList.toggle("busy", st === "busy");
    els.reindex.classList.toggle("done", st === "done");
    els.reindex.disabled = st === "busy";
    els.reindexIc.innerHTML = st === "done" ? IC.check : IC.refresh;
    els.reindexLabel.textContent = st === "busy" ? s.reindexing : st === "done" ? s.reindexed : s.reindex;
    const old = els.reindex.querySelector(".reindex-bar");
    if (old) old.remove();
    if (st === "busy") {
      const bar = document.createElement("span");
      bar.className = "reindex-bar";
      bar.innerHTML = '<span class="reindex-fill"></span>';
      els.reindex.appendChild(bar);
    }
  }

  function applyActive() {
    const active = isActive();
    els.canvas.classList.toggle("is-active", active);
    els.hero.classList.toggle("mini", active);
    els.composerWrap.classList.toggle("docked", active);
    els.heroKicker.style.display = active ? "none" : "";
    els.heroSub.style.display = active ? "none" : "";
    els.chips.style.display = active ? "none" : "";
    els.newq.hidden = !active;
    els.input.placeholder = active ? T().followup : T().placeholder;
    if (active) els.heroTitle.textContent = state.submitted;
    else els.heroTitle.innerHTML = `${esc(T().greetingA)}<br/>${esc(T().greetingB)}`;
  }

  /* ---------------------------------------------------------- render: send button */
  function renderSend() {
    const busy = state.phase === "thinking" || state.phase === "streaming";
    els.send.disabled = busy;
    els.sendIc.innerHTML = busy ? IC.spin : IC.arrowUp;
  }

  /* ---------------------------------------------------------- render: error */
  function renderError() {
    const existing = els.composer.querySelector(".errwrap");
    if (existing) existing.remove();
    els.composer.classList.toggle("err", state.phase === "error");
    if (state.phase !== "error") return;

    const s = T();
    const wrap = document.createElement("div");
    wrap.className = "errwrap";
    const bodyText = state.errDetail || s.errBody;
    wrap.innerHTML =
      `<button class="err-dot" type="button" aria-label="${esc(s.errTitle)}">${IC.alert}</button>` +
      `<div class="err-pop" role="alert" hidden>` +
        `<div class="err-pop-title">${esc(s.errTitle)}</div>` +
        `<div class="err-pop-body">${esc(bodyText)}</div>` +
        `<button class="err-retry" type="button">${IC.alertSm} Retry</button>` +
      `</div>`;
    const pop = wrap.querySelector(".err-pop");
    wrap.addEventListener("mouseenter", () => { pop.hidden = false; });
    wrap.addEventListener("mouseleave", () => { pop.hidden = true; });
    wrap.querySelector(".err-dot").addEventListener("click", () => { pop.hidden = !pop.hidden; });
    wrap.querySelector(".err-retry").addEventListener("click", () => askBackend(state.submitted));
    els.composer.insertBefore(wrap, els.send);
  }

  /* ---------------------------------------------------------- render: result */
  function buildParagraphs() {
    // Split answer text into paragraphs, each as {t: string}
    return state.answerText.split(/\n\n+/).filter(Boolean).map((t) => ({ t: t.trim() }));
  }

  function bodyHtml(revealed, streaming) {
    const paras = buildParagraphs();
    let acc = 0;
    const items = [];
    paras.forEach((p) => {
      const start = acc; acc += p.t.length;
      const vis = Math.max(0, Math.min(p.t.length, revealed - start));
      items.push({ segs: toSegments(p.t), vis, len: p.t.length, shown: vis > 0 });
    });
    const lastShown = items.reduce((idx, p, i) => (p.shown ? i : idx), -1);
    let html = "";
    items.forEach((p, i) => {
      if (!p.shown) return;
      let used = 0, inner = "";
      for (const seg of p.segs) {
        if (used >= p.vis) break;
        const take = Math.min(seg.t.length, p.vis - used);
        const chunk = esc(seg.t.slice(0, take));
        inner += seg.b ? `<strong>${chunk}</strong>` : chunk;
        used += seg.t.length;
      }
      const caret = streaming && i === lastShown && p.vis < p.len ? '<span class="caret"></span>' : "";
      html += `<p class="answer-p">${inner}${caret}</p>`;
    });
    return html;
  }

  function sourcesHtml() {
    const s = T();
    const chunks = state.answerChunks;
    if (!chunks.length) return "";

    // Deduplicate by source_file
    const seen = new Set();
    const unique = [];
    chunks.forEach((c) => {
      if (!seen.has(c.source_file)) {
        seen.add(c.source_file);
        unique.push(c);
      }
    });

    const cards = unique.map((c, i) => {
      const ext = fileExt(c.source_file);
      const color = KIND_DOT[ext] || KIND_DOT.Default;
      const pct = Math.round(c.similarity * 100);
      return `<button class="source-card" type="button" title="${esc(c.source_file)}">` +
        `<span class="source-n">${i + 1}</span>` +
        `<span class="source-icon" style="color:${color}">${IC.doc}</span>` +
        `<span class="source-meta"><span class="source-title">${esc(c.source_file)}</span>` +
        `<span class="source-sub mono-label">${ext.toUpperCase()} · chunk #${c.chunk_index} · ${pct}%</span></span></button>`;
    }).join("");
    return `<div class="answer-sources"><div class="mono-label sources-label">${esc(s.sources)}</div>` +
      `<div class="sources-grid">${cards}</div></div>`;
  }

  function actionsHtml() {
    const s = T();
    return `<div class="answer-actions">` +
      `<button class="act" id="copyBtn" type="button">${IC.copy}<span id="copyLabel">${esc(s.copy)}</span></button>` +
      `<span class="act-divider"></span>` +
      `<span class="act-label">${esc(s.helpful)}</span>` +
      `<button class="act icon-only" type="button" aria-label="up">${IC.up}</button>` +
      `<button class="act icon-only" type="button" aria-label="down">${IC.down}</button>` +
      `</div>`;
  }

  function renderResult() {
    const s = T();
    if (state.phase === "idle" || state.phase === "error") { els.result.innerHTML = ""; return; }

    const qBubble = `<div class="q-bubble" style="text-align:right;margin-bottom:16px;">` +
      `<span style="display:inline-block;background:var(--ink);color:var(--surface-hi);padding:10px 16px;border-radius:var(--radius-sm);font-size:calc(15px * var(--type-scale));max-width:80%;text-align:left;">${esc(state.submitted)}</span></div>`;

    if (state.phase === "thinking") {
      els.result.innerHTML = qBubble +
        `<div class="answer"><div class="answer-head">` +
        `<span class="answer-avatar pulsing">${IC.spark}</span>` +
        `<span class="mono-label">${esc(s.thinking)}</span></div>` +
        `<div class="answer-body"><div class="shim" style="width:92%"></div>` +
        `<div class="shim" style="width:78%"></div><div class="shim" style="width:85%"></div></div></div>`;
      return;
    }

    const streaming = state.phase === "streaming";
    if (!els.result.querySelector(".answer-extra")) {
      els.result.innerHTML = qBubble +
        `<div class="answer"><div class="answer-head">` +
        `<span class="answer-avatar">${IC.spark}</span><span class="mono-label">Cung AI Agent</span></div>` +
        `<div class="answer-body"></div><div class="answer-extra"></div></div>`;
    }
    els.result.querySelector(".answer-body").innerHTML = bodyHtml(state.revealed, streaming);

    const extra = els.result.querySelector(".answer-extra");
    if (state.phase === "done") {
      extra.innerHTML = actionsHtml();
      wireAnswerActions();
    } else {
      extra.innerHTML = "";
    }
  }

  function wireAnswerActions() {
    const copyBtn = els.result.querySelector("#copyBtn");
    if (!copyBtn) return;
    copyBtn.addEventListener("click", () => {
      const text = state.answerText;
      if (navigator.clipboard) navigator.clipboard.writeText(text).catch(() => {});
      copyBtn.querySelector("svg").outerHTML = IC.checkSm;
      copyBtn.querySelector("#copyLabel").textContent = T().copied;
      setTimeout(() => {
        copyBtn.querySelector("svg").outerHTML = IC.copy;
        const lbl = copyBtn.querySelector("#copyLabel");
        if (lbl) lbl.textContent = T().copy;
      }, 1600);
    });
  }

  /* ---------------------------------------------------------- stream animation */
  function startStream() {
    state.phase = "streaming";
    state.revealed = 0;
    state.total = state.answerText.length;
    renderSend();
    renderResult();

    streamTimer = setInterval(() => {
      state.revealed += STREAM_CPS;
      if (state.revealed >= state.total) {
        state.revealed = state.total;
        clearInterval(streamTimer); streamTimer = null;
        state.phase = "done";
        renderSend();
        renderResult();
      } else {
        const body = els.result.querySelector(".answer-body");
        if (body) body.innerHTML = bodyHtml(state.revealed, true);
      }
    }, STREAM_TICK);
  }

  /* ---------------------------------------------------------- API calls */
  async function askBackend(qRaw) {
    const q = (qRaw != null ? qRaw : els.input.value).trim();
    if (!q) {
      els.composer.classList.add("shake");
      clearTimeout(shakeT);
      shakeT = setTimeout(() => els.composer.classList.remove("shake"), 450);
      return;
    }
    clearTimers();
    state.submitted = q;
    state.revealed = 0;
    state.phase = "thinking";
    state.errDetail = "";
    els.input.value = "";
    applyActive();
    renderSend();
    renderError();
    renderResult();

    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: q }),
      });
      const data = await res.json();

      if (data.error) {
        state.phase = "error";
        state.errDetail = data.error;
        renderSend(); renderError(); renderResult();
        return;
      }

      state.answerText = data.answer || "";
      state.answerChunks = data.chunks || [];
      startStream();

    } catch (err) {
      state.phase = "error";
      state.errDetail = err.message || "Cannot connect to server.";
      renderSend(); renderError(); renderResult();
    }
  }

  async function doReindex() {
    if (state.reindex === "busy") return;
    state.reindex = "busy";
    renderReindex();

    try {
      const res = await fetch("/api/reindex", { method: "POST" });
      const data = await res.json();
      state.reindex = data.error ? "idle" : "done";
      if (!data.error) {
        state.updatedMin = 0;
        els.idxTime.textContent = `${T().updated} ${T().ago}`;
      }
    } catch (err) {
      state.reindex = "idle";
    }
    renderReindex();
    if (state.reindex === "done") {
      setTimeout(() => { state.reindex = "idle"; renderReindex(); }, 2200);
    }
  }

  function reset() {
    clearTimers();
    state.phase = "idle"; state.answerText = ""; state.answerChunks = [];
    state.revealed = 0; state.submitted = ""; state.errDetail = "";
    els.input.value = "";
    applyActive(); renderSend(); renderError(); renderResult();
    setTimeout(() => els.input.focus(), 50);
  }

  /* ---------------------------------------------------------- boot */
  function boot() {
    [
      "stage", "canvas", "hero", "heroKicker", "heroTitle", "heroSub",
      "composerWrap", "composer", "input", "send", "sendIc", "sendLabel",
      "reindex", "reindexIc", "reindexLabel", "newq", "newqLabel",
      "chips", "chipsRow", "idxText", "idxTime", "langToggle", "result",
    ].forEach((id) => { els[id] = document.getElementById(id) || document.createElement("span"); });

    els.composer.addEventListener("submit", (e) => { e.preventDefault(); askBackend(); });
    els.reindex.addEventListener("click", doReindex);
    els.newq.addEventListener("click", reset);
    els.langToggle.querySelectorAll(".seg-btn").forEach((b) => {
      b.addEventListener("click", () => {
        if (b.dataset.lang === state.lang) return;
        state.lang = b.dataset.lang;
        applyLang();
      });
    });

    // Fetch initial index info
    fetch("/api/info").then(r => r.json()).then(data => {
      // Could update index status here in the future
    }).catch(() => {});

    applyLang();
    renderChips();
    applyActive();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
