// OrderLens Application Script

const SAMPLE_ORDERS = {
  perfect:
    "Please machine 10 units of an electronics mounting flange. Material: Aluminium 6061-T6. Overall dimensions are 120mm x 80mm x 15mm with general tolerance ±0.125mm. Finish: Bead blasting. Wall thickness is 3.5mm throughout with minimum internal corner radius of 3.2mm. Holes are 6mm diameter drilled through 15mm depth. We need delivery in 14 business days.",
  combo:
    "Please manufacture 10 pieces of a precision enclosure body, dimensions 120mm x 80mm x 40mm. The design features pocket wall thickness of 0.6mm and specifies a very tight linear tolerance of ±0.005mm across the pocket walls. Finish: Bead blasting. Needed within 15 business days. (Note: material type is not specified).",
  rush:
    "Urgent order: 15 sensor brackets in Aluminium 7075-T6, dimensions 70mm x 50mm x 25mm, tolerance ±0.05mm. Required finish: Black Type II Anodized. Must have delivery on site in 2 business days for an urgent field repair.",
  magnesium:
    "Quote request for 4 ultra-lightweight housings in Magnesium AZ31B. Dimensions 90mm x 90mm x 40mm, tolerance ±0.1mm, as-machined, 10 business days."
};

const START_TRANSLATIONS = {
  en: {
    hero_title: "Get your metal part order right the first time.",
    hero_sub: "OrderLens checks your order before it reaches the factory, and tells you what to fix in plain words.",
    cta_start: "Start checking my order",
    problem_title: "The problem",
    problem_1: "Ordering a custom metal part has many small details.",
    problem_2: "If one detail is missing, or cannot be made, the factory has to write back.",
    problem_3: "Then you wait. Sometimes for days.",
    flow_1: "Customer",
    flow_2: "order",
    flow_3: '"Something is missing"',
    flow_4: "back and forth",
    flow_5: "days lost",
    does_title: "What OrderLens does",
    does_1: "You describe your part.",
    does_2: "OrderLens checks it against the factory's own rules.",
    does_3: "It shows what is missing or risky, and how to fix it.",
    does_4: "The engineer gets a one-page summary to review.",
    how_title: "How to use it",
    how_1: "Describe your part. Write what you need, or pick a sample.",
    how_2: "See what is wrong. Red means must fix. Yellow means fix if you can. Green means good.",
    how_3: "Fix and send. The engineer gets a clear one-page summary.",
    action_title: "See it in action",
    before_label: "Before",
    before_text: '"Make 10 enclosures. Very precise. Bead blasted. Need in 15 days."',
    after_label: "After (OrderLens finds)",
    after_text: '"1. Material is missing. 2. The wall is too thin to hold that precision. 3. The precision asked is too tight for this wall."',
    btn_try_example: "Try this example",
    helps_title: "Who this helps",
    helps_1: "Customers: fewer mistakes and faster answers.",
    helps_2: "Engineers: less back-and-forth and clearer orders.",
    helps_3: "The factory: faster orders without more people.",
    words_title: "Words explained",
    word_tol_term: "Tolerance",
    word_tol_def: "How exact a part must be. A small number means very exact and costs more.",
    word_fin_term: "Finish",
    word_fin_def: "The surface look or coating after cutting, such as bead blasting.",
    word_wall_term: "Wall thickness",
    word_wall_def: "How thick a thin wall of the part is.",
    word_red_term: "Must fix (red)",
    word_red_def: "The factory cannot make it this way.",
    word_yellow_term: "Fix if you can (yellow)",
    word_yellow_def: "It can be made, but there is a risk.",
    honesty_text: "This is a demo with SAMPLE data. It is not a real factory's rules. Every answer comes from documents you can open. If the documents do not say, OrderLens tells you."
  },
  hi: {
    hero_title: "पहली ही बार में अपना मेटल पार्ट ऑर्डर सही भेजें।",
    hero_sub: "OrderLens फैक्ट्री तक जाने से पहले आपका ऑर्डर जांचता है, और आसान भाषा में बताता है कि क्या ठीक करना है।",
    cta_start: "मेरा ऑर्डर जांचना शुरू करें",
    problem_title: "समस्या क्या है",
    problem_1: "मेटल पार्ट का ऑर्डर देते समय कई छोटी बातें बतानी होती हैं।",
    problem_2: "अगर कोई बात छूट जाए या पार्ट न बन सके, तो फैक्ट्री को वापस पूछना पड़ता है।",
    problem_3: "फिर आपको इंतजार करना पड़ता है। कभी-कभी कई दिन।",
    flow_1: "ग्राहक",
    flow_2: "ऑर्डर",
    flow_3: '"कुछ जानकारी कम है"',
    flow_4: "सवाल-जवाब",
    flow_5: "कई दिन बर्बाद",
    does_title: "OrderLens क्या करता है",
    does_1: "आप अपने पार्ट के बारे में लिखते हैं।",
    does_2: "OrderLens इसे फैक्ट्री के नियमों से जांचता है।",
    does_3: "यह बताता है कि क्या कम है या जोखिम है, और इसे कैसे सुधारें।",
    does_4: "इंजीनियर को जांच के लिए एक पेज का सारांश मिलता है।",
    how_title: "इसका उपयोग कैसे करें",
    how_1: "अपने पार्ट के बारे में लिखें, या कोई सैंपल चुनें।",
    how_2: "देखें क्या गलत है। लाल = सुधारना जरूरी है। पीला = सुधार सकें तो अच्छा। हरा = सब ठीक है।",
    how_3: "सुधारें और भेजें। इंजीनियर को साफ एक-पेज रिपोर्ट मिल जाती है।",
    action_title: "इसे काम करते देखें",
    before_label: "पहले",
    before_text: '"10 बॉक्स बनाएं। बहुत सटीक। बीड ब्लास्ट। 15 दिन में चाहिए।"',
    after_label: "बाद में (OrderLens ने पाया)",
    after_text: '"1. धातु (Material) नहीं लिखी है। 2. दीवार इतनी पतली है कि इतना सटीक नहीं बनेगा। 3. इस पतली दीवार के लिए सटीकता बहुत ज्यादा है।"',
    btn_try_example: "यह उदाहरण आज़माएं",
    helps_title: "इससे किसे फायदा होता है",
    helps_1: "ग्राहक: कम गलतियां और तेज जवाब।",
    helps_2: "इंजीनियर: कम पूछताछ और साफ ऑर्डर।",
    helps_3: "फैक्ट्री: बिना ज्यादा लोगों के तेज काम।",
    words_title: "मुश्किल शब्दों का मतलब",
    word_tol_term: "टॉलरेंस (Tolerance)",
    word_tol_def: "पार्ट कितना सटीक होना चाहिए। छोटा नंबर मतलब ज्यादा सटीक और ज्यादा खर्च।",
    word_fin_term: "फिनिश (Finish)",
    word_fin_def: "कटने के बाद सतह कैसी दिखेगी या कौन सी कोटिंग होगी, जैसे बीड ब्लास्ट।",
    word_wall_term: "दीवार की मोटाई (Wall thickness)",
    word_wall_def: "पार्ट की पतली दीवार कितनी मोटी है।",
    word_red_term: "सुधारना जरूरी (लाल)",
    word_red_def: "फैक्ट्री इसे इस तरह नहीं बना सकती।",
    word_yellow_term: "सुधार सकें तो अच्छा (पीला)",
    word_yellow_def: "यह बन सकता है, पर थोड़ा जोखिम है।",
    honesty_text: "यह केवल सैंपल (SAMPLE) डेटा वाला डेमो है। यह किसी असली फैक्ट्री के नियम नहीं हैं। हर जवाब दस्तावेज़ से आता है जिसे आप खोलकर देख सकते हैं।"
  }
};

