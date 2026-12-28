"use strict";

const paths = {
  overview: '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
  calibration: '<path d="M3 17 8 12l4 3 8-10"/><circle cx="8" cy="12" r="2"/><circle cx="12" cy="15" r="2"/><path d="M3 21h18"/>',
  circuit: '<rect x="9" y="2" width="6" height="5" rx="1"/><rect x="2" y="17" width="6" height="5" rx="1"/><rect x="16" y="17" width="6" height="5" rx="1"/><path d="M12 7v5H5v5m7-5h7v5"/>',
  scenarios: '<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="3" fill="currentColor" stroke="none"/><circle cx="15" cy="17" r="3" fill="currentColor" stroke="none"/>',
  benchmark: '<path d="M4 20V10m5 10V5m6 15v-8m5 8V3"/>',
  database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v7c0 4 16 4 16 0V5M4 12v6c0 4 16 4 16 0v-6"/>',
  layers: '<path d="m3 8 9-5 9 5-9 5-9-5Zm0 5 9 5 9-5m-18 5 9 5 9-5"/>',
  download: '<path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/>',
  report: '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 12h7m-7 4h7"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  menu: '<path d="M3 6h18M3 12h18M3 18h18"/>',
  bolt: '<path d="m13 2-9 12h7l-1 8 10-13h-7l0-7Z"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
  gauge: '<path d="M4 18a9 9 0 1 1 16 0M12 14l5-6"/><circle cx="12" cy="14" r="2"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v1"/>',
  check: '<path d="m4 12 5 5L20 6"/>'
};
function icon(name) { return '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">' + (paths[name] || "") + '</svg>'; }
document.querySelectorAll("[data-icon]").forEach(el => { el.innerHTML = icon(el.dataset.icon); });
const $ = s => document.querySelector(s);
const esc = x => String(x == null ? "" : x).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = (x, d = 0) => Number(x).toLocaleString("en-US", {maximumFractionDigits:d, minimumFractionDigits:d});
const compact = x => Math.abs(x) >= 1000 ? num(x / 1000, 1) + "k" : num(x, 0);
const money = x => "₹" + num(x);
const monthNames = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const snapshot = window.URBANSYNQ_SNAPSHOT || null;
const state = {page:"overview", building:"", mode:"ac_vs_rest", data:null, chart:"monthly", month:0,
  kind:"demand", value:10, cost:50000, generation:0, exports:0, circuit:null, selected:null,
  preview:null, circuitZoom:false, circuitView:"3d", benchmark:null, request:0, scenarioRequest:0};
