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
let lastHousehold = null;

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
    use_live_spot: false,
    annual_kwh: Number(document.getElementById("annual-kwh").value) || 0,
    discount_rate: Number(document.getElementById("discount-rate").value) || 0,
    market_rate: Number(document.getElementById("market-rate").value) || 0,
    standby_w: Number(document.getElementById("standby-w").value) || 0,
    heating_kwh: Number(document.getElementById("heating-kwh").value) || 0,
    hotwater_kwh: Number(document.getElementById("hotwater-kwh").value) || 0,
    household_size: Number(document.getElementById("household-size").value) || 1,
    monthly_water: Number(document.getElementById("monthly-water").value) || 0,
    water_rate: Number(document.getElementById("water-rate").value) || 0,
    shower_minutes: Number(document.getElementById("shower-minutes").value) || 0,
    solar_kwp: Number(document.getElementById("solar-kwp").value) || 0,
    solar_investment: Number(document.getElementById("solar-investment").value) || 0,
    latitude: Number(document.getElementById("latitude").value) || 47.4979,
    longitude: Number(document.getElementById("longitude").value) || 19.0402,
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
  for (const [id, key] of [
    ["annual-kwh", "annual_kwh"], ["discount-rate", "discount_rate"],
    ["market-rate", "market_rate"], ["standby-w", "standby_w"],
    ["heating-kwh", "heating_kwh"], ["hotwater-kwh", "hotwater_kwh"],
    ["household-size", "household_size"], ["monthly-water", "monthly_water"],
    ["water-rate", "water_rate"], ["shower-minutes", "shower_minutes"],
    ["solar-kwp", "solar_kwp"], ["solar-investment", "solar_investment"],
    ["latitude", "latitude"], ["longitude", "longitude"],
  ]) {
    if (typeof s[key] === "number") document.getElementById(id).value = s[key];
  }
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

function activeResidentialRate() {
  const annual = Number(document.getElementById("annual-kwh").value) || 0;
  return annual > 2523
    ? Number(document.getElementById("market-rate").value) || 0
    : Number(document.getElementById("discount-rate").value) || 0;
}

function residentialPrices() {
  const rate = activeResidentialRate();
  return Array.from({ length: 24 }, (_, hour) => ({ hour, price: rate }));
}