const STATUS_LABELS = {
  blocker: "Must fix",
  missing: "Missing",
  warning: "Fix if you can",
  ok: "Good"
};

let currentOrderData = null;
let baselineBeforeFix = null;
let acceptedChangesHistory = [];

document.addEventListener("DOMContentLoaded", () => {
  initTabs();
  initStartHere();
  initTooltips();
  initExamples();
  initCheckForm();
  initCustomerActions();
  initAskForm();
  initModal();
  checkHealth();
});

function readStorage(key) {
  try {
    return window.localStorage.getItem(key);
  } catch (e) {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    window.localStorage.setItem(key, value);
  } catch (e) {
    // Ignore when storage is blocked
  }
}

// Tab Navigation
function initTabs() {
  const tabs = document.querySelectorAll(".tab-btn");
  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      switchTab(tab.getAttribute("data-tab"));
    });
  });

  const headerStart = document.getElementById("header-start-link");
  if (headerStart) {
    headerStart.addEventListener("click", () => switchTab("tab-start"));
  }

  const gotoBriefBtn = document.getElementById("btn-goto-brief");
  if (gotoBriefBtn) {
    gotoBriefBtn.addEventListener("click", () => switchTab("tab-brief"));
  }

  // Respect saved "Skip intro" preference if present
  if (readStorage("orderlens_skip_intro") === "1") {
    switchTab("tab-check");
  } else {
    switchTab("tab-start");
  }
}

