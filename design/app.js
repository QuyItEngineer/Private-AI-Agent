/* ============================================================
   Cung AI Agent — AI Document Agent (vanilla JS, no framework)
   Drop into any project. Replace ask()'s fake answer with a
   real fetch() to your backend when wiring up.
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
      errBody: "Mất kết nối tới kho chỉ mục. Thử lập chỉ mục lại hoặc hỏi lại sau giây lát.",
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
      errTitle: "Couldn’t answer",
      errBody: "Lost connection to the index. Try re-indexing or ask again in a moment.",
      newQ: "New question", ago: "just now", min: "min ago",
    },
  };

  const SUGGESTIONS = {
    vi: ["Chính sách nghỉ phép năm có gì mới?", "Quy trình onboarding cho nhân viên mới?", "Dữ liệu khách hàng được lưu ở đâu?"],
    en: ["What changed in the annual leave policy?", "How does onboarding work for new hires?", "Where is customer data stored?"],
  };

  const CORPUS = [
    { id: "hr-handbook", title: { vi: "Sổ tay Nhân sự 2026", en: "HR Handbook 2026" }, kind: "PDF", pages: 48 },
    { id: "leave-policy", title: { vi: "Chính sách Nghỉ phép", en: "Leave Policy" }, kind: "DOCX", pages: 6 },
    { id: "onboarding", title: { vi: "Hướng dẫn Onboarding", en: "Onboarding Guide" }, kind: "Notion", pages: 12 },
    { id: "security", title: { vi: "Chính sách Bảo mật Dữ liệu", en: "Data Security Policy" }, kind: "PDF", pages: 23 },
    { id: "infra", title: { vi: "Sơ đồ Hạ tầng", en: "Infrastructure Map" }, kind: "Confluence", pages: 9 },
  ];

  const ANSWERS = {
    leave: {
      vi: [
        { t: "Từ Q1/2026, số ngày phép năm tăng từ 12 lên **15 ngày** cho nhân viên chính thức, và được cộng dồn tối đa 5 ngày sang năm sau.", refs: ["leave-policy"] },
        { t: "Yêu cầu nghỉ phép cần gửi trước **3 ngày làm việc** qua cổng nội bộ; quản lý trực tiếp duyệt trong vòng 24 giờ.", refs: ["leave-policy", "hr-handbook"] },
        { t: "Nghỉ không lương và nghỉ chăm sóc gia đình được nêu chi tiết ở mục 4.2 của Sổ tay Nhân sự.", refs: ["hr-handbook"] },
      ],
      en: [
        { t: "From Q1 2026, annual leave increases from 12 to **15 days** for full-time staff, with up to 5 days carried over to the next year.", refs: ["leave-policy"] },
        { t: "Requests must be submitted **3 working days** in advance through the internal portal; managers approve within 24 hours.", refs: ["leave-policy", "hr-handbook"] },
        { t: "Unpaid and family-care leave are detailed in section 4.2 of the HR Handbook.", refs: ["hr-handbook"] },
      ],
    },
    onboard: {
      vi: [
        { t: "Onboarding kéo dài **2 tuần** gồm 3 giai đoạn: thiết lập tài khoản, đào tạo sản phẩm, và ghép cặp mentor.", refs: ["onboarding"] },
        { t: "Ngày đầu tiên tập trung vào cấp quyền truy cập và thiết lập máy; checklist tự động gửi qua email công ty.", refs: ["onboarding", "hr-handbook"] },
      ],
      en: [
        { t: "Onboarding runs **2 weeks** across 3 stages: account setup, product training, and mentor pairing.", refs: ["onboarding"] },
        { t: "Day one focuses on access provisioning and machine setup; the checklist is emailed automatically.", refs: ["onboarding", "hr-handbook"] },
      ],
    },
    data: {
      vi: [
        { t: "Dữ liệu khách hàng được lưu trong vùng **ap-southeast-1**, mã hoá AES-256 khi nghỉ và TLS 1.3 khi truyền.", refs: ["security", "infra"] },
        { t: "Quyền truy cập theo nguyên tắc tối thiểu; mọi truy vấn đều được ghi log và rà soát hàng quý.", refs: ["security"] },
      ],
      en: [
        { t: "Customer data is stored in the **ap-southeast-1** region, encrypted with AES-256 at rest and TLS 1.3 in transit.", refs: ["security", "infra"] },
        { t: "Access follows least-privilege; every query is logged and reviewed quarterly.", refs: ["security"] },
      ],
    },
    _default: {
      vi: [
        { t: "Dựa trên các tài liệu đã lập chỉ mục, đây là tóm tắt liên quan nhất đến câu hỏi của bạn. Cung AI Agent trích dẫn đoạn nguồn để bạn kiểm chứng.", refs: ["hr-handbook"] },
        { t: "Bạn có thể bấm vào thẻ nguồn bên dưới để mở đúng trang tài liệu, hoặc hỏi tiếp để đào sâu hơn.", refs: ["onboarding", "security"] },
      ],
      en: [
        { t: "Based on your indexed documents, here is the most relevant summary for your question. Cung AI Agent cites the source passages so you can verify.", refs: ["hr-handbook"] },
        { t: "Tap a source card below to open the exact page, or ask a follow-up to go deeper.", refs: ["onboarding", "security"] },
      ],
    },
  };

  function pickAnswer(q, lang) {
    const s = (q || "").toLowerCase();
    let key = "_default";
    if (/(phép|leave|nghỉ|vacation|holiday)/.test(s)) key = "leave";
    else if (/(onboard|nhân viên mới|new hire|tuyển|đào tạo|training)/.test(s)) key = "onboard";
    else if (/(dữ liệu|data|bảo mật|security|lưu|store|khách hàng|customer)/.test(s)) key = "data";
    return ANSWERS[key][lang];
  }

  const KIND_DOT = { PDF: "#B14A38", DOCX: "#3E6CA8", Notion: "#2B2620", Confluence: "#3E6CA8", Default: "#7E7A4E" };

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

  // parse "**bold**" markup into [{t, b}] segments
  function toSegments(text) {
    const out = [];
    text.split(/(\*\*[^*]+\*\*)/g).forEach((p) => {
      if (!p) return;
      if (p.startsWith("**") && p.endsWith("**")) out.push({ t: p.slice(2, -2), b: true });
      else out.push({ t: p, b: false });
    });
    return out;
  }

  /* ---------------------------------------------------------- state */
  const state = {
    lang: "vi", phase: "idle", // idle | thinking | streaming | done | error
    answer: [], revealed: 0, total: 0, submitted: "",
    reindex: "idle", updatedMin: 2,
  };
  let streamTimer = null, thinkTimer = null, reindexT1 = null, reindexT2 = null, shakeT = null;
  const STREAM_CPS = 7;    // characters revealed per tick
  const STREAM_TICK = 16;  // ms

  const clearTimers = () => {
    [streamTimer, thinkTimer].forEach((t) => t && clearInterval(t));
    [thinkTimer].forEach((t) => t && clearTimeout(t));
    clearTimeout(thinkTimer); clearInterval(streamTimer);
    streamTimer = thinkTimer = null;
  };

  const els = {};
  const T = () => STR[state.lang];

  /* ---------------------------------------------------------- render: chrome */
  function applyLang() {
    const s = T();
    document.documentElement.lang = state.lang;
    document.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = s[el.dataset.i18n]; });
    els.idxText.textContent = s.indexed(CORPUS.length);
    els.idxTime.textContent = `${s.updated} ${state.updatedMin === 0 ? s.ago : state.updatedMin + " " + s.min}`;
    els.sendLabel.textContent = s.send;
    els.newqLabel.textContent = s.newQ;
    els.input.placeholder = isActive() ? s.followup : s.placeholder;
    els.input.setAttribute("aria-label", s.placeholder);
    renderReindex();
    renderChips();
    // hero title
    if (isActive()) els.heroTitle.textContent = state.submitted;
    else els.heroTitle.innerHTML = `${esc(s.greetingA)}<br/>${esc(s.greetingB)}`;
    // re-render an existing answer in the new language
    if ((state.phase === "done" || state.phase === "streaming") && state.submitted) {
      state.answer = pickAnswer(state.submitted, state.lang);
      state.total = state.answer.reduce((n, p) => n + p.t.length, 0);
      renderResult();
    }
    // language toggle button states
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
      b.addEventListener("click", () => { els.input.value = text; ask(text); });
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
    // progress bar
    const old = els.reindex.querySelector(".reindex-bar");
    if (old) old.remove();
    if (st === "busy") {
      const bar = document.createElement("span");
      bar.className = "reindex-bar";
      bar.innerHTML = '<span class="reindex-fill"></span>';
      els.reindex.appendChild(bar);
    }
  }

  // toggle layout between idle / active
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

  /* ---------------------------------------------------------- render: error dot */
  function renderError() {
    // remove any existing dot
    const existing = els.composer.querySelector(".errwrap");
    if (existing) existing.remove();
    els.composer.classList.toggle("err", state.phase === "error");
    if (state.phase !== "error") return;

    const s = T();
    const wrap = document.createElement("div");
    wrap.className = "errwrap";
    wrap.innerHTML =
      `<button class="err-dot" type="button" aria-label="${esc(s.errTitle)}">${IC.alert}</button>` +
      `<div class="err-pop" role="alert" hidden>` +
        `<div class="err-pop-title">${esc(s.errTitle)}</div>` +
        `<div class="err-pop-body">${esc(s.errBody)}</div>` +
        `<button class="err-retry" type="button">${IC.alertSm} ${esc(s.reindex)}</button>` +
      `</div>`;
    const pop = wrap.querySelector(".err-pop");
    const show = () => { pop.hidden = false; };
    const hide = () => { pop.hidden = true; };
    wrap.addEventListener("mouseenter", show);
    wrap.addEventListener("mouseleave", hide);
    wrap.querySelector(".err-dot").addEventListener("click", () => { pop.hidden = !pop.hidden; });
    wrap.querySelector(".err-retry").addEventListener("click", () => ask(state.submitted));
    els.composer.insertBefore(wrap, els.send);
  }

  /* ---------------------------------------------------------- render: result */
  function bodyHtml(revealed, streaming) {
    let acc = 0;
    const paras = [];
    state.answer.forEach((p) => {
      const start = acc; acc += p.t.length;
      const vis = Math.max(0, Math.min(p.t.length, revealed - start));
      paras.push({ segs: toSegments(p.t), vis, len: p.t.length, shown: vis > 0 });
    });
    const lastShown = paras.reduce((idx, p, i) => (p.shown ? i : idx), -1);
    let html = "";
    paras.forEach((p, i) => {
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
    const ids = [...new Set(state.answer.flatMap((p) => p.refs))];
    const docs = ids.map((id) => CORPUS.find((d) => d.id === id)).filter(Boolean);
    if (!docs.length) return "";
    const cards = docs.map((d, i) => {
      const color = KIND_DOT[d.kind] || KIND_DOT.Default;
      return `<button class="source-card" type="button" title="${esc(d.title[state.lang])}">` +
        `<span class="source-n">${i + 1}</span>` +
        `<span class="source-icon" style="color:${color}">${IC.doc}</span>` +
        `<span class="source-meta"><span class="source-title">${esc(d.title[state.lang])}</span>` +
        `<span class="source-sub mono-label">${d.kind} · ${d.pages}p</span></span></button>`;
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

    if (state.phase === "thinking") {
      els.result.innerHTML =
        `<div class="answer"><div class="answer-head">` +
        `<span class="answer-avatar pulsing">${IC.spark}</span>` +
        `<span class="mono-label">${esc(s.thinking)}</span></div>` +
        `<div class="answer-body"><div class="shim" style="width:92%"></div>` +
        `<div class="shim" style="width:78%"></div><div class="shim" style="width:85%"></div></div></div>`;
      return;
    }

    // streaming or done — build the card shell once, then patch the body
    const streaming = state.phase === "streaming";
    if (!els.result.querySelector(".answer-extra")) {
      els.result.innerHTML =
        `<div class="answer"><div class="answer-head">` +
        `<span class="answer-avatar">${IC.spark}</span><span class="mono-label">Cung AI Agent</span></div>` +
        `<div class="answer-body"></div><div class="answer-extra"></div></div>`;
    }
    els.result.querySelector(".answer-body").innerHTML = bodyHtml(state.revealed, streaming);

    const extra = els.result.querySelector(".answer-extra");
    if (state.phase === "done") {
      extra.innerHTML = sourcesHtml() + actionsHtml();
      wireAnswerActions();
    } else {
      extra.innerHTML = "";
    }
  }

  function wireAnswerActions() {
    const copyBtn = els.result.querySelector("#copyBtn");
    if (!copyBtn) return;
    copyBtn.addEventListener("click", () => {
      const text = state.answer.map((p) => p.t.replace(/\*\*/g, "")).join("\n\n");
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

  /* ---------------------------------------------------------- actions */
  function ask(qRaw) {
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
    els.input.value = "";
    applyActive();
    renderSend();
    renderError();
    renderResult();

    const willError = /\b(error|lỗi|crash|fail)\b/i.test(q);
    thinkTimer = setTimeout(() => {
      if (willError) {
        state.phase = "error";
        renderSend(); renderError(); renderResult();
        return;
      }
      state.answer = pickAnswer(q, state.lang);
      state.total = state.answer.reduce((n, p) => n + p.t.length, 0);
      state.phase = "streaming";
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
    }, 1100);
  }

  function doReindex() {
    if (state.reindex === "busy") return;
    state.reindex = "busy";
    renderReindex();
    clearTimeout(reindexT1); clearTimeout(reindexT2);
    reindexT1 = setTimeout(() => {
      state.reindex = "done";
      state.updatedMin = 0;
      renderReindex();
      els.idxTime.textContent = `${T().updated} ${T().ago}`;
      reindexT2 = setTimeout(() => { state.reindex = "idle"; renderReindex(); }, 2200);
    }, 2300);
  }

  function reset() {
    clearTimers();
    state.phase = "idle"; state.answer = []; state.revealed = 0; state.submitted = "";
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
    ].forEach((id) => { els[id] = document.getElementById(id); });

    els.composer.addEventListener("submit", (e) => { e.preventDefault(); ask(); });
    els.reindex.addEventListener("click", doReindex);
    els.newq.addEventListener("click", reset);
    els.langToggle.querySelectorAll(".seg-btn").forEach((b) => {
      b.addEventListener("click", () => {
        if (b.dataset.lang === state.lang) return;
        state.lang = b.dataset.lang;
        applyLang();
      });
    });

    applyLang();
    renderChips();
    applyActive();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
