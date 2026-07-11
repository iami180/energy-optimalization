const API = "";

/* ————————————————————————————————————————————————
   Appliances — pick from these; the optimizer finds the
   cheapest hours to run each one.
———————————————————————————————————————————————— */
const APPLIANCES = [
  { id: "mosogep", name: "Mosógép", icon: "🧺", kwh: 1.4, hours: 2, on: true },
  { id: "mosogato", name: "Mosogatógép", icon: "🍽️", kwh: 1.1, hours: 2, on: true },
  { id: "szarito", name: "Szárítógép", icon: "🌀", kwh: 2.5, hours: 2, on: false },
  { id: "ev", name: "EV töltés", icon: "🚗", kwh: 11, hours: 3, on: false },
  { id: "bojler", name: "Vízmelegítő", icon: "🚿", kwh: 3.5, hours: 2, on: false },
];

const iconByName = Object.fromEntries(APPLIANCES.map((a) => [a.name, a.icon]));

let priceChart;
let lastPrices = null;
let lastResult = null;

/* —— Theme —— */
function cssVar(name) {
  return getComputedStyle(document.body).getPropertyValue(name).trim();
}

function themeColors() {
  return {
    text: cssVar("--text"),
    secondary: cssVar("--text-secondary"),
    muted: cssVar("--muted"),
    grid: cssVar("--gridline"),
    baseline: cssVar("--baseline"),
    surface: cssVar("--surface"),
    series1: cssVar("--series-1"),
    series1Soft: cssVar("--series-1-soft"),
    bandCheap: cssVar("--band-cheap"),
    bandMid: cssVar("--band-mid"),
    bandExp: cssVar("--band-exp"),
    good: cssVar("--good-text"),
    critical: cssVar("--critical"),
  };
}

function currentTheme() {
  const explicit = document.documentElement.getAttribute("data-theme");
  if (explicit === "light" || explicit === "dark") return explicit;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function applyTheme(theme) {
  const root = document.documentElement;
  if (theme === "light" || theme === "dark") root.setAttribute("data-theme", theme);
  else root.removeAttribute("data-theme");
}

function initTheme() {
  const saved = localStorage.getItem("heo-theme");
  if (saved === "light" || saved === "dark") applyTheme(saved);
  const btn = document.getElementById("theme-toggle");
  if (!btn) return;
  btn.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    applyTheme(next);
    localStorage.setItem("heo-theme", next);
    if (lastPrices) render();
  });
}

/* —— Formatting —— */
function fmtNum(n, frac = 0) {
  return Number(n).toLocaleString("hu-HU", {
    minimumFractionDigits: frac,
    maximumFractionDigits: frac,
  });
}

function price(n) {
  const frac = Number.isInteger(n) ? 0 : 1;
  return `${fmtNum(n, frac)} Ft/kWh`;
}

function ft(n) {
  return `${fmtNum(n, 0)} Ft`;
}

function padHour(h) {
  return String(h).padStart(2, "0");
}

function hourRange(startHour, durationHours) {
  const end = (startHour + durationHours) % 24;
  return `${padHour(startHour)}:00 – ${padHour(end)}:00`;
}

function quartiles(prices) {
  const lo = Math.min(...prices);
  const hi = Math.max(...prices);
  return { lo, hi, q1: lo + (hi - lo) * 0.25, q3: lo + (hi - lo) * 0.75 };
}

/* —— Chart plugins —— */
function columnBounds(chart, i, n) {
  const center = chart.scales.x.getPixelForValue(i);
  const w = (chart.chartArea.right - chart.chartArea.left) / Math.max(n, 1);
  return { left: center - w / 2, width: w };
}