const pages = {
  overview:["Overview","Energy overview","Explore measured electricity use and calibrated building models."],
  calibration:["Calibration","Model calibration","Inspect fitted parameters, monthly errors and model assumptions."],
  circuit:["Circuit view","Circuit explorer","Explore the representative electrical layout and its estimated connected loads."],
  scenarios:["What-if studio","What-if studio","Compare projected changes using the UrbanSynq scenario engine."],
  benchmark:["Benchmark","Train / test benchmark","Evaluate shared calibration factors on buildings held out from training."]
};
function params(extra = {}) { return new URLSearchParams({building:state.building, mode:state.mode, ...extra}).toString(); }
async function api(path, extra = {}) {
  if (snapshot) return snapshotApi(path, extra);
  const response = await fetch(path + "?" + params(extra));
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Unable to load workspace.");
  return data;
}
function snapshotApi(path, extra) {
  if (path === "/api/buildings") return snapshot.buildings;
  if (path === "/api/overview") return snapshot.overview[state.building][state.mode];
  if (path === "/api/benchmark") return snapshot.benchmark[state.mode];
  if (path === "/api/circuit") {
    const data = JSON.parse(JSON.stringify(snapshot.circuit));
    if (!extra.node || Number(extra.factor) === 1) return data;
    const nodes = data.nodes, byId = new Map(nodes.map(n => [n.id,n]));
    const target = extra.node, factor = Number(extra.factor);
    if (!byId.has(target) || factor < .25 || factor > 2) throw new Error("Invalid layout preview.");
    function scale(id) {
      const n = byId.get(id);
      if (n.type === "load") { n.rating_w *= factor; n.kw *= factor; n.kwh_month *= factor; }
      nodes.filter(c => c.parent === id).forEach(c => scale(c.id));
    }
    scale(target);
    function roll(id) {
      const n = byId.get(id), kids = nodes.filter(c => c.parent === id);
      if (kids.length) {
        kids.forEach(c => roll(c.id));
        n.kw = kids.reduce((a,c) => a+c.kw,0);
        n.kwh_month = kids.reduce((a,c) => a+c.kwh_month,0);
      }
      n.loading_pct = n.rating_kva ? n.kw*.7/.9/n.rating_kva*100 : null;
      n.overloaded = n.loading_pct != null && n.loading_pct > 100;
    }
    roll(nodes.find(n => !n.parent).id);
    data.preview_node = target; data.factor = factor;
    return data;
  }
  if (path === "/api/scenario") {
    const key = extra.kind === "pf" ? Number(extra.value).toFixed(2) : String(Number(extra.value));
    const entry = snapshot.scenarios[state.building][extra.kind]?.[key];
    if (!entry) throw new Error("This scenario requires the Python workspace.");
    const result = {...entry}, unitCost = Number(extra.cost);
    result.cost = extra.kind === "demand" ? unitCost : entry.cost * unitCost;
    result.payback = result.cost && result.annual_saving > 0 ? result.cost/result.annual_saving : null;
    return result;
  }
  if (path === "/api/sensitivity") {
    const size = Number(extra.size), cost = Number(extra.cost);
    const sizes = [...new Set([Math.max(1,size*.5),size,Math.min(100,size*1.5)].map(Math.round))];
    return [.9,1,1.1].flatMap(f => sizes.map(s => {
      const base = snapshot.scenarios[state.building].solar[String(Math.round(s))];
      const saving = base.annual_saving * f;
      return {tariff_factor:f,size:s,saving,payback:saving > 0 ? s*cost/saving : null};
    }));
  }
  throw new Error("This action requires the Python workspace.");
}
function notice(message = "") { $("#notice").hidden = !message; $("#notice").textContent = message; }
function metric(label, value, unit, note, symbol) {
  return '<article class="metric"><div class="metric-top"><span class="metric-label">' + label +
    '</span><span class="metric-icon">' + icon(symbol) + '</span></div><div class="metric-value">' +
    value + ' <small>' + unit + '</small></div><p class="metric-note">' + note + '</p></article>';
}
function tip(title, text) {
  return '<aside class="insight">' + icon("info") + '<div><strong>' + title + '</strong><p>' + text + '</p></div></aside>';
}
function modeSelect() {
  return '<label class="field">Calibration mode<select id="mode">' +
    [["ac_vs_rest","AC vs. rest"],["global","Global scale"],["load_type","Per load type"]].map(([v,l]) =>
      '<option value="' + v + '"' + (v === state.mode ? " selected" : "") + '>' + l + '</option>').join("") +
    '</select></label>';
}
function health(d) {
  const fraction = Math.min(d.cv_rmse / 15, 1);
  return '<article class="card health-card"><div class="card-head"><div><h2>Model health</h2>' +
    '<p class="card-sub">Monthly calibration fit</p></div></div><div class="ring-wrap"><div class="ring">' +
    '<svg viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="48" fill="none" stroke="#e5ebdf" stroke-width="10"/>' +
    '<circle cx="60" cy="60" r="48" fill="none" stroke="' + (d.passes ? "#75a64b" : "#bd8240") +
    '" stroke-width="10" stroke-linecap="round" stroke-dasharray="' + (301.59 * fraction) + ' 301.59"/></svg>' +
    '<div class="ring-center"><strong>' + num(d.cv_rmse,1) + '%</strong><small>CV(RMSE)</small></div></div></div>' +
    '<div class="health-line"><span>NMBE</span><strong>' + num(d.nmbe,2) + '%</strong></div>' +
    '<div class="health-line"><span>Monthly limits</span><span class="health-status ' + (d.passes ? "" : "warn") + '">' +
    (d.passes ? "Within limits" : "Outside limits") + '</span></div></article>';
}
function chartCard(d) {
  return '<article class="card"><div class="card-head"><div><h2>' +
    (state.chart === "monthly" ? "Monthly energy profile" : "Average hourly profile") +
    '</h2><p class="card-sub">' + (state.chart === "monthly" ? "Measured vs. calibrated consumption" : "Measured hourly average for the selected month") +
    '</p></div><div class="segmented" aria-label="Chart view">' +
    ["monthly","daily"].map(v => '<button data-chart="' + v + '" class="' + (state.chart === v ? "active" : "") +
      '">' + (v === "monthly" ? "Monthly" : "Hourly") + '</button>').join("") + '</div></div>' +
    (state.chart === "monthly" ? '<div class="legend"><span><i></i> Measured</span><span><i class="model-line"></i> Modelled</span></div>' :
      '<label class="field">Month<select id="chart-month">' + monthNames.map((m,i) => '<option value="' + i + '"' +
        (i === state.month ? " selected" : "") + '>' + m + '</option>').join("") + '</select></label>') +
    '<div class="chart" id="chart"></div></article>';
}
function drawChart() {
  const el = $("#chart");
  if (!el || !state.data) return;
  const d = state.data, monthly = state.chart === "monthly";
  const labels = monthly ? d.months.map(m => monthNames[Number(m.month.slice(5,7))-1]) :
    Array.from({length:24}, (_,i) => String(i).padStart(2,"0") + ":00");
  const series = monthly ? [
    {name:"Measured", color:"#388253", values:d.months.map(m => m.measured)},
    {name:"Modelled", color:"#a2b541", values:d.months.map(m => m.modelled)}
  ] : [{name:"Measured", color:"#388253", values:d.daily[state.month]}];
  const W=660, H=260, L=54, R=14, T=15, B=34, pw=W-L-R, ph=H-T-B;
  const raw = Math.max(...series.flatMap(s => s.values), 1);
  const magnitude = Math.pow(10, Math.floor(Math.log10(raw)));
  const max = Math.ceil(raw / (magnitude / 2)) * (magnitude / 2);
  const x = i => L + i * pw / Math.max(labels.length-1,1);
  const y = v => T + ph - v / max * ph;
  let svg = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' +
    (monthly ? "Monthly measured and modelled energy in kWh" : "Average hourly measured energy in kWh") + '">';
  const id = "chart-fill";
  svg += '<defs><linearGradient id="' + id + '" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#70a95f" stop-opacity=".32"/><stop offset="1" stop-color="#70a95f" stop-opacity=".02"/></linearGradient></defs>';
  for (let i=0;i<=4;i++) {
    const v=max*i/4, yy=y(v);
    svg += '<line x1="' + L + '" x2="' + (W-R) + '" y1="' + yy + '" y2="' + yy + '" stroke="#dfe5da" stroke-dasharray="3 4"/>' +
      '<text x="' + (L-8) + '" y="' + (yy+4) + '" text-anchor="end" fill="#647369" font-size="11">' + compact(v) + '</text>';
  }
  series.forEach((s, si) => {
    const pts = s.values.map((v,i) => x(i) + "," + y(v)).join(" ");
    if (si === 0) svg += '<polygon points="' + L + ',' + (T+ph) + ' ' + pts + ' ' + (W-R) + ',' + (T+ph) + '" fill="url(#' + id + ')"/>';
    svg += '<polyline points="' + pts + '" fill="none" stroke="' + s.color + '" stroke-width="' + (si ? 2.4 : 3) + '" stroke-linejoin="round" stroke-linecap="round"' + (si ? ' stroke-dasharray="5 4"' : '') + '/>';
  });
  labels.forEach((label,i) => {
    if (monthly || i % 3 === 0) svg += '<text x="' + x(i) + '" y="' + (H-10) + '" text-anchor="middle" fill="#647369" font-size="11">' + label + '</text>';
    svg += '<rect class="chart-hit" tabindex="0" data-i="' + i + '" x="' + (x(i)-pw/(labels.length-1)/2) +
      '" y="' + T + '" width="' + (pw/(labels.length-1)) + '" height="' + ph + '" fill="transparent" aria-label="' +
      esc(label + ": " + series.map(s => s.name + " " + num(s.values[i]) + " kWh").join(", ")) + '"/>';
  });
  el.innerHTML = svg + '</svg><div class="chart-tooltip" hidden></div>';
  const tooltip = el.querySelector(".chart-tooltip");
  function show(i) {
    tooltip.innerHTML = '<strong>' + labels[i] + '</strong><br>' + series.map(s => s.name + ' · ' + num(s.values[i]) + ' kWh').join("<br>");
    tooltip.hidden = false;
    const left = x(i)/W*el.clientWidth;
    tooltip.style.left = Math.max(0, Math.min(left + 8, el.clientWidth - tooltip.offsetWidth)) + "px";
    tooltip.style.top = "4px";
  }
  el.querySelectorAll(".chart-hit").forEach(hit => {
    hit.addEventListener("pointerenter", () => show(Number(hit.dataset.i)));
    hit.addEventListener("focus", () => show(Number(hit.dataset.i)));
    hit.addEventListener("blur", () => { tooltip.hidden = true; });
  });
  el.addEventListener("pointerleave", () => { tooltip.hidden = true; }, {once:true});
}
function overviewView(d) {
  return '<div class="metrics">' +
    metric("Annual electricity", compact(d.annual_kwh), "kWh", "Measured across " + d.months.length + " months", "bolt") +
    metric("Peak demand", num(d.peak_kva,1), "kVA", "Hourly peak · assumed PF 0.92", "gauge") +
    metric("Calibration error", num(d.cv_rmse,1), "%", "CV(RMSE) · monthly fit", "target") +
    '</div><div class="dashboard-grid">' + chartCard(d) + health(d) + '</div>' +
    tip("About this view", "Electricity readings come from BDG2. The model uses a representative inventory and seasonal shapes. The fit shown uses the same months used for calibration. Explore Benchmark for held-out buildings.");
}
function calibrationView(d) {
  const rows = Object.entries(d.scales).map(([k,v]) => '<div class="scale-row"><span>' + esc(k) + '</span><strong>' + num(v,3) + '×</strong></div>').join("");
  const residuals = d.months.map(m => '<tr><td>' + esc(m.month) + '</td><td>' + num(m.measured) +
    '</td><td>' + num(m.modelled) + '</td><td>' + num(m.measured-m.modelled) + '</td></tr>').join("");
  return '<div class="controls">' + modeSelect() + '</div><div class="two-col"><article class="card"><h2>Fitted scale factors</h2>' +
    '<p class="card-sub">Multipliers applied to representative load groups</p>' + rows + '</article>' + health(d) + '</div>' +
    '<div style="margin-top:15px">' + chartCard(d) + '</div><article class="card" style="margin-top:15px"><h2>Monthly residuals</h2>' +
    '<div class="table-wrap"><table><thead><tr><th>Month</th><th>Measured kWh</th><th>Modelled kWh</th><th>Residual kWh</th></tr></thead><tbody>' +
    residuals + '</tbody></table></div></article>' + tip("Interpretation", "Monthly limits use |NMBE| ≤ 5% and CV(RMSE) ≤ 15%. Per-load-type factors can be difficult to identify from monthly totals.");
}
function render() {
  if (!state.data) return;
  const d = state.data;
  $("#building-meta").innerHTML = '<span>' + esc(d.building.usage) + '</span><span>' + num(d.building.area) +
    ' m²</span><span>' + num(d.hours) + ' hourly readings</span>';
  $("#export").href = "/api/export?" + params();
  $("#report").href = "/api/report?" + params();
  if (state.page === "overview") $("#view").innerHTML = overviewView(d);
  if (state.page === "calibration") $("#view").innerHTML = calibrationView(d);
  if (state.page === "circuit") renderCircuit();
  if (state.page === "scenarios") renderScenario();
  if (state.page === "benchmark") renderBenchmark();
  drawChart();
}

