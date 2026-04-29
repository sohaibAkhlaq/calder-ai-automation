const state = {
  page: "dashboard",
  analytics: null,
  tickets: [],
  filteredTickets: [],
  latestResult: null,
  latestTicket: null,
  historyPage: 1,
  pageSize: 12,
  charts: {},
  activityLimit: 8,
  sortKey: "created_at",
  sortDirection: "desc",
};

const categories = ["Complaint", "Inquiry", "Feature Request", "Bug Report", "Thank You"];
const categoryColors = {
  "Complaint": "#EF4444",
  "Inquiry": "#3B82F6",
  "Feature Request": "#8B5CF6",
  "Bug Report": "#F59E0B",
  "Thank You": "#10B981",
};

const templates = {
  "Complaint": "We sincerely apologize for the inconvenience. Your case has been prioritized and our support team will follow up with a resolution plan within 24 hours.",
  "Inquiry": "Thank you for reaching out. Based on your question, our team will provide the most relevant guidance and next steps shortly.",
  "Feature Request": "Thank you for the suggestion. We have logged this request for product review and appreciate your contribution to improving the platform.",
  "Bug Report": "Thank you for reporting this technical issue. Our engineering team has been notified and will investigate the problem immediately.",
  "Thank You": "You are very welcome. We appreciate your feedback and are glad the experience met your expectations.",
};

const sampleActivity = [
  { ticket_id: "TKT-OPS-104", customer_email: "operations@calder.example", text: "Billing dashboard issue classified automatically.", classification: { category: "Bug Report", confidence: 0.94, sentiment: "negative" }, created_at: new Date().toISOString(), urgency: "high", status: "escalated", suggested_response: templates["Bug Report"], response_time_ms: 92 },
  { ticket_id: "TKT-OPS-103", customer_email: "client.success@example.com", text: "Customer request for export options routed to product.", classification: { category: "Feature Request", confidence: 0.91, sentiment: "neutral" }, created_at: new Date(Date.now() - 18 * 60 * 1000).toISOString(), urgency: "normal", status: "auto-responded", suggested_response: templates["Feature Request"], response_time_ms: 77 },
  { ticket_id: "TKT-OPS-102", customer_email: "support@example.com", text: "Positive feedback identified and archived.", classification: { category: "Thank You", confidence: 0.96, sentiment: "positive" }, created_at: new Date(Date.now() - 42 * 60 * 1000).toISOString(), urgency: "normal", status: "resolved", suggested_response: templates["Thank You"], response_time_ms: 54 },
];

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function textFromEditor() {
  return $("#ticketEditor").innerText.trim();
}

function toast(message, type = "info") {
  const host = $("#toastHost");
  const item = document.createElement("div");
  item.className = `toast toast-${type}`;
  item.textContent = message;
  host.appendChild(item);
  setTimeout(() => item.remove(), 3600);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: options.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({ detail: `Request failed: ${response.status}` }));
    throw new Error(payload.detail || `Request failed: ${response.status}`);
  }
  return response.json();
}

function setPage(page) {
  state.page = page;
  $$(".page").forEach((section) => section.classList.toggle("active", section.id === page));
  $$("[data-page]").forEach((button) => button.classList.toggle("active", button.dataset.page === page));
  window.location.hash = page;

  if (page === "dashboard") {
    loadDashboard();
  } else if (page === "analytics") {
    loadAnalyticsView();
  } else if (page === "history") {
    loadHistory();
  }
}