function switchTab(targetId) {
  document.querySelectorAll(".tab-btn").forEach(t => t.classList.remove("active"));
  document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));

  const targetBtn = document.querySelector(`.tab-btn[data-tab="${targetId}"]`);
  const targetPane = document.getElementById(targetId);

  if (targetBtn) targetBtn.classList.add("active");
  if (targetPane) targetPane.classList.add("active");
}

// Start Here Actions & Language Toggle
function initStartHere() {
  const startBtns = [
    document.getElementById("btn-start-checking"),
    document.getElementById("btn-start-checking-bottom")
  ];
  startBtns.forEach(btn => {
    if (btn) {
      btn.addEventListener("click", () => switchTab("tab-check"));
    }
  });

  const skipBtn = document.getElementById("btn-skip-intro");
  if (skipBtn) {
    skipBtn.addEventListener("click", () => {
      writeStorage("orderlens_skip_intro", "1");
      switchTab("tab-check");
    });
  }

  const tryExampleBtn = document.getElementById("btn-try-example");
  if (tryExampleBtn) {
    tryExampleBtn.addEventListener("click", () => {
      const textarea = document.getElementById("order-description");
      if (textarea) {
        textarea.value = SAMPLE_ORDERS.combo;
      }
      hideFixPanels();
      switchTab("tab-check");
      runOrderCheck(SAMPLE_ORDERS.combo);
    });
  }

  // Language toggle on Start Here only
  const langBtns = document.querySelectorAll(".lang-btn");
  langBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      const lang = btn.getAttribute("data-lang");
      langBtns.forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      applyStartLanguage(lang);
    });
  });
}

function applyStartLanguage(lang) {
  const dict = START_TRANSLATIONS[lang] || START_TRANSLATIONS.en;
  document.querySelectorAll("#tab-start [data-i18n]").forEach(el => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) {
      el.textContent = dict[key];
    }
  });
}

// Tooltips
function initTooltips() {
  const box = document.getElementById("tooltip-box");
  document.querySelectorAll(".tooltip-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const text = btn.getAttribute("data-tooltip");
      if (!box) return;
      if (!box.hidden && box.textContent === text) {
        box.hidden = true;
      } else {
        box.textContent = text;
        box.hidden = false;
      }
    });
  });
}

// Quick Sample Buttons
function initExamples() {
  document.querySelectorAll(".chip-btn[data-example]").forEach(btn => {
    btn.addEventListener("click", () => {
      const key = btn.getAttribute("data-example");
      const textarea = document.getElementById("order-description");
      if (textarea && SAMPLE_ORDERS[key]) {
        textarea.value = SAMPLE_ORDERS[key];
        textarea.focus();
      }
    });
  });

  document.querySelectorAll(".chip-btn[data-query]").forEach(btn => {
    btn.addEventListener("click", () => {
      const q = btn.getAttribute("data-query");
      const input = document.getElementById("ask-input");
      if (input) {
        input.value = q;
        input.focus();
      }
    });
  });
}

// Health check
async function checkHealth() {
  const statusEl = document.getElementById("status-text");
  try {
    const res = await fetch("/healthz");
    if (!res.ok) throw new Error("Health check failed");
    const data = await res.json();
    const modeLabel = data.llm_mode === "gemini" ? "Live AI mode" : "Demo mode - sample data";
    statusEl.textContent = `${modeLabel} (${data.documents_count} Docs)`;
  } catch (err) {
    statusEl.textContent = "Connection error";
    const dot = document.querySelector(".status-dot");
    if (dot) dot.style.background = "#ef4444";
  }
}

// Order Check Form
function initCheckForm() {
  const form = document.getElementById("check-form");
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const description = document.getElementById("order-description").value.trim();
    if (!description) return;
    hideFixPanels();
    await runOrderCheck(description);
  });
}

function hideFixPanels() {
  const autofixBox = document.getElementById("autofix-comparison");
  const suggestBox = document.getElementById("suggest-fixes-panel");
  if (autofixBox) autofixBox.style.display = "none";
  if (suggestBox) suggestBox.style.display = "none";
  baselineBeforeFix = null;
  acceptedChangesHistory = [];
}