function renderCircuit() {
  if (state.circuitView === "2d") { renderCircuit2D(); return; }
  $("#view").innerHTML = '<article class="card twin-card"><div class="card-head"><div>' +
    '<div class="card-kicker" style="color:#52784d;margin-bottom:5px">THREE.JS DIGITAL TWIN</div>' +
    '<h2>3D electrical network</h2><p class="card-sub">Orbit the scene and select equipment to inspect or edit its load.</p>' +
    '</div><div class="segmented" aria-label="Circuit view"><button class="active" data-circuit-view="3d">3D</button>' +
    '<button data-circuit-view="2d">2D</button></div></div>' +
    '<iframe id="twin-frame" class="twin-frame" title="Interactive Three.js electrical network"></iframe></article>' +
    tip("Representative circuit", "The 3D twin uses the assumed electrical layout. Load edits are temporary previews and update the scene’s totals and example bill.");
  const frame = $("#twin-frame");
  if (snapshot) frame.srcdoc = snapshot.circuit_scene;
  else frame.src = "/api/circuit-scene";
}
async function renderCircuit2D() {
  const view = $("#view");
  view.innerHTML = '<div class="loading">Loading representative layout…</div>';
  try {
    if (!state.circuit) state.circuit = await api("/api/circuit");
    if (state.page !== "circuit") return;
    const nodes = state.circuit.nodes;
    const byId = new Map(nodes.map(n => [n.id,n]));
    const children = new Map(nodes.map(n => [n.id,[]]));
    nodes.forEach(n => { if (n.parent && children.has(n.parent)) children.get(n.parent).push(n.id); });
    const root = nodes.find(n => !n.parent);
    const pos = new Map();
    let leaf = 0, maxDepth = 0;
    function place(id, depth) {
      maxDepth = Math.max(depth, maxDepth);
      const kids = children.get(id);
      let x;
      if (!kids.length) { x = 57 + leaf * 112; leaf++; }
      else { const xs = kids.map(k => place(k,depth+1)); x = (xs[0]+xs[xs.length-1])/2; }
      pos.set(id,{x:x,y:22+depth*82});
      return x;
    }
    place(root.id,0);
    const width = Math.max(leaf*112+5, 750), height = 85+maxDepth*82;
    let svg = '<svg viewBox="0 0 ' + width + ' ' + height + '" style="width:' +
      (state.circuitZoom ? width + "px" : "100%") + '" role="group" aria-label="Representative electrical layout">';
    nodes.filter(n => n.parent).forEach(n => {
      const a=pos.get(n.parent), b=pos.get(n.id), mid=(a.y+38+b.y)/2;
      svg += '<path d="M' + a.x + ' ' + (a.y+38) + ' V' + mid + ' H' + b.x + ' V' + b.y +
        '" stroke="#91a78b" stroke-width="1.6" fill="none"/>';
    });
    if (!byId.has(state.selected)) state.selected = root.id;
    nodes.forEach(n => {
      const p=pos.get(n.id), label=n.id.replaceAll("_"," ");
      svg += '<g class="circuit-node ' + (state.selected === n.id ? "selected" : "") + '" data-node="' + esc(n.id) +
        '" tabindex="0" role="button" aria-label="' + esc(label) + '" transform="translate(' + (p.x-50) + ' ' + p.y + ')">' +
        '<rect width="100" height="38" rx="8"/><text x="50" y="15" text-anchor="middle">' + esc(label.length > 15 ? label.slice(0,14)+"…" : label) +
        '</text><text x="50" y="29" text-anchor="middle" style="font-size:9px;fill:#718575;font-weight:500">' + esc(n.type) + '</text></g>';
    });
    svg += '</svg>';
    view.innerHTML = '<article class="card"><div class="card-head"><div><h2>Electrical topology</h2>' +
      '<p class="card-sub">Select a node to inspect its estimated load.</p></div><div class="segmented">' +
      '<button data-circuit-view="3d">3D</button><button class="active" data-circuit-view="2d">2D</button></div></div>' +
      '<div class="controls"><button class="action-button ghost" id="circuit-zoom">' +
      (state.circuitZoom ? "Fit to view" : "Zoom in") + '</button></div>' +
      '<div class="circuit-scroll">' + svg + '</div><div id="node-detail"></div></article>' +
      tip("Layout assumptions", "BDG2 does not provide this circuit topology. Ratings, load counts and operating hours come from the representative layout. Loading uses 0.7 diversity and 0.9 power factor.");
    const scroller = view.querySelector(".circuit-scroll");
    scroller.scrollLeft = (scroller.scrollWidth - scroller.clientWidth) / 2;
    showNode(byId.get(state.selected));
  } catch (e) { view.innerHTML = '<div class="notice">' + esc(e.message) + '</div>'; }
}
function showNode(n) {
  const detail = $("#node-detail");
  if (!detail || !n) return;
  detail.innerHTML = '<h3 style="margin-top:16px">' + esc(n.id.replaceAll("_"," ")) + '</h3><div class="detail-grid">' +
    '<div><span class="muted">Connected load</span><strong>' + num(n.kw,1) + ' kW</strong></div>' +
    '<div><span class="muted">Nominal energy</span><strong>' + num(n.kwh_month) + ' kWh/mo</strong></div>' +
    '<div><span class="muted">Estimated loading</span><strong>' + (n.loading_pct == null ? "—" : num(n.loading_pct,1) + "%") + '</strong></div></div>' +
    (n.type !== "solar" ? '<div class="inline-controls"><label class="field">Load multiplier from original' +
      '<input id="node-factor" type="number" min="0.25" max="2" step="0.05" value="' +
      (state.preview && state.preview.node === n.id ? state.preview.factor : 1) + '"></label>' +
      '<button class="action-button" id="apply-node">Preview load</button><button class="action-button ghost" id="reset-node">Reset</button></div>' : "") +
    (state.preview ? '<p class="muted" style="margin:10px 0 0">Preview active for ' + esc(state.preview.node) +
      ' · ' + num(state.preview.factor,2) + '× original load</p>' : "");
}
async function previewCircuit(reset) {
  const field = $("#node-factor");
  if (!reset && (!field || !field.reportValidity())) return;
  const preview = reset ? null : {node:state.selected, factor:Number(field.value)};
  try {
    const data = await api("/api/circuit", preview || {});
    state.circuit = data; state.preview = preview;
    if (state.page === "circuit") renderCircuit();
  } catch (e) { notice(e.message); }
}
function renderScenario() {
  const kind = state.kind;
  const options = [["demand","Demand reduction"],["pf","Power factor correction"],["solar","Solar expansion"],
    ["shift","Load shifting"],["existing","Existing solar performance"],["self","Solar self-consumption"]];
  const limits = {demand:[0,50,1,"Demand reduction","%"],pf:[.92,1,.01,"Target power factor",""],
    solar:[1,100,1,"Additional capacity"," kWp"],shift:[0,3000,100,"Flexible load"," kWh/mo"]};
  const range = limits[kind];
  const solarInputs = ["shift","existing","self"].includes(kind);
  const costLabel = kind === "solar" ? "Cost per kWp (₹)" : kind === "pf" ? "Cost per kVAr (₹)" : "Capital cost (₹)";
  $("#view").innerHTML = '<div class="scenario-layout"><article class="card"><h2>Scenario inputs</h2>' +
    '<p class="card-sub">Adjust an assumption to project the impact.</p><label class="field" style="margin-top:15px">Scenario' +
    '<select id="scenario-kind">' + options.map(([v,l]) => '<option value="' + v + '"' +
      (snapshot && ["shift","existing","self"].includes(v) ? " disabled" : "") + (kind === v ? " selected" : "") +
      '>' + l + '</option>').join("") + '</select></label>' +
    (range ? '<label class="field" style="margin-top:16px"><span>' + range[3] +
      ' · <strong id="range-value">' + (kind === "pf" ? num(state.value,2) : num(state.value)) + range[4] + '</strong></span>' +
      '<input class="range" id="scenario-range" type="range" min="' + range[0] + '" max="' + range[1] +
      '" step="' + range[2] + '" value="' + state.value + '" data-unit="' + range[4] + '"></label>' +
      '<div class="range-label"><span>' + range[0] + range[4] + '</span><span>' + range[1] + range[4] + '</span></div>' : "") +
    (!["existing","self"].includes(kind) ? '<label class="field" style="margin-top:15px">' + costLabel +
      '<input type="number" id="scenario-cost" min="0" value="' + state.cost + '"></label>' : "") +
    (solarInputs ? '<div class="input-grid"><label class="field">Annual generation (kWh)' +
      '<input type="number" id="generation" min="0" value="' + state.generation + '"></label>' +
      '<label class="field">Annual export (kWh)<input type="number" id="exports" min="0" value="' + state.exports + '"></label></div>' +
      '<p class="muted" style="margin-top:8px">User estimates, distributed evenly by month. BDG2 has no separate solar readings here.</p>' : "") +
    (kind === "solar" ? '<div class="inline-controls"><button class="action-button ghost" id="sensitivity">Run sensitivity</button></div>' : "") +
    (snapshot ? '<p class="muted" style="margin-top:12px">Run the Python workspace for solar checks and load shifting.</p>' : "") + '</article>' +
    '<article class="card"><h2>Projected impact</h2><p class="card-sub">Modelled against the selected building’s example bills</p>' +
    '<div id="scenario-output" class="loading">Calculating projection…</div></article></div><div id="sensitivity-output"></div>' +
    tip("Projection assumptions", "The tariff, power factor and circuit are illustrative. Solar uses an offline clear-sky weather estimate. Savings exclude installation costs. Solar checks require separate generation estimates.");
  updateScenario();
}
async function updateScenario() {
  const token = ++state.scenarioRequest;
  if (["existing","self"].includes(state.kind) && !state.generation) {
    const out = $("#scenario-output");
    if (out) { out.className = "muted"; out.textContent = "Enter an annual solar generation estimate to calculate this scenario."; }
    return;
  }
  try {
    const d = await api("/api/scenario", {kind:state.kind,value:state.value,cost:state.cost,
      generation:state.generation,exports:state.exports});
    const out = $("#scenario-output");
    if (!out || token !== state.scenarioRequest || state.page !== "scenarios") return;
    out.className = "";
    out.innerHTML = '<div class="scenario-result"><span class="metric-label">ESTIMATED ANNUAL SAVING</span><strong>' +
      money(d.annual_saving) + '</strong><span class="muted">Example tariff · INR / year</span></div>' +
      '<div class="health-line"><span>Projected peak demand</span><strong>' + num(d.peak_kva,1) + ' kVA</strong></div>' +
      '<div class="health-line"><span>Estimated avoided energy emissions</span><strong>' + num(d.co2_saved_kg,1) + ' kg / yr</strong></div>' +
      '<div class="health-line"><span>Capital cost</span><strong>' + (d.cost == null ? "—" : money(d.cost)) + '</strong></div>' +
      '<div class="health-line"><span>Simple payback</span><strong>' + (d.payback == null ? "—" : num(d.payback,1) + " years") + '</strong></div>' +
      (state.kind === "self" ? '<p class="muted">Self-consumption estimate · ' + num(d.assumptions.self_consumption_pct,1) + '%</p>' :
        '<p class="muted" style="margin:12px 0 0">All values are projections using the displayed assumptions.</p>');
  } catch (e) {
    if ($("#scenario-output") && token === state.scenarioRequest) $("#scenario-output").textContent = e.message;
  }
}
async function runSensitivity() {
  const out = $("#sensitivity-output");
  if (!out) return;
  out.innerHTML = '<div class="loading">Calculating tariff sensitivity…</div>';
  try {
    const rows = await api("/api/sensitivity", {size:state.value,cost:state.cost});
    out.innerHTML = '<article class="card" style="margin-top:15px"><h2>Solar sensitivity</h2>' +
      '<p class="card-sub">Clear-sky projections at −10%, base and +10% tariff levels.</p><div class="table-wrap"><table>' +
      '<thead><tr><th>Tariff</th><th>Capacity</th><th>Annual saving</th><th>Payback</th></tr></thead><tbody>' +
      rows.map(r => '<tr><td>' + num(r.tariff_factor*100) + '%</td><td>' + num(r.size,1) +
        ' kWp</td><td>' + money(r.saving) + '</td><td>' + (r.payback == null ? "—" : num(r.payback,1)+" yr") +
        '</td></tr>').join("") + '</tbody></table></div></article>';
  } catch (e) { out.textContent = e.message; }
}
async function renderBenchmark() {
  const view = $("#view");
  view.innerHTML = '<div class="loading">Running the train / test benchmark…</div>';
  try {
    if (!state.benchmark) state.benchmark = await api("/api/benchmark");
    if (state.page !== "benchmark") return;
    const d = state.benchmark;
    const rows = d.rows.map(r => '<tr><td>' + esc(r.id) + '</td><td><span class="tag ' + (r.split === "test" ? "test" : "") +
      '">' + esc(r.split.toUpperCase()) + '</span></td><td>' + esc(r.usage) + '</td><td>' + num(r.nmbe,2) +
      '%</td><td>' + num(r.cv_rmse,2) + '%</td><td>' + num(r.r2,3) + '</td><td><span class="tag ' +
      (r.passes ? "" : "fail") + '">' + (r.passes ? "Within limits" : "Outside limits") + '</span></td></tr>').join("");
    view.innerHTML = '<div class="controls">' + modeSelect() + '</div><div class="metrics">' +
      metric("Training buildings", num(d.train.count), "", "Used to fit shared factors", "database") +
      metric("Held-out buildings", num(d.test.count), "", "Evaluated with shared factors", "target") +
      metric("Test mean CV(RMSE)", num(d.test.cv_rmse,1), "%", "Mean across test buildings", "gauge") +
      '</div><article class="card"><h2>Building evaluation</h2><p class="card-sub">The test split includes other building uses. Monthly limits are evaluated per building.</p>' +
      '<div class="table-wrap"><table><thead><tr><th>Building</th><th>Split</th><th>Use</th><th>NMBE</th><th>CV(RMSE)</th><th>R²</th><th>Limits</th></tr></thead><tbody>' +
      rows + '</tbody></table></div></article>' +
      tip("How to read this benchmark", "Shared scale factors are fitted using training buildings and applied to the separate test buildings. The split data differs from the overview dataset, and the test set includes non-education uses.");
  } catch (e) { if (state.page === "benchmark") view.innerHTML = '<div class="notice">' + esc(e.message) + '</div>'; }
}
async function loadData() {
  const token = ++state.request;
  notice();
  $("#view").innerHTML = '<div class="loading">Loading building model…</div>';
  try {
    const d = await api("/api/overview");
    if (token !== state.request) return;
    state.data = d;
    render();
  } catch (e) {
    if (token !== state.request) return;
    $("#view").innerHTML = "";
    notice(e.message);
  }
}
function navigate(page) {
  if (!pages[page]) page = "overview";
  state.page = page;
  $(".building-banner").hidden = ["circuit","benchmark"].includes(page);
  const [crumb,title,description] = pages[page];
  $("#crumb-page").textContent = crumb;
  $("#page-title").textContent = title;
  $("#page-description").textContent = description;
  document.querySelectorAll(".nav-item").forEach(b => {
    b.classList.toggle("active", b.dataset.page === page);
    if (b.dataset.page === page) b.setAttribute("aria-current","page"); else b.removeAttribute("aria-current");
  });
  $("#sidebar").classList.remove("open");
  $("#menu-button").setAttribute("aria-expanded","false");
  if (state.data) render();
}
document.addEventListener("click", e => {
  const circuitView = e.target.closest("[data-circuit-view]");
  if (circuitView) {
    state.circuitView = circuitView.dataset.circuitView; renderCircuit(); return;
  }
  if (e.target.closest("#circuit-zoom")) {
    state.circuitZoom = !state.circuitZoom; renderCircuit(); return;
  }
  if (snapshot && e.target.closest("#export")) {
    e.preventDefault();
    const rows = [["Month","Measured kWh","Modelled kWh","Peak kVA (assumed PF)","Example bill INR"],
      ...state.data.months.map(m => [m.month,m.measured,m.modelled,m.peak_kva,m.bill])];
    const url = URL.createObjectURL(new Blob([rows.map(r => r.join(",")).join("\n")],{type:"text/csv"}));
    const a = document.createElement("a"); a.href = url; a.download = "urbansynq-monthly.csv"; a.click();
    URL.revokeObjectURL(url); return;
  }
  if (snapshot && e.target.closest("#report")) {
    e.preventDefault();
    const d = state.data, report = document.createElement("section");
    report.id = "print-report";
    report.innerHTML = '<h1>UrbanSynq energy report</h1><h2>' + esc(d.building.id) + '</h2>' +
      '<p>BDG2 measured energy · Annual ' + num(d.annual_kwh) + ' kWh</p>' +
      '<p>Monthly calibration · NMBE ' + num(d.nmbe,2) + '% · CV(RMSE) ' + num(d.cv_rmse,2) + '%</p>' +
      '<table><thead><tr><th>Month</th><th>Measured kWh</th><th>Modelled kWh</th></tr></thead><tbody>' +
      d.months.map(m => '<tr><td>' + esc(m.month) + '</td><td>' + num(m.measured) + '</td><td>' + num(m.modelled) + '</td></tr>').join("") +
      '</tbody></table><p>Inventory, seasonal shapes, power factor and tariff are assumed. Calibration uses the same months shown.</p>';
    document.body.appendChild(report); window.print(); report.remove(); return;
  }
  if (e.target.closest("#sensitivity")) { runSensitivity(); return; }
  if (e.target.closest("#apply-node")) { previewCircuit(false); return; }
  if (e.target.closest("#reset-node")) { previewCircuit(true); return; }
  const nav = e.target.closest("[data-page]");
  if (nav) { location.hash = nav.dataset.page; return; }
  const chart = e.target.closest("[data-chart]");
  if (chart) { state.chart = chart.dataset.chart; render(); return; }
  const node = e.target.closest("[data-node]");
  if (node && state.circuit) {
    state.selected = node.dataset.node;
    document.querySelectorAll(".circuit-node").forEach(n => n.classList.toggle("selected",n.dataset.node === state.selected));
    showNode(state.circuit.nodes.find(n => n.id === state.selected));
  }
});
document.addEventListener("keydown", e => {
  if ((e.key === "Enter" || e.key === " ") && e.target.closest(".circuit-node")) {
    e.preventDefault(); e.target.closest(".circuit-node").dispatchEvent(new MouseEvent("click",{bubbles:true}));
  }
  if (e.key === "Escape") {
    $("#sidebar").classList.remove("open"); $("#menu-button").setAttribute("aria-expanded","false");
  }
});
document.addEventListener("change", e => {
  if (e.target.id === "building") { state.building = e.target.value; loadData(); }
  if (e.target.id === "mode") {
    state.mode = e.target.value; state.benchmark = null; loadData();
  }
  if (e.target.id === "chart-month") { state.month = Number(e.target.value); drawChart(); }
  if (e.target.id === "scenario-kind") {
    state.kind = e.target.value;
    const defaults = {demand:[10,50000],pf:[.98,1200],solar:[15,45000],shift:[500,0],existing:[0,0],self:[0,0]};
    [state.value,state.cost] = defaults[state.kind]; renderScenario();
  }
});
let timer;
document.addEventListener("input", e => {
  if (e.target.id === "scenario-range") {
    state.value = Number(e.target.value);
    $("#range-value").textContent = (state.kind === "pf" ? num(state.value,2) : num(state.value)) + e.target.dataset.unit;
  } else if (["scenario-cost","generation","exports"].includes(e.target.id)) {
    if (!e.target.reportValidity()) return;
    const key = e.target.id === "scenario-cost" ? "cost" : e.target.id;
    state[key] = Number(e.target.value);
  } else return;
  if ($("#sensitivity-output")) $("#sensitivity-output").innerHTML = "";
  clearTimeout(timer); timer = setTimeout(updateScenario, 160);
});
$("#menu-button").addEventListener("click", () => {
  const open = $("#sidebar").classList.toggle("open");
  $("#menu-button").setAttribute("aria-expanded",String(open));
});
window.addEventListener("hashchange", () => navigate(location.hash.slice(1)));
window.addEventListener("message", e => {
  const frame = $("#twin-frame");
  if (!frame || e.source !== frame.contentWindow || !e.data) return;
  if (e.data.type === "urbansynq-twin-size" && Number.isFinite(e.data.height)) {
    frame.style.height = Math.max(420, Math.min(1600, e.data.height + 2)) + "px";
  }
  if (e.data.type === "urbansynq-twin-unavailable") {
    state.circuitView = "2d"; renderCircuit();
    notice("WebGL is unavailable in this browser. The 2D circuit view is open.");
  }
});
async function start() {
  try {
    if (snapshot) {
      document.querySelector(".live-pill").innerHTML = "<i></i> BDG2 snapshot";
      document.querySelector(".source-status").innerHTML = "<i></i> Offline snapshot";
      $("#report").setAttribute("aria-label","Print or save PDF report");
    }
    const list = await api("/api/buildings");
    if (!list.length) throw new Error("No BDG2 buildings are available.");
    $("#building").innerHTML = list.map(b => '<option value="' + esc(b.id) + '">' + esc(b.name) + ' · ' + esc(b.site) + '</option>').join("");
    state.building = list[0].id;
    navigate(location.hash.slice(1));
    await loadData();
  } catch (e) { notice(e.message); }
}
start();