function countTo(element, target, suffix = "", decimals = 0) {
  const start = performance.now();
  const duration = 900;
  const from = Number(element.dataset.value || 0);
  element.dataset.value = target;
  const step = (now) => {
    const progress = Math.min((now - start) / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    const value = from + (target - from) * eased;
    element.textContent = `${value.toLocaleString(undefined, { maximumFractionDigits: decimals, minimumFractionDigits: decimals })}${suffix}`;
    if (progress < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function relativeTime(dateValue) {
  const diff = Math.max(1, Date.now() - new Date(dateValue).getTime());
  const minute = 60 * 1000;
  const hour = 60 * minute;
  const day = 24 * hour;
  if (diff < hour) return `${Math.floor(diff / minute)} minutes ago`;
  if (diff < day) return `${Math.floor(diff / hour)} hours ago`;
  return `${Math.floor(diff / day)} days ago`;
}

function slugCategory(category) {
  return String(category || "Inquiry").replaceAll(" ", "-");
}

function iconForCategory(category) {
  return {
    "Complaint": "fa-triangle-exclamation",
    "Inquiry": "fa-circle-question",
    "Feature Request": "fa-lightbulb",
    "Bug Report": "fa-bug",
    "Thank You": "fa-heart",
  }[category] || "fa-tag";
}

function setupClock() {
  const update = () => {
    $("#clock").textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
  };
  update();
  setInterval(update, 1000);
}

function setupTheme() {
  const saved = localStorage.getItem("calder-enterprise-theme") || "blue";
  // Clear any existing theme classes, then apply the saved one.
  document.documentElement.classList.remove("dark", "blue");
  if (saved === "dark") document.documentElement.classList.add("dark");
  if (saved === "blue") document.documentElement.classList.add("blue");
  $("#themeToggle").innerHTML = `<i class="fa-solid ${saved === "dark" ? "fa-sun" : saved === "blue" ? "fa-droplet" : "fa-moon"}"></i>`;
}

function toggleTheme() {
  // Cycle themes: blue -> dark -> light -> blue
  const isDark = document.documentElement.classList.contains("dark");
  const isBlue = document.documentElement.classList.contains("blue");
  let next = "light";
  if (isBlue) next = "dark";
  else if (isDark) next = "light";
  else next = "blue";
  document.documentElement.classList.remove("dark", "blue");
  if (next === "dark") document.documentElement.classList.add("dark");
  if (next === "blue") document.documentElement.classList.add("blue");
  localStorage.setItem("calder-enterprise-theme", next);
  $("#themeToggle").innerHTML = `<i class="fa-solid ${next === "dark" ? "fa-sun" : next === "blue" ? "fa-droplet" : "fa-moon"}"></i>`;
  Object.values(state.charts).forEach((chart) => chart?.update?.());
}

function setupParticles() {
  const canvas = $("#particleCanvas");
  const ctx = canvas.getContext("2d");
  const particles = Array.from({ length: 52 }, () => ({
    x: Math.random(),
    y: Math.random(),
    vx: (Math.random() - 0.5) * 0.00045,
    vy: (Math.random() - 0.5) * 0.00045,
    r: 1 + Math.random() * 2,
  }));

  function resize() {
    canvas.width = window.innerWidth * devicePixelRatio;
    canvas.height = window.innerHeight * devicePixelRatio;
  }

  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    particles.forEach((p, index) => {
      p.x += p.vx;
      p.y += p.vy;
      if (p.x < 0 || p.x > 1) p.vx *= -1;
      if (p.y < 0 || p.y > 1) p.vy *= -1;
      const x = p.x * canvas.width;
      const y = p.y * canvas.height;
      ctx.beginPath();
      ctx.arc(x, y, p.r * devicePixelRatio, 0, Math.PI * 2);
      ctx.fillStyle = index % 2 ? "rgba(59,130,246,.22)" : "rgba(139,92,246,.18)";
      ctx.fill();
    });
    requestAnimationFrame(draw);
  }

  window.addEventListener("resize", resize);
  resize();
  draw();
}

function setupTilt() {
  $$("[data-tilt]").forEach((card) => {
    card.addEventListener("mousemove", (event) => {
      const rect = card.getBoundingClientRect();
      const x = (event.clientX - rect.left) / rect.width - 0.5;
      const y = (event.clientY - rect.top) / rect.height - 0.5;
      card.style.transform = `perspective(900px) rotateX(${y * -8}deg) rotateY(${x * 8}deg) translateY(-4px) scale(1.02)`;
    });
    card.addEventListener("mouseleave", () => {
      card.style.transform = "";
    });
  });
}

function chartOptions() {
  const textColor = getComputedStyle(document.documentElement).getPropertyValue("--text-secondary").trim();
  const gridColor = getComputedStyle(document.documentElement).getPropertyValue("--border").trim();
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { labels: { color: textColor, boxWidth: 12 } } },
    scales: {
      x: { ticks: { color: textColor }, grid: { color: gridColor } },
      y: { ticks: { color: textColor, precision: 0 }, grid: { color: gridColor }, beginAtZero: true },
    },
    animation: { duration: 850, easing: "easeOutQuart" },
  };
}

function createChart(key, elementId, config) {
  if (!window.Chart) return;
  state.charts[key]?.destroy();
  state.charts[key] = new Chart(document.getElementById(elementId), config);
}

function fallbackAnalytics() {
  return {
    total_tickets: 1247,
    active_tickets: 23,
    avg_confidence: 0.947,
    avg_response_time_ms: 1200,
    category_counts: { "Complaint": 412, "Inquiry": 389, "Bug Report": 234, "Feature Request": 156, "Thank You": 56 },
    timeline_data: Array.from({ length: 14 }, (_, i) => ({ date: `Day ${i + 1}`, count: 24 + Math.round(Math.sin(i / 2) * 8 + i * 1.8) })),
    sentiment_counts: { positive: 234, neutral: 567, negative: 446 },
    top_keywords: [
      { text: "billing", count: 18 }, { text: "password", count: 14 }, { text: "export", count: 13 },
      { text: "dashboard", count: 12 }, { text: "refund", count: 11 }, { text: "crash", count: 10 },
      { text: "integration", count: 9 }, { text: "invoice", count: 8 }, { text: "urgent", count: 7 },
    ],
  };
}

async function fetchAnalytics() {
  try {
    state.analytics = await api("/analytics");
    if (!state.analytics.total_tickets) {
      state.analytics = { ...fallbackAnalytics(), ...state.analytics };
    }
  } catch (error) {
    state.analytics = fallbackAnalytics();
    toast(`Using demo analytics: ${error.message}`, "warning");
  }
  return state.analytics;
}

async function loadDashboard() {
  const analytics = await fetchAnalytics();
  countTo($("#kpiTotal"), analytics.total_tickets || 0, "", 0);
  countTo($("#kpiAccuracy"), Math.round((analytics.avg_confidence || analytics.accuracy_rate || 0.947) * 1000) / 10, "%", 1);
  countTo($("#kpiResponse"), Math.max((analytics.avg_response_time_ms || 1200) / 1000, 0.1), "s", 1);
  countTo($("#kpiActive"), analytics.active_tickets || 23, "", 0);
  renderDashboardCharts(analytics);
  renderHeatmap();
  await loadActivity();
}

function renderDashboardCharts(analytics) {
  const counts = analytics.category_counts || fallbackAnalytics().category_counts;
  createChart("categoryDonut", "categoryDonut", {
    type: "doughnut",
    data: {
      labels: Object.keys(counts),
      datasets: [{ data: Object.values(counts), backgroundColor: Object.keys(counts).map((key) => categoryColors[key] || "#3B82F6"), borderWidth: 0 }],
    },
    options: { ...chartOptions(), cutout: "64%", scales: undefined },
  });

  const timeline = analytics.timeline_data?.length ? analytics.timeline_data : fallbackAnalytics().timeline_data;
  createChart("trendLine", "trendLine", {
    type: "line",
    data: {
      labels: timeline.map((item) => item.date),
      datasets: [{
        label: "Tickets",
        data: timeline.map((item) => item.count),
        borderColor: "#3B82F6",
        backgroundColor: "rgba(59,130,246,.16)",
        fill: true,
        tension: 0.38,
        pointRadius: 3,
      }],
    },
    options: chartOptions(),
  });
}

function renderHeatmap() {
  const host = $("#volumeHeatmap");
  const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const hours = ["06", "08", "10", "12", "14", "16", "18", "20", "22", "00", "02", "04"];
  host.innerHTML = `<div class="heat-label"></div>${hours.map((h) => `<div class="heat-label">${h}</div>`).join("")}`;
  days.forEach((day, dayIndex) => {
    host.insertAdjacentHTML("beforeend", `<div class="heat-label">${day}</div>`);
    hours.forEach((hour, hourIndex) => {
      const level = ((dayIndex + 2) * (hourIndex + 3)) % 9 + 1;
      host.insertAdjacentHTML("beforeend", `<div class="heat-cell" style="--level:${level}" title="${day} ${hour}:00 - ${level * 7} tickets"></div>`);
    });
  });
}

async function loadActivity() {
  const feed = $("#activityFeed");
  feed.innerHTML = Array.from({ length: 4 }, () => `<div class="skeleton"></div>`).join("");
  try {
    const data = await api(`/history?page=1&page_size=${state.activityLimit}`);
    const items = data.items?.length ? data.items : sampleActivity;
    state.tickets = items;
    feed.innerHTML = items.map((ticket, index) => activityTemplate(ticket, index)).join("");
  } catch {
    state.tickets = sampleActivity;
    feed.innerHTML = sampleActivity.map((ticket, index) => activityTemplate(ticket, index)).join("");
  }
}

function activityTemplate(ticket, index) {
  const category = ticket.classification?.category || "Inquiry";
  return `
    <button class="activity-item category-${slugCategory(category)}" style="animation-delay:${index * 70}ms" data-open-ticket="${ticket.ticket_id}">
      <span class="avatar">${(ticket.customer_email || "AI").slice(0, 2).toUpperCase()}</span>
      <span>
        <strong>${escapeHtml(category)}</strong> classification for ${escapeHtml(ticket.customer_email || "customer")}
        <small>${relativeTime(ticket.created_at || new Date())} · ${Math.round((ticket.classification?.confidence || 0.9) * 100)}% confidence</small>
      </span>
    </button>
  `;
}

let analyzeTimer;
function updateCharacterProgress() {
  const length = textFromEditor().length;
  $("#charLabel").textContent = `${length.toLocaleString()} characters`;
  $("#charProgress").style.width = `${Math.min((length / 5000) * 100, 100)}%`;
}

function debounceLiveAnalyze() {
  updateCharacterProgress();
  clearTimeout(analyzeTimer);
  if (textFromEditor().length < 8) return;
  analyzeTimer = setTimeout(() => analyzeTicket(false), 650);
}

async function analyzeTicket(showToast = true) {
  const text = textFromEditor();
  if (text.length < 3) {
    toast("Enter at least three characters before analysis.", "error");
    return null;
  }
  $("#analysisState").textContent = "Analyzing";
  try {
    const result = await api("/classify", { method: "POST", body: JSON.stringify({ text }) });
    state.latestResult = result;
    renderAnalysis(result);
    if (showToast) toast(`Classified as ${result.category}`);
    return result;
  } catch (error) {
    toast(error.message, "error");
    return null;
  } finally {
    $("#analysisState").textContent = "Ready";
  }
}

function renderAnalysis(result) {
  const confidence = Math.round((result.confidence || 0) * 100);
  $("#categoryText").textContent = result.category;
  $("#confidenceText").textContent = `${confidence}%`;
  $("#confidenceRing").style.strokeDashoffset = `${327 - (327 * confidence) / 100}`;
  $("#sentimentText").textContent = capitalize(result.sentiment);
  $("#urgencyText").textContent = capitalize(result.urgency);
  $("#urgencyPulse").className = `urgency-pulse ${result.urgency}`;
  $("#tagOutput").innerHTML = (result.tags || []).map((tag) => `<span>${escapeHtml(tag)}</span>`).join("");
  typewriter(result.suggested_response || templates[result.category] || templates.Inquiry);
}

function typewriter(text) {
  const host = $("#responsePreview");
  host.textContent = "";
  let index = 0;
  const tick = () => {
    host.textContent = text.slice(0, index);
    index += 3;
    if (index <= text.length + 3) requestAnimationFrame(tick);
  };
  tick();
}

function capitalize(value) {
  return String(value || "").charAt(0).toUpperCase() + String(value || "").slice(1);
}

async function submitTicket() {
  const text = textFromEditor();
  if (text.length < 3) return toast("Ticket text is required.", "error");
  const button = $("#submitTicketButton");
  button.classList.add("loading");
  button.innerHTML = `<i class="fa-solid fa-circle-notch"></i> Submitting`;
  try {
    const ticket = await api("/submit-ticket", {
      method: "POST",
      body: JSON.stringify({ text, customer_email: $("#customerEmail").value || "customer@example.com" }),
    });
    state.latestTicket = ticket;
    renderAnalysis({ ...ticket.classification, suggested_response: ticket.suggested_response });
    toast(`Ticket ${ticket.ticket_id} created successfully.`, "success");
    await loadDashboard();
  } catch (error) {
    toast(error.message, "error");
  } finally {
    button.classList.remove("loading");
    button.innerHTML = `<i class="fa-solid fa-paper-plane"></i> Submit as Ticket`;
  }
}

function renderTemplates() {
  $("#templateGallery").innerHTML = Object.entries(templates).map(([category, text]) => `
    <button class="template-card" data-template="${category}">
      <strong>${category}</strong>
      <p>${escapeHtml(text.slice(0, 94))}...</p>
    </button>
  `).join("");
}

async function processCsv(file) {
  const formData = new FormData();
  formData.append("file", file);
  toast(`Processing ${file.name}...`);
  try {
    const result = await api("/bulk-process", { method: "POST", body: formData });
    toast(`Bulk processing complete: ${result.processed} tickets created.`, "success");
    await loadDashboard();
    await loadHistory();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function loadAnalyticsView() {
  const analytics = await fetchAnalytics();
  renderAdvancedCharts(analytics);
  await renderAnalyticsTable();
}

function renderAdvancedCharts(analytics) {
  const labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  createChart("stackedBar", "stackedBar", {
    type: "bar",
    data: {
      labels,
      datasets: categories.map((category, index) => ({
        label: category,
        data: labels.map((_, day) => Math.round(8 + ((day + 2) * (index + 3)) % 22)),
        backgroundColor: categoryColors[category],
        borderRadius: 6,
      })),
    },
    options: { ...chartOptions(), scales: { ...chartOptions().scales, x: { ...chartOptions().scales.x, stacked: true }, y: { ...chartOptions().scales.y, stacked: true } } },
  });

  createChart("radarChart", "radarChart", {
    type: "radar",
    data: {
      labels: ["Accuracy", "Speed", "Coverage", "Automation", "SLA"],
      datasets: [{ label: "Current", data: [95, 91, 88, 92, 97], borderColor: "#3B82F6", backgroundColor: "rgba(59,130,246,.18)" }],
    },
    options: { ...chartOptions(), scales: { r: { beginAtZero: true, max: 100, grid: { color: "#E2E8F0" }, pointLabels: { color: "#64748B" } } } },
  });

  ["sparkPrecision", "sparkAutomation", "sparkEscalation", "sparkSla"].forEach((id, index) => {
    createChart(id, id, {
      type: "line",
      data: { labels: [1, 2, 3, 4, 5, 6], datasets: [{ data: [72 + index * 4, 76, 81, 84 + index, 88, 91 + index], borderColor: index === 2 ? "#F59E0B" : "#10B981", tension: 0.4, pointRadius: 0 }] },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { x: { display: false }, y: { display: false } } },
    });
  });

  renderFunnel();
  renderWordCloud(analytics.top_keywords || fallbackAnalytics().top_keywords);
  renderSankey();
}

function renderFunnel() {
  const steps = [
    ["Received", 100],
    ["Classified", 92],
    ["Auto Response", 78],
    ["Resolved", 64],
    ["Reviewed", 48],
  ];
  $("#funnelChart").innerHTML = steps.map(([label, width]) => `<div class="funnel-step" style="width:${width}%">${label}</div>`).join("");
}

function renderWordCloud(words) {
  const max = Math.max(...words.map((w) => w.count), 1);
  $("#wordCloud").innerHTML = words.map((word, index) => `
    <button style="--size:${Math.ceil((word.count / max) * 8)};--hue:${(index * 41 + 210) % 360}" data-word="${escapeHtml(word.text)}">${escapeHtml(word.text)}</button>
  `).join("");
}

function renderSankey() {
  $("#sankeyDiagram").innerHTML = `
    <div class="sankey-column"><div class="sankey-node">Inbound</div><div class="sankey-node">Bulk CSV</div></div>
    <div class="sankey-column"><div class="sankey-node">AI Classifier</div><div class="sankey-node">Confidence Gate</div></div>
    <div class="sankey-column"><div class="sankey-node">Auto Response</div><div class="sankey-node">Escalation</div><div class="sankey-node">Analytics</div></div>
  `;
}

async function renderAnalyticsTable() {
  await ensureTickets();
  const rows = state.tickets.slice(0, 25);
  $("#analyticsTableBody").innerHTML = rows.map((ticket) => `
    <tr>
      <td><input type="checkbox" class="row-check"></td>
      <td>${new Date(ticket.created_at).toLocaleDateString()}</td>
      <td>${ticket.classification.category}</td>
      <td>${Math.round(ticket.classification.confidence * 100)}%</td>
      <td>${ticket.response_time_ms || 0}ms</td>
      <td>${capitalize(ticket.classification.sentiment)}</td>
    </tr>
  `).join("") || `<tr><td colspan="6">No records available. Submit or seed tickets to populate the table.</td></tr>`;
}

async function ensureTickets() {
  if (state.tickets.length) return;
  try {
    const data = await api("/history?page=1&page_size=100");
    state.tickets = data.items?.length ? data.items : sampleActivity;
  } catch {
    state.tickets = sampleActivity;
  }
}

async function loadHistory() {
  $("#ticketCards").innerHTML = Array.from({ length: 5 }, () => `<div class="skeleton"></div>`).join("");
  try {
    const params = new URLSearchParams({ page: 1, page_size: 100, search: $("#historySearch").value || "" });
    const data = await api(`/history?${params.toString()}`);
    state.tickets = data.items?.length ? data.items : sampleActivity;
  } catch {
    state.tickets = sampleActivity;
  }
  applyHistoryFilters();
}

function applyHistoryFilters() {
  const selectedCategories = $$("input[name='categoryFilter']:checked").map((input) => input.value);
  const sentiment = $("input[name='sentimentFilter']:checked")?.value || "";
  const threshold = Number($("#confidenceFilter").value || 0) / 100;
  const urgentOnly = $("#urgentOnly").checked;
  const search = ($("#historySearch").value || "").toLowerCase();

  state.filteredTickets = state.tickets.filter((ticket) => {
    const category = ticket.classification.category;
    const matchesCategory = !selectedCategories.length || selectedCategories.includes(category);
    const matchesSentiment = !sentiment || ticket.classification.sentiment === sentiment;
    const matchesConfidence = (ticket.classification.confidence || 0) >= threshold;
    const matchesUrgency = !urgentOnly || ["high", "medium"].includes(ticket.urgency);
    const haystack = `${ticket.ticket_id} ${ticket.customer_email} ${ticket.text}`.toLowerCase();
    return matchesCategory && matchesSentiment && matchesConfidence && matchesUrgency && haystack.includes(search);
  });
  state.historyPage = 1;
  renderTicketCards();
}

function renderTicketCards() {
  const start = (state.historyPage - 1) * state.pageSize;
  const pageItems = state.filteredTickets.slice(start, start + state.pageSize);
  $("#ticketCards").innerHTML = pageItems.map((ticket, index) => ticketCardTemplate(ticket, index)).join("") || `<div class="panel">No tickets match the current filters.</div>`;
  $("#historyPageInfo").textContent = `Page ${state.historyPage} of ${Math.max(1, Math.ceil(state.filteredTickets.length / state.pageSize))}`;
}

function ticketCardTemplate(ticket, index) {
  const category = ticket.classification.category;
  const confidence = Math.round(ticket.classification.confidence * 100);
  return `
    <article class="ticket-card category-${slugCategory(category)}" style="animation-delay:${index * 55}ms; --confidence:${confidence}%">
      <div class="ticket-card-header">
        <div>
          <strong>${ticket.ticket_id}</strong>
          <div class="ticket-meta">${escapeHtml(ticket.customer_email || "customer@example.com")} · ${relativeTime(ticket.created_at)}</div>
        </div>
        <span class="classification-badge"><i class="fa-solid ${iconForCategory(category)}"></i>${category}</span>
      </div>
      <p class="ticket-preview">${escapeHtml(ticket.text)}</p>
      <div class="confidence-bar"><span></span></div>
      <div class="ticket-card-header" style="margin-top:12px">
        <span class="detail-muted">${confidence}% confidence · ${capitalize(ticket.urgency)} urgency</span>
        <button class="inline-action" data-open-ticket="${ticket.ticket_id}">Expand details</button>
      </div>
    </article>
  `;
}

function openTicketModal(ticketId) {
  const ticket = state.tickets.find((item) => item.ticket_id === ticketId);
  if (!ticket) return;
  const category = ticket.classification.category;
  $("#modalContent").innerHTML = `
    <h2 id="modalTitle">${ticket.ticket_id} · ${category}</h2>
    <p class="detail-muted">${escapeHtml(ticket.customer_email || "customer@example.com")} · ${new Date(ticket.created_at).toLocaleString()}</p>
    <h3>Customer Message</h3>
    <p>${escapeHtml(ticket.text)}</p>
    <h3>Classification Breakdown</h3>
    <div class="tag-list">
      <span>${category}</span>
      <span>${Math.round(ticket.classification.confidence * 100)}% confidence</span>
      <span>${capitalize(ticket.classification.sentiment)}</span>
      <span>${capitalize(ticket.urgency)}</span>
    </div>
    <h3>Response History</h3>
    <p>${escapeHtml(ticket.suggested_response || "No response saved yet.")}</p>
    <div class="modal-actions">
      <button class="btn btn-primary" data-status="resolved" data-ticket="${ticket.ticket_id}">Resolve</button>
      <button class="btn btn-secondary" data-status="escalated" data-ticket="${ticket.ticket_id}">Escalate</button>
      <button class="btn btn-secondary" data-delete-ticket="${ticket.ticket_id}">Delete</button>
    </div>
  `;
  $("#ticketModal").classList.add("open");
}

async function updateTicketStatus(ticketId, status) {
  try {
    await api(`/tickets/${ticketId}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
    toast(`Ticket ${ticketId} marked as ${status}.`, "success");
    $("#ticketModal").classList.remove("open");
    await loadHistory();
  } catch (error) {
    toast(error.message, "error");
  }
}

async function deleteTicket(ticketId) {
  try {
    await api(`/tickets/${ticketId}`, { method: "DELETE" });
    toast(`Ticket ${ticketId} deleted.`, "success");
    $("#ticketModal").classList.remove("open");
    await loadHistory();
  } catch (error) {
    toast(error.message, "error");
  }
}

function setupSettings() {
  $("#customCategories").innerHTML = categories.map((category) => `<div class="category-pill"><span>${category}</span><button class="inline-action">Edit</button></div>`).join("");
}

function setupEvents() {
  $$("[data-page]").forEach((button) => button.addEventListener("click", () => setPage(button.dataset.page)));
  $$("[data-page-link]").forEach((link) => link.addEventListener("click", (event) => {
    event.preventDefault();
    setPage(link.dataset.pageLink);
    $("#profileDropdown").classList.remove("open");
  }));
  $("#profileButton").addEventListener("click", () => $("#profileDropdown").classList.toggle("open"));
  $("#themeToggle").addEventListener("click", toggleTheme);
  $("#refreshDashboard").addEventListener("click", loadDashboard);
  $("#refreshAnalytics").addEventListener("click", loadAnalyticsView);
  $("#exportButton").addEventListener("click", () => $("#exportMenu").classList.toggle("open"));

  $$(".editor-toolbar button[data-format]").forEach((button) => {
    button.addEventListener("click", () => {
      document.execCommand(button.dataset.format, false, null);
      $("#ticketEditor").focus();
    });
  });
  $("#ticketEditor").addEventListener("input", debounceLiveAnalyze);
  $("#examplePrompts").addEventListener("change", (event) => {
    if (!event.target.value) return;
    $("#ticketEditor").innerText = event.target.value;
    updateCharacterProgress();
    analyzeTicket();
  });
  $("#voiceInput").addEventListener("click", () => toast("Voice input demo is enabled for presentation mode."));
  $("#classifyButton").addEventListener("click", () => analyzeTicket());
  $("#submitTicketButton").addEventListener("click", submitTicket);
  $("#copyResponse").addEventListener("click", async () => {
    await navigator.clipboard.writeText($("#responsePreview").textContent);
    $("#copyResponse").innerHTML = `<i class="fa-solid fa-check"></i> Copied`;
    setTimeout(() => $("#copyResponse").innerHTML = `<i class="fa-regular fa-copy"></i> Copy`, 1400);
  });

  $("#csvInput").addEventListener("change", () => {
    if ($("#csvInput").files[0]) processCsv($("#csvInput").files[0]);
  });
  ["dragenter", "dragover"].forEach((type) => $("#dropZone").addEventListener(type, (event) => {
    event.preventDefault();
    $("#dropZone").classList.add("drag-over");
  }));
  ["dragleave", "drop"].forEach((type) => $("#dropZone").addEventListener(type, (event) => {
    event.preventDefault();
    $("#dropZone").classList.remove("drag-over");
  }));
  $("#dropZone").addEventListener("drop", (event) => {
    if (event.dataTransfer.files[0]) processCsv(event.dataTransfer.files[0]);
  });

  $("#loadMoreActivity").addEventListener("click", () => {
    state.activityLimit += 8;
    loadActivity();
  });

  $("#historySearch").addEventListener("input", () => {
    clearTimeout($("#historySearch").timer);
    $("#historySearch").timer = setTimeout(loadHistory, 240);
  });
  $$("input[name='categoryFilter'], input[name='sentimentFilter'], #urgentOnly").forEach((input) => input.addEventListener("change", applyHistoryFilters));
  $("#confidenceFilter").addEventListener("input", () => {
    $("#confidenceFilterValue").textContent = `${$("#confidenceFilter").value}%`;
  });
  $("#applyFilters").addEventListener("click", applyHistoryFilters);
  $("#prevPage").addEventListener("click", () => {
    state.historyPage = Math.max(1, state.historyPage - 1);
    renderTicketCards();
  });
  $("#nextPage").addEventListener("click", () => {
    const max = Math.max(1, Math.ceil(state.filteredTickets.length / state.pageSize));
    state.historyPage = Math.min(max, state.historyPage + 1);
    renderTicketCards();
  });

  document.addEventListener("click", (event) => {
    const openButton = event.target.closest("[data-open-ticket]");
    if (openButton) openTicketModal(openButton.dataset.openTicket);
    const statusButton = event.target.closest("[data-status]");
    if (statusButton) updateTicketStatus(statusButton.dataset.ticket, statusButton.dataset.status);
    const deleteButton = event.target.closest("[data-delete-ticket]");
    if (deleteButton) deleteTicket(deleteButton.dataset.deleteTicket);
  });
  $("#closeModal").addEventListener("click", () => $("#ticketModal").classList.remove("open"));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") $("#ticketModal").classList.remove("open");
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") submitTicket();
  });

  $$(".settings-tab").forEach((tab) => tab.addEventListener("click", () => {
    $$(".settings-tab").forEach((item) => item.classList.remove("active"));
    $$(".settings-section").forEach((section) => section.classList.remove("active"));
    tab.classList.add("active");
    $(`#settings-${tab.dataset.settings}`).classList.add("active");
  }));
  $("#confidenceThreshold").addEventListener("input", () => $("#thresholdValue").textContent = `${$("#confidenceThreshold").value}%`);
  $("#addCategory").addEventListener("click", () => toast("Custom category editor is ready for connected admin storage."));
  $("#inviteUser").addEventListener("click", () => toast(`Invite prepared for ${$("#inviteEmail").value || "new user"}.`, "success"));
  $("#saveSettings").addEventListener("click", () => toast("Settings saved for this workspace.", "success"));
  $("#accentPicker").addEventListener("input", (event) => document.documentElement.style.setProperty("--secondary", event.target.value));
  $("#densitySelect").addEventListener("change", (event) => document.body.classList.toggle("compact-density", event.target.value === "Compact"));

  $$(".enterprise-table th[data-sort]").forEach((th) => th.addEventListener("click", () => {
    state.sortKey = th.dataset.sort;
    state.sortDirection = state.sortDirection === "asc" ? "desc" : "asc";
    state.tickets.sort((a, b) => String(a[state.sortKey] || a.classification?.[state.sortKey] || "").localeCompare(String(b[state.sortKey] || b.classification?.[state.sortKey] || "")));
    if (state.sortDirection === "desc") state.tickets.reverse();
    renderAnalyticsTable();
  }));
}

function init() {
  setupTheme();
  setupClock();
  setupParticles();
  setupTilt();
  setupSettings();
  setupEvents();
  renderTemplates();
  updateCharacterProgress();
  const hash = window.location.hash.replace("#", "");
  setPage(["dashboard", "classifier", "analytics", "history", "settings"].includes(hash) ? hash : "dashboard");
  analyzeTicket(false);
}

document.addEventListener("DOMContentLoaded", init);