async function runOrderCheck(description) {
  const submitBtn = document.getElementById("btn-check-order");
  const resultsContainer = document.getElementById("check-results-container");

  submitBtn.disabled = true;
  submitBtn.querySelector(".btn-text").textContent = "Checking your order...";

  try {
    const res = await fetch("/api/orders/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description })
    });

    if (!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.detail || `Server error ${res.status}`);
    }

    const data = await res.json();
    currentOrderData = data;

    renderCustomerView(data);
    renderJobReviewBrief(data);

    resultsContainer.style.display = "block";
    resultsContainer.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    alert("Could not check order: " + err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.querySelector(".btn-text").textContent = "Check My Order";
  }
}

// Customer Actions: Fix it for me (Suggest -> Confirm) & Copy message
function initCustomerActions() {
  const fixBtn = document.getElementById("btn-fix-for-me");
  if (fixBtn) {
    fixBtn.addEventListener("click", async () => {
      const textarea = document.getElementById("order-description");
      const description = textarea ? textarea.value.trim() : "";
      if (!description) return;

      fixBtn.disabled = true;
      fixBtn.textContent = "Loading suggestions...";

      try {
        const res = await fetch("/api/orders/suggest-fixes", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ description })
        });
        if (!res.ok) {
          throw new Error("Could not load suggestions.");
        }
        const plan = await res.json();
        if (!baselineBeforeFix) {
          baselineBeforeFix = currentOrderData;
          acceptedChangesHistory = [];
        }
        renderSuggestedChangesPanel(plan);
      } catch (err) {
        alert("Could not load suggestions: " + err.message);
      } finally {
        fixBtn.disabled = false;
        fixBtn.textContent = "Fix it for me";
      }
    });
  }

  const acceptAllBtn = document.getElementById("btn-accept-all");
  if (acceptAllBtn) {
    acceptAllBtn.addEventListener("click", async () => {
      await applyConfirmedFixes(null);
    });
  }

  const ignoreBtn = document.getElementById("btn-ignore-fixes");
  if (ignoreBtn) {
    ignoreBtn.addEventListener("click", () => {
      const panel = document.getElementById("suggest-fixes-panel");
      if (panel) panel.style.display = "none";
    });
  }

  const copyBtn = document.getElementById("btn-copy-message");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      const msg = currentOrderData?.customer_view?.customer_message || "";
      if (!msg) return;

      const feedback = document.getElementById("copy-feedback");
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(msg);
        } else {
          const temp = document.createElement("textarea");
          temp.value = msg;
          document.body.appendChild(temp);
          temp.select();
          document.execCommand("copy");
          document.body.removeChild(temp);
        }
        if (feedback) {
          feedback.textContent = "Message copied!";
          setTimeout(() => { feedback.textContent = ""; }, 3000);
        }
      } catch (err) {
        if (feedback) {
          feedback.textContent = "Copied text ready to paste.";
        }
      }
    });
  }
}

function renderSuggestedChangesPanel(plan) {
  const panel = document.getElementById("suggest-fixes-panel");
  const questionsEl = document.getElementById("suggest-questions-list");
  const cardsEl = document.getElementById("suggest-cards-list");
  const acceptAllBtn = document.getElementById("btn-accept-all");

  questionsEl.innerHTML = "";
  (plan.questions || []).forEach(q => {
    const qDiv = document.createElement("div");
    qDiv.className = "suggest-question-item";
    qDiv.textContent = `Question for you: ${q}`;
    questionsEl.appendChild(qDiv);
  });

  cardsEl.innerHTML = "";
  const suggestions = plan.suggestions || [];
  if (acceptAllBtn) {
    acceptAllBtn.style.display = suggestions.length > 0 ? "inline-flex" : "none";
  }

  if (suggestions.length === 0 && (plan.questions || []).length === 0) {
    const emptyNote = document.createElement("p");
    emptyNote.className = "suggest-card-reason";
    emptyNote.textContent = "No automatic text changes available for the remaining items.";
    cardsEl.appendChild(emptyNote);
  } else {
    suggestions.forEach(s => {
      const card = document.createElement("div");
      card.className = "suggest-card";
      card.dataset.fixId = s.id;

      const body = document.createElement("div");
      body.className = "suggest-card-body";
      body.innerHTML = `
        <div class="suggest-card-title">${escapeHtml(s.label)}</div>
        <div class="suggest-card-reason">${escapeHtml(s.reason)}</div>
      `;

      const acceptBtn = document.createElement("button");
      acceptBtn.type = "button";
      acceptBtn.className = "accent-btn btn-sm suggest-accept-btn";
      acceptBtn.textContent = "Accept";
      acceptBtn.addEventListener("click", async () => {
        acceptBtn.disabled = true;
        await applyConfirmedFixes([s.id]);
      });

      card.appendChild(body);
      card.appendChild(acceptBtn);
      cardsEl.appendChild(card);
    });
  }

  panel.style.display = "block";
}