if (!window.__vizPluginsRegistered) {
  window.__vizPluginsRegistered = true;

  Chart.register({
    id: "priceBands",
    beforeDatasetsDraw(chart) {
      const opt = chart.options.plugins?.priceBands;
      if (!opt?.prices || !chart.chartArea) return;
      const p = opt.prices;
      const { q1, q3, lo, hi } = quartiles(p);
      if (hi === lo) return;
      const { top, bottom } = chart.chartArea;
      const ctx = chart.ctx;
      ctx.save();
      for (let i = 0; i < p.length; i++) {
        const { left, width } = columnBounds(chart, i, p.length);
        let fill = opt.mid;
        if (p[i] <= q1) fill = opt.cheap;
        else if (p[i] >= q3) fill = opt.exp;
        ctx.fillStyle = fill;
        ctx.fillRect(left, top, width, bottom - top);
      }
      ctx.restore();
    },
  });

  Chart.register({
    id: "nowLine",
    afterDatasetsDraw(chart) {
      const opt = chart.options.plugins?.nowLine;
      if (opt?.hour == null || !chart.chartArea) return;
      const x = chart.scales.x.getPixelForValue(opt.hour);
      const { top, bottom } = chart.chartArea;
      const ctx = chart.ctx;
      ctx.save();
      ctx.strokeStyle = opt.color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x, top + 14);
      ctx.lineTo(x, bottom);
      ctx.stroke();
      // "MOST" chip
      ctx.font = "600 11px 'DM Sans', system-ui, sans-serif";
      const label = "MOST";
      const tw = ctx.measureText(label).width + 12;
      const cx = Math.min(Math.max(x, chart.chartArea.left + tw / 2), chart.chartArea.right - tw / 2);
      ctx.fillStyle = opt.color;
      ctx.beginPath();
      ctx.roundRect(cx - tw / 2, top, tw, 18, 5);
      ctx.fill();
      ctx.fillStyle = opt.chipText;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(label, cx, top + 9);
      ctx.restore();
    },
  });
}

/* —— Appliance UI —— */
function renderApplianceList() {
  const wrap = document.getElementById("appliance-list");
  wrap.innerHTML = APPLIANCES.map(
    (a) => `
    <div class="appliance">
      <label class="appliance-head">
        <input type="checkbox" data-role="on" data-id="${a.id}" ${a.on ? "checked" : ""} />
        <span class="appliance-icon" aria-hidden="true">${a.icon}</span>
        <span class="appliance-name">${a.name}</span>
      </label>
      <div class="appliance-fields">
        <label>kWh<input type="number" data-role="kwh" data-id="${a.id}" value="${a.kwh}" min="0.1" step="0.1" /></label>
        <label>óra<input type="number" data-role="hours" data-id="${a.id}" value="${a.hours}" min="1" max="24" step="1" /></label>
      </div>
    </div>`,
  ).join("");
}

function collectLoads() {
  const loads = [];
  for (const a of APPLIANCES) {
    const on = document.querySelector(`input[data-role="on"][data-id="${a.id}"]`);
    if (!on || !on.checked) continue;
    const kwh = Number(document.querySelector(`input[data-role="kwh"][data-id="${a.id}"]`).value);
    const hours = Number(document.querySelector(`input[data-role="hours"][data-id="${a.id}"]`).value);
    if (kwh > 0 && hours >= 1) {
      loads.push({
        name: a.name,
        energy_kwh: kwh,
        duration_hours: hours,
        priority: "MED",
        flexibility: 5,
        earliest_start_hour: 0,
        latest_end_hour: 23,
      });
    }
  }
  return loads;
}

/* —— Settings persistence (per IP, server-side) —— */
function collectSettings() {
  return {
    appliances: APPLIANCES.map((a) => {
      const on = document.querySelector(`input[data-role="on"][data-id="${a.id}"]`);
      const kwh = document.querySelector(`input[data-role="kwh"][data-id="${a.id}"]`);
      const hours = document.querySelector(`input[data-role="hours"][data-id="${a.id}"]`);
      return {
        id: a.id,
        on: !!(on && on.checked),
        kwh: Number(kwh?.value) || a.kwh,
        hours: Number(hours?.value) || a.hours,
      };
    }),
    max_kw: Number(document.getElementById("max-kw").value) || 12,
    use_live_spot: document.getElementById("use-live-spot").checked,
  };
}

function applySettings(s) {
  if (!s) return;
  const byId = Object.fromEntries((s.appliances || []).map((a) => [a.id, a]));
  for (const a of APPLIANCES) {
    const saved = byId[a.id];
    if (!saved) continue;
    a.on = !!saved.on;
    if (saved.kwh > 0) a.kwh = saved.kwh;
    if (saved.hours >= 1) a.hours = saved.hours;
  }
  renderApplianceList();
  if (typeof s.max_kw === "number") document.getElementById("max-kw").value = s.max_kw;
  document.getElementById("use-live-spot").checked = !!s.use_live_spot;
}