async function runOptimize(loads) {
  const res = await fetch(`${API}/api/electricity/optimize`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      loads,
      max_kw_per_hour: Number(document.getElementById("max-kw").value) || 12,
      prices: { points: residentialPrices() },
      use_live_spot_prices: false,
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

async function analyzeHousehold() {
  const res = await fetch(`${API}/api/household/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      annual_consumption_kwh: Number(document.getElementById("annual-kwh").value) || 0,
      discounted_quota_kwh: 2523,
      discounted_rate_huf_kwh: Number(document.getElementById("discount-rate").value) || 0,
      above_quota_rate_huf_kwh: Number(document.getElementById("market-rate").value) || 0,
      standby_power_w: Number(document.getElementById("standby-w").value) || 0,
      electric_heating_kwh_year: Number(document.getElementById("heating-kwh").value) || 0,
      hot_water_kwh_year: Number(document.getElementById("hotwater-kwh").value) || 0,
      heating_setback_c: 1,
      household_size: Number(document.getElementById("household-size").value) || 1,
      monthly_water_m3: Number(document.getElementById("monthly-water").value) || 0,
      water_rate_huf_m3: Number(document.getElementById("water-rate").value) || 0,
      shower_minutes_per_person_day: Number(document.getElementById("shower-minutes").value) || 0,
      latitude: Number(document.getElementById("latitude").value) || 47.4979,
      longitude: Number(document.getElementById("longitude").value) || 19.0402,
      solar_system_kwp: Number(document.getElementById("solar-kwp").value) || 0,
      solar_investment_huf: Number(document.getElementById("solar-investment").value) || 0,
    }),
  });
  if (!res.ok) throw new Error((await res.text()) || res.statusText);
  return res.json();
}

/* —— Render —— */
function renderHero(prices) {
  document.getElementById("now-price").textContent = lastHousehold ? ft(lastHousehold.total_annual_household_spend_huf) : "–";
  const badge = document.getElementById("now-badge");
  badge.hidden = false;
  badge.classList.remove("badge-cheap", "badge-exp", "badge-mid");
  badge.classList.add("badge-mid");
  badge.textContent = "AUDIT";
  document.getElementById("now-sub").textContent = lastHousehold
    ? `Villany + víz · ${fmtNum(lastHousehold.savings_rate_percent, 1)}% azonosított lehetőség`
    : "A megadott számlák alapján";
  if (lastHousehold) {
    document.getElementById("avg-metric").textContent = ft(lastHousehold.monthly_average_cost_huf);
    document.getElementById("avg-sub").textContent = `${fmtNum(lastHousehold.annual_cost_huf)} Ft/év becsült energiaköltség`;
  }
}

function renderSavings(result) {
  const saveEl = document.getElementById("save-metric");
  const subEl = document.getElementById("save-sub");
  if (!lastHousehold) {
    saveEl.textContent = "–";
    subEl.textContent = "Pipálj be egy gépet a becsléshez";
    return;
  }
  const sav = lastHousehold.potential_annual_saving_huf;
  saveEl.textContent = ft(sav);
  subEl.textContent = sav > 0
    ? `${fmtNum(lastHousehold.potential_annual_saving_kwh, 1)} kWh/év csökkentés`
    : "Adj meg készenléti, fűtési vagy bojlerfogyasztást";
}

function renderOpportunities() {
  const wrap = document.getElementById("opportunity-list");
  const items = lastHousehold?.opportunities || [];
  const sourceText = lastHousehold?.data_sources?.length ? ` Források: ${lastHousehold.data_sources.join(" · ")}.` : "";
  const solarText = lastHousehold?.solar_yield_kwh_year ? ` Becsült napelemtermelés: ${fmtNum(lastHousehold.solar_yield_kwh_year)} kWh/év.` : "";
  document.getElementById("cost-disclaimer").textContent = `${lastHousehold?.disclaimer || ""}${solarText}${sourceText}`;
  if (!items.length) {
    wrap.innerHTML = '<p class="hint" style="margin:0">Adj meg fogyasztási adatokat a személyre szabott becsléshez.</p>';
    return;
  }
  wrap.innerHTML = items.map((item) => `
    <div class="sched-row">
      <div class="sched-main">
        <p class="sched-name">${item.title}<span class="sched-tag">${item.category}</span></p>
        <p class="opportunity-action">${item.action}</p>
        <p class="hint">${item.assumption}</p>
      </div>
      <div class="sched-cost"><p class="sched-price">${ft(item.annual_saving_huf)}/év</p><p class="sched-total">${item.payback_years ? `${fmtNum(item.payback_years, 1)} év megtérülés` : item.annual_saving_kwh > 0 ? `${fmtNum(item.annual_saving_kwh, 1)} kWh` : "azonnali lépés"}</p></div>
    </div>`).join("");
}

function render() {
  const c = themeColors();
  renderHero(lastPrices);
  const spend = lastHousehold?.category_spend_huf || {};
  const labels = Object.keys(spend);
  const values = Object.values(spend);
  document.getElementById("weather-summary").textContent = lastHousehold?.weather_summary || "Az időjárási szolgáltatás most nem elérhető; a költségszámítás ettől még működik.";

  const opts = {
    responsive: true,
    maintainAspectRatio: false,
    indexAxis: "y",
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
        callbacks: { label: (i) => `${ft(i.raw)}/év` },
      },
    },
    scales: {
      x: {
        ticks: { color: c.muted, callback: (v) => `${fmtNum(v / 1000)}e` },
        grid: { color: c.grid, drawTicks: false },
        border: { color: c.baseline },
      },
      y: {
        ticks: { color: c.muted },
        grid: { color: c.grid, drawTicks: false },
        border: { display: false },
        title: { display: false },
      },
    },
  };

  if (priceChart) priceChart.destroy();
  priceChart = new Chart(document.getElementById("price-chart"), {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Éves költség",
          data: values,
          borderColor: c.series1,
          backgroundColor: [c.series1, c.good],
          borderRadius: 8,
          borderWidth: 0,
        },
      ],
    },
    options: opts,
  });

  renderSchedule(lastResult);
  renderSavings(lastResult);
  renderOpportunities();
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
          <p class="sched-name">${b.name}${isCheapest ? '<span class="sched-tag">azonos tarifa</span>' : ""}</p>
          <p class="sched-time">Bármikor · ${b.duration_hours} óra · A1 tarifán az időpont nem változtat a költségen</p>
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
  const loads = collectLoads();

  try {
    lastHousehold = await analyzeHousehold();
    if (loads.length) {
      const result = await runOptimize(loads);
      lastResult = result;
      lastPrices = result.hours.map((h) => ({ hour: h.hour, price: h.price }));
      if (result.notes) setError(result.notes);
    } else {
      lastResult = null;
      lastPrices = residentialPrices();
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
document.getElementById("max-kw").addEventListener("change", onInputChange);
document.getElementById("appliance-list").addEventListener("change", onInputChange);
document.querySelector(".household-fields").addEventListener("change", onInputChange);

(async () => {
  await loadSettings();
  refresh();
})();