async function applyConfirmedFixes(changeIds) {
  const textarea = document.getElementById("order-description");
  const description = textarea ? textarea.value.trim() : "";
  if (!description) return;

  try {
    const res = await fetch("/api/orders/autofix", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description, change_ids: changeIds })
    });
    if (!res.ok) {
      throw new Error("Could not apply changes.");
    }
    const payload = await res.json();

    if (textarea) {
      textarea.value = payload.fixed_description;
    }

    const beforeData = baselineBeforeFix || payload.before;
    (payload.changes_applied || []).forEach(ch => {
      if (!acceptedChangesHistory.includes(ch)) {
        acceptedChangesHistory.push(ch);
      }
    });

    currentOrderData = payload.after;
    renderCustomerView(payload.after);
    renderJobReviewBrief(payload.after);
    renderAutoFixComparison(beforeData, payload.after, acceptedChangesHistory);

    // Refresh remaining suggestions; hide panel if no changes remain
    const sugRes = await fetch("/api/orders/suggest-fixes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ description: payload.fixed_description })
    });
    if (sugRes.ok) {
      const nextPlan = await sugRes.json();
      if ((nextPlan.suggestions || []).length === 0) {
        const panel = document.getElementById("suggest-fixes-panel");
        if (panel) panel.style.display = "none";
      } else {
        renderSuggestedChangesPanel(nextPlan);
      }
    }
  } catch (err) {
    alert("Could not apply changes: " + err.message);
  }
}

function renderAutoFixComparison(beforeData, afterData, changesList) {
  const box = document.getElementById("autofix-comparison");
  const beforeEl = document.getElementById("autofix-before-summary");
  const afterEl = document.getElementById("autofix-after-summary");
  const listEl = document.getElementById("autofix-changes-list");

  beforeEl.textContent = beforeData.customer_view.headline;
  afterEl.textContent = afterData.customer_view.headline;

  listEl.innerHTML = "";
  (changesList || []).forEach(ch => {
    const li = document.createElement("li");
    li.textContent = ch;
    listEl.appendChild(li);
  });

  box.style.display = "block";
}

function createSourceDrawer(citations) {
  const wrapper = document.createElement("div");
  wrapper.className = "source-toggle-row";

  if (!citations || citations.length === 0) {
    return wrapper;
  }

  const toggleBtn = document.createElement("button");
  toggleBtn.type = "button";
  toggleBtn.className = "source-link-btn";
  toggleBtn.textContent = "Show source";
  toggleBtn.setAttribute("aria-expanded", "false");

  const drawer = document.createElement("div");
  drawer.className = "source-drawer";
  drawer.hidden = true;

  citations.forEach(c => {
    const item = document.createElement("div");
    item.className = "source-item";
    item.innerHTML = `
      <div class="source-meta">${escapeHtml(c.doc_title)} — ${escapeHtml(c.heading)}</div>
      <div class="source-text">${escapeHtml(c.snippet)}</div>
    `;
    drawer.appendChild(item);
  });

  toggleBtn.addEventListener("click", () => {
    const isHidden = drawer.hidden;
    drawer.hidden = !isHidden;
    toggleBtn.textContent = isHidden ? "Hide source" : "Show source";
    toggleBtn.setAttribute("aria-expanded", String(isHidden));
  });

  wrapper.appendChild(toggleBtn);
  wrapper.appendChild(drawer);
  return wrapper;
}