async function loadSettings() {
  try {
    const res = await fetch(`${API}/api/settings`);
    if (!res.ok) return;
    const data = await res.json();
    if (data.found && data.settings) applySettings(data.settings);
  } catch (err) {
    console.warn("Nem sikerült betölteni a mentett beállításokat:", err);
  }
}

let saveTimer = null;
function scheduleSave() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveSettings, 600);
}

async function saveSettings() {
  const status = document.getElementById("save-status");
  try {
    const res = await fetch(`${API}/api/settings`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collectSettings()),
    });
    if (!res.ok) throw new Error(res.statusText);
    status.textContent = "Beállítások mentve ✓";
    status.classList.remove("save-status--err");
    clearTimeout(status._t);
    status._t = setTimeout(() => (status.textContent = ""), 2500);
  } catch (err) {
    console.warn("Mentés sikertelen:", err);
    status.textContent = "A mentés nem sikerült";
    status.classList.add("save-status--err");
  }
}

/* —— Data —— */
async function fetchPricesOnly(useLive) {
  const url = useLive ? `${API}/api/prices/live-profile` : `${API}/api/prices/test-profile`;
  const res = await fetch(url);
  if (!res.ok) {
    // Fall back to the test profile when the live provider is unavailable.
    if (useLive) return fetchPricesOnly(false);
    throw new Error((await res.text()) || res.statusText);
  }
  const data = await res.json();
  return data.points.map((p) => ({ hour: p.hour, price: p.price }));
}