// Render Customer View
function renderCustomerView(data) {
  const cust = data.customer_view;

  // Traffic Light
  const lightEl = document.getElementById("traffic-light");
  lightEl.className = `traffic-light light-${cust.traffic_light || "green"}`;
  document.getElementById("traffic-label").textContent = cust.traffic_label || "Clear";

  document.getElementById("customer-headline").textContent = cust.headline;
  document.getElementById("customer-prompt").textContent = cust.action_prompt;

  // Fix it for me visibility (only show when at least one suggested change exists)
  const fixBtn = document.getElementById("btn-fix-for-me");
  const topFixes = cust.top_fixes || [];
  if (fixBtn) {
    fixBtn.style.display = (cust.suggested_changes_count || 0) > 0 ? "inline-flex" : "none";
  }

  // What we understood (always visible above See all checks)
  const understoodList = document.getElementById("understood-list");
  if (understoodList) {
    understoodList.innerHTML = "";
    const f = data.structured_fields || {};

    let cornerText = "Not mentioned";
    if (f.has_sharp_internal_corners) {
      cornerText = "Sharp 90° (0 mm)";
    } else if (f.internal_corner_radius_display) {
      cornerText = f.internal_corner_radius_display;
    } else if (f.internal_corner_radius_mm != null) {
      cornerText = `${f.internal_corner_radius_mm} mm`;
    }

    let holeText = "Not mentioned";
    const holeDiaText = f.hole_diameter_display || (f.hole_diameter_mm != null ? `${f.hole_diameter_mm} mm` : null);
    const holeDepthText = f.hole_depth_display || (f.hole_depth_mm != null ? `${f.hole_depth_mm} mm` : null);
    if (holeDiaText && holeDepthText) {
      holeText = `${holeDiaText} wide × ${holeDepthText} deep`;
    } else if (holeDiaText) {
      holeText = `${holeDiaText} wide`;
    } else if (holeDepthText) {
      holeText = `${holeDepthText} deep`;
    }

    const wallText = f.wall_thickness_display || (f.wall_thickness_mm != null ? `${f.wall_thickness_mm} mm` : "Not mentioned");
    const matText = f.material || (f.raw_material_text ? `Unclear ("${f.raw_material_text}")` : "Not mentioned");
    const finText = f.surface_finish || (f.raw_finish_text ? `Unclear ("${f.raw_finish_text}")` : "Not mentioned");

    const understoodFields = [
      { label: "Material", val: matText },
      { label: "Quantity", val: f.quantity != null ? `${f.quantity} pcs` : "Not mentioned" },
      { label: "Size", val: f.dimensions || "Not mentioned" },
      { label: "Tolerance", val: f.tolerance || "Not mentioned" },
      { label: "Finish", val: finText },
      { label: "Deadline", val: f.deadline_days ? `${f.deadline_days} business days` : (f.is_asap ? "ASAP" : "Not mentioned") },
      { label: "Wall thickness", val: wallText },
      { label: "Corner radius", val: cornerText },
      { label: "Hole size and depth", val: holeText }
    ];

    understoodFields.forEach(item => {
      const li = document.createElement("li");
      if (item.val === "Not mentioned") li.className = "is-missing";
      li.innerHTML = `<span class="understood-label">${item.label}:</span> ${escapeHtml(item.val)}`;
      understoodList.appendChild(li);
    });
  }

  // Top Fixes (max 3)
  const topFixesSection = document.getElementById("top-fixes-section");
  const topFixesList = document.getElementById("top-fixes-list");
  topFixesList.innerHTML = "";

  if (topFixes.length > 0) {
    topFixesSection.style.display = "block";
    topFixes.forEach(fix => {
      const card = document.createElement("div");
      card.className = "check-card";
      const badgeLabel = STATUS_LABELS[fix.status] || fix.status;
      card.innerHTML = `
        <div class="check-card-header">
          <span class="check-card-title">${escapeHtml(fix.title)}</span>
          <span class="badge badge-${fix.status}">${escapeHtml(badgeLabel)}</span>
        </div>
        <p class="check-line"><strong>What is wrong:</strong> ${escapeHtml(fix.what_is_wrong)}</p>
        <p class="check-line"><strong>Why it matters:</strong> ${escapeHtml(fix.why_it_matters)}</p>
        <div class="check-card-fix"><strong>What to do:</strong> ${escapeHtml(fix.what_to_do)}</div>
      `;
      card.appendChild(createSourceDrawer(fix.citations));
      topFixesList.appendChild(card);
    });
  } else {
    topFixesSection.style.display = "none";
  }

  // All checks under "See all checks"
  const checklistEl = document.getElementById("customer-checklist");
  checklistEl.innerHTML = "";

  (cust.checklist || []).forEach(item => {
    const card = document.createElement("div");
    card.className = "check-card";
    const badgeLabel = STATUS_LABELS[item.status] || item.status;

    let fixHtml = "";
    if (item.suggested_fix) {
      fixHtml = `<div class="check-card-fix"><strong>What to do:</strong> ${escapeHtml(item.suggested_fix)}</div>`;
    }

    card.innerHTML = `
      <div class="check-card-header">
        <span class="check-card-title">${escapeHtml(item.title)}</span>
        <span class="badge badge-${item.status}">${escapeHtml(badgeLabel)}</span>
      </div>
      <p class="check-line">${escapeHtml(item.message)}</p>
      ${fixHtml}
    `;
    card.appendChild(createSourceDrawer(item.citations));
    checklistEl.appendChild(card);
  });
}

// Render Job Review Brief
function renderJobReviewBrief(data) {
  document.getElementById("brief-sheet-empty").style.display = "none";
  const docEl = document.getElementById("brief-sheet");
  docEl.style.display = "block";

  const brief = data.engineer_view;
  const overall = data.overall_status;
  const f = brief.order_facts || {};

  // Recommendation Banner
  const recBanner = document.getElementById("brief-rec-banner");
  const rec = brief.recommendation || "Hold";
  recBanner.className = "rec-banner " + (rec === "Go" ? "rec-go" : (rec === "Hold" ? "rec-hold" : "rec-call"));
  document.getElementById("brief-rec-badge").textContent = rec;
  document.getElementById("brief-rec-reason").textContent = brief.recommendation_reason || "";
  document.getElementById("brief-rec-next").textContent = brief.next_action || "";

  document.getElementById("brief-factory-name").textContent = brief.factory_name || "Sample Factory";
  document.getElementById("brief-order-id").textContent = data.order_id || "ord_0000";

  const statusBadge = document.getElementById("brief-status-badge");
  statusBadge.className = `badge badge-${overall}`;
  statusBadge.textContent = STATUS_LABELS[overall] || overall;

  const confBadge = document.getElementById("brief-confidence-badge");
  confBadge.className = `badge badge-${data.confidence === "low" ? "blocker" : (data.confidence === "medium" ? "warning" : "ok")}`;
  confBadge.textContent = brief.confidence_label || data.confidence;

  document.getElementById("brief-confidence-reason").textContent = brief.confidence_reason || data.confidence_reason || "";

  const stampEl = document.getElementById("brief-stamp");
  if (rec === "Go") {
    stampEl.textContent = "GO";
    stampEl.className = "stamp-box";
  } else if (rec === "Hold") {
    stampEl.textContent = "HOLD";
    stampEl.className = "stamp-box stamp-blocker";
  } else {
    stampEl.textContent = "CALL NEEDED";
    stampEl.className = "stamp-box stamp-warning";
  }

  // Facts Table
  document.getElementById("brief-fact-mat").textContent = f.material || "Unknown";
  document.getElementById("brief-fact-qty").textContent = f.quantity != null ? f.quantity : "Unknown";
  document.getElementById("brief-fact-dims").textContent = f.dimensions || "Unknown";
  document.getElementById("brief-fact-tol").textContent = f.tolerance || "Unknown";
  document.getElementById("brief-fact-finish").textContent = f.surface_finish || "Unknown";
  document.getElementById("brief-fact-deadline").textContent = f.deadline_days || "Unknown";
  document.getElementById("brief-fact-usecase").textContent = f.use_case || "Unknown";

  // Part Shape Details (show "Unknown", never "No" for unprovided values)
  const sd = f.shape_details || {};
  document.getElementById("brief-shape-wall").textContent = sd.wall_thickness_display || (sd.wall_thickness_mm != null ? `${sd.wall_thickness_mm} mm` : "Unknown");
  document.getElementById("brief-shape-radius").textContent = sd.internal_corner_radius_display || (sd.internal_corner_radius_mm != null ? `${sd.internal_corner_radius_mm} mm` : "Unknown");
  document.getElementById("brief-shape-sharp").textContent = sd.sharp_internal_corners || "Unknown";
  document.getElementById("brief-shape-dia").textContent = sd.hole_diameter_display || (sd.hole_diameter_mm != null ? `${sd.hole_diameter_mm} mm` : "Unknown");
  document.getElementById("brief-shape-depth").textContent = sd.hole_depth_display || (sd.hole_depth_mm != null ? `${sd.hole_depth_mm} mm` : "Unknown");

  // Risks Ranked by Severity
  const risksList = document.getElementById("brief-risks-list");
  risksList.innerHTML = "";
  const risks = brief.technical_risks || [];
  if (risks.length === 0) {
    const li = document.createElement("li");
    li.textContent = "No risks found. Standard shop process applies.";
    risksList.appendChild(li);
  } else {
    risks.forEach(r => {
      const li = document.createElement("li");
      const sevLabel = STATUS_LABELS[r.severity] || r.severity;
      li.innerHTML = `<span class="badge badge-${escapeHtml(r.severity)}">${escapeHtml(sevLabel)}</span> <strong>${escapeHtml(r.title)}:</strong> ${escapeHtml(r.detail)}`;
      risksList.appendChild(li);
    });
  }

  // Setup Notes
  const setupList = document.getElementById("brief-setup-list");
  setupList.innerHTML = "";
  (brief.setup_notes || []).forEach(item => {
    const li = document.createElement("li");
    li.textContent = item.note;
    if (item.citations && item.citations.length > 0) {
      li.appendChild(createSourceDrawer(item.citations));
    }
    setupList.appendChild(li);
  });

  // Open Questions
  const questionsList = document.getElementById("brief-questions-list");
  questionsList.innerHTML = "";
  (brief.open_questions || []).forEach(q => {
    const li = document.createElement("li");
    li.textContent = q;
    questionsList.appendChild(li);
  });

  // Similar Past Orders
  const similarEl = document.getElementById("brief-similar-list");
  similarEl.textContent = (brief.similar_past_orders || [])[0] || "No past order history is stored in this demo yet.";

  // Where this came from
  const citationsGrid = document.getElementById("brief-citations-list");
  citationsGrid.innerHTML = "";
  (brief.citations || []).forEach(c => {
    const card = document.createElement("div");
    card.className = "citation-card";
    const shortId = (c.chunk_id || "").split("_").pop() || "ref";
    card.dataset.sourceId = c.chunk_id || "";
    card.innerHTML = `
      <div class="citation-card-header">
        <span>${escapeHtml(c.doc_title)}</span>
        <code>${escapeHtml(shortId)}</code>
      </div>
      <div style="font-size:0.78rem; color:#475569; margin-bottom:4px;">Section: ${escapeHtml(c.heading)}</div>
      <p style="font-size:0.8rem; color:#1e293b;">${escapeHtml(c.snippet)}</p>
    `;
    card.addEventListener("click", () => openSourceModal(c));
    citationsGrid.appendChild(card);
  });
}