async function runOptimize(loads, useLive) {
  const res = await fetch(`${API}/api/electricity/optimize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      loads,
      max_kw_per_hour: Number(document.getElementById("max-kw").value) || 12,
      use_live_spot_prices: useLive,
      naive_mode: "evening_18",
    }),
  });
  let data = {};
  try {
    data = await res.json();
  } catch {
    data = {};
  }
  if (!res.ok) {
    const d = data.detail;
    if (res.status === 422 && d && typeof d === "object" && Array.isArray(d.violations)) {
      throw new Error(d.violations.join(" · "));
    }
    throw new Error(typeof d === "string" ? d : d?.message || res.statusText);
  }
  return data;
}

/* —— Render —— */
function renderHero(prices) {
  const values = prices.map((p) => p.price);
  const nowHour = new Date().getHours();
  const nowRow = prices.find((p) => p.hour === nowHour) || prices[0];
  const { q1, q3 } = quartiles(values);
  const avg = values.reduce((a, b) => a + b, 0) / values.length;
  const cheapest = prices.reduce((a, b) => (b.price < a.price ? b : a));

  document.getElementById("now-price").textContent = price(nowRow.price);

  const badge = document.getElementById("now-badge");
  badge.hidden = false;
  badge.classList.remove("badge-cheap", "badge-exp", "badge-mid");
  let state;
  if (nowRow.price <= q1) {
    state = "cheap";
    badge.textContent = "OLCSÓ";
    badge.classList.add("badge-cheap");
  } else if (nowRow.price >= q3) {
    state = "exp";
    badge.textContent = "DRÁGA";
    badge.classList.add("badge-exp");
  } else {
    state = "mid";
    badge.textContent = "KÖZEPES";
    badge.classList.add("badge-mid");
  }

  const sub = document.getElementById("now-sub");
  if (state === "cheap") {
    sub.textContent = "Jó idő elindítani a gépeket.";
  } else if (state === "exp") {
    sub.textContent = `Most drága — a legolcsóbb ma ${cheapest.hour}:00 (${price(cheapest.price)}).`;
  } else {
    sub.textContent = `A legolcsóbb ma ${cheapest.hour}:00 (${price(cheapest.price)}).`;
  }

  document.getElementById("avg-metric").textContent = price(Math.round(avg));
  document.getElementById("avg-sub").textContent = `átlag · ma ${fmtNum(Math.min(...values))}–${fmtNum(
    Math.max(...values),
  )} Ft/kWh között`;
}

function renderSavings(result) {
  const saveEl = document.getElementById("save-metric");
  const subEl = document.getElementById("save-sub");
  if (!result) {
    saveEl.textContent = "–";
    subEl.textContent = "Pipálj be egy gépet a becsléshez";
    return;
  }
  const sav = result.savings_vs_baseline;
  saveEl.textContent = ft(Math.max(0, sav));
  subEl.textContent =
    sav > 0.5
      ? "Ft/nap · okos időzítéssel vs. esti indítás"
      : "Nincs érdemi különbség az esti indításhoz képest";
}

function render() {
  const c = themeColors();
  const prices = lastPrices;
  const values = prices.map((p) => p.price);
  const labels = prices.map((p) => `${p.hour}:00`);
  const nowHour = new Date().getHours();

  renderHero(prices);

  const opts = {
    responsive: true,
    maintainAspectRatio: false,
    interaction: { mode: "index", intersect: false },
    plugins: {
      legend: { display: false },
      tooltip: {
        backgroundColor: c.surface,
        titleColor: c.text,
        bodyColor: c.secondary,
        borderColor: c.grid,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 8,
        callbacks: { label: (i) => `${price(i.raw)}` },
      },
      priceBands: { prices: values, cheap: c.bandCheap, mid: c.bandMid, exp: c.bandExp },
      nowLine: { hour: nowHour, color: c.text, chipText: c.surface },
    },
    scales: {
      x: {
        ticks: { color: c.muted, maxRotation: 0, autoSkip: true, autoSkipPadding: 14 },
        grid: { color: c.grid, drawTicks: false },
        border: { color: c.baseline },
      },
      y: {
        ticks: { color: c.muted },
        grid: { color: c.grid, drawTicks: false },
        border: { display: false },
        title: { display: true, text: "Ft/kWh", color: c.muted },
      },
    },
  };

  if (priceChart) priceChart.destroy();
  priceChart = new Chart(document.getElementById("price-chart"), {
    type: "line",
    data: {
      labels,
      datasets: [
        {
          label: "Ár",
          data: values,
          borderColor: c.series1,
          backgroundColor: c.series1Soft,
          fill: true,
          tension: 0.3,
          borderWidth: 2,
          pointRadius: 0,
          pointHoverRadius: 4,
        },
      ],
    },
    options: opts,
  });

  renderSchedule(lastResult);
  renderSavings(lastResult);
}

function renderSchedule(result) {
  const wrap = document.getElementById("schedule-list");
  const blocks = result?.optimal_schedule || [];
  if (!blocks.length) {
    wrap.innerHTML = `<p class="hint" style="margin:0">Pipálj be legalább egy gépet a bal oldalon.</p>`;
    return;
  }
  const cheapest = Math.min(...blocks.map((b) => b.average_price));
  const sorted = [...blocks].sort((a, b) => a.start_hour - b.start_hour);
  wrap.innerHTML = sorted
    .map((b) => {
      const isCheapest = b.average_price <= cheapest + 0.001;
      return `
      <div class="sched-row">
        <span class="sched-icon" aria-hidden="true">${iconByName[b.name] || "🔌"}</span>
        <div class="sched-main">
          <p class="sched-name">${b.name}${isCheapest ? '<span class="sched-tag">legolcsóbb</span>' : ""}</p>
          <p class="sched-time">${hourRange(b.start_hour, b.duration_hours)}</p>
        </div>
        <div class="sched-cost">
          <p class="sched-price">${price(Math.round(b.average_price))}</p>
          <p class="sched-total">≈ ${ft(b.energy_cost)}</p>
        </div>
      </div>`;
    })
    .join("");
}

/* —— Orchestration —— */
function setError(msg) {
  document.getElementById("notes").textContent = msg || "";
}

async function refresh() {
  setError("");
  const useLive = document.getElementById("use-live-spot").checked;
  const loads = collectLoads();

  try {
    if (loads.length) {
      const result = await runOptimize(loads, useLive);
      lastResult = result;
      lastPrices = result.hours.map((h) => ({ hour: h.hour, price: h.price }));
      if (result.notes) setError(result.notes);
    } else {
      lastResult = null;
      lastPrices = await fetchPricesOnly(useLive);
    }
    render();
  } catch (err) {
    console.error(err);
    setError(`Hiba: ${err.message}`);
  }
}

/* —— Wire up —— */
function onInputChange() {
  refresh();
  scheduleSave();
}

renderApplianceList();
initTheme();

document.getElementById("recalc").addEventListener("click", onInputChange);
document.getElementById("use-live-spot").addEventListener("change", onInputChange);
document.getElementById("max-kw").addEventListener("change", onInputChange);
document.getElementById("appliance-list").addEventListener("change", onInputChange);

(async () => {
  await loadSettings();
  refresh();
})();