// Ask Form
function initAskForm() {
  const form = document.getElementById("ask-form");
  const submitBtn = document.getElementById("btn-ask");
  const resultsContainer = document.getElementById("ask-results-container");
  const answerEl = document.getElementById("ask-answer-text");
  const chipsEl = document.getElementById("ask-citations-chips");
  const confEl = document.getElementById("ask-confidence");

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const question = document.getElementById("ask-input").value.trim();
    if (!question) return;

    submitBtn.disabled = true;
    submitBtn.querySelector(".btn-text").textContent = "Searching factory rules...";

    try {
      const res = await fetch("/api/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question })
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Server error ${res.status}`);
      }

      const data = await res.json();
      answerEl.textContent = data.answer;

      confEl.className = `badge badge-${data.confidence === "low" ? "blocker" : (data.confidence === "medium" ? "warning" : "ok")}`;
      confEl.textContent = `How sure are we?: ${data.confidence.toUpperCase()}`;

      chipsEl.innerHTML = "";
      if (data.citations && data.citations.length > 0) {
        data.citations.forEach(c => {
          const chip = document.createElement("button");
          chip.type = "button";
          chip.className = "citation-chip";
          const shortId = (c.chunk_id || "").split("_").pop() || "ref";
          chip.dataset.sourceId = c.chunk_id || "";
          chip.textContent = `${c.doc_title} (${shortId})`;
          chip.title = `${c.doc_title}: ${c.heading}`;
          chip.addEventListener("click", () => openSourceModal(c));
          chipsEl.appendChild(chip);
        });
      } else {
        chipsEl.innerHTML = "<span style='font-size:0.85rem; color:#475569;'>No matching factory rules found.</span>";
      }

      resultsContainer.style.display = "block";
      resultsContainer.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      alert("Error asking question: " + err.message);
    } finally {
      submitBtn.disabled = false;
      submitBtn.querySelector(".btn-text").textContent = "Ask Question";
    }
  });
}

// Modal Source Inspector
function initModal() {
  const modal = document.getElementById("source-modal");
  const closeBtn = document.getElementById("btn-modal-close");

  closeBtn.addEventListener("click", () => {
    modal.style.display = "none";
  });

  modal.addEventListener("click", (e) => {
    if (e.target === modal) {
      modal.style.display = "none";
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && modal.style.display === "flex") {
      modal.style.display = "none";
    }
  });
}

function openSourceModal(citation) {
  const modal = document.getElementById("source-modal");
  const shortId = (citation.chunk_id || "").split("_").pop() || "source_000";
  document.getElementById("modal-doc").textContent = citation.doc_title || "Unknown Document";
  document.getElementById("modal-sec").textContent = citation.heading || "General";
  document.getElementById("modal-cid").textContent = shortId;
  document.getElementById("modal-snippet").textContent = citation.snippet || "No source text available.";

  modal.style.display = "flex";
}

function escapeHtml(str) {
  if (str == null) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
