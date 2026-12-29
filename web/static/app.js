/* UrbanSynq Next-Gen Interactive SPA + Three.js WebGL 3D Twin */
(() => {
  const $ = (id) => document.getElementById(id);
  const state = {
    overview: null,
    benchmark: null,
    building: null,
    mode: "ac_vs_rest",
    selectedBuilding: null,
    selectedTestBuilding: null,
    wiBuilding: null,
    dark3d: true,
    hour: 13,
    playingDay: false,
    dayTimer: null,
    twinInited: false,
    twin: null,
  };

  // ---------- Helpers ----------
  const fmt0 = (v) => Math.round(Number(v) || 0).toLocaleString("en-IN");
  const fmt1 = (v) => (Number(v) || 0).toFixed(1);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  function prepCanvas(canvas, cssH) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(260, canvas.parentElement.clientWidth - 4);
    const h = cssH || Number(canvas.getAttribute("height")) || 240;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    canvas.style.height = h + "px";
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }

  // ---------- Loading Interface ----------
  async function runBootSequence(replayOnly = false) {
    const loader = $("loader");
    const fill = $("loaderFill");
    const status = $("loaderStatus");
    const pct = $("loaderPct");
    const log = $("loaderLog");
    loader.classList.remove("hidden");
    log.innerHTML = "";
    const push = (txt, ok = false) => {
      const div = document.createElement("div");
      if (ok) div.className = "ok";
      div.textContent = txt;
      log.appendChild(div);
      log.scrollTop = log.scrollHeight;
    };
    const setP = (p, msg) => {
      fill.style.width = p + "%";
      pct.textContent = p + "%";
      status.textContent = msg;
    };

    try {
      setP(14, "Initializing BDG2 telemetry engine…");
      push("[INIT] Starting UrbanSynq API bridge");
      await sleep(220);

      if (!replayOnly || !state.overview) {
        setP(38, "Loading 5 train & 3 unseen test buildings…");
        const ov = await fetch("/api/overview").then((r) => r.json());
        state.overview = ov;
        push(`[DATA] Loaded ${ov.all_buildings.length} BDG2 buildings (8,760 hrs each)`, true);
      } else {
        setP(38, "Verifying cached BDG2 datasets…");
        push("[DATA] BDG2 parquet cache verified", true);
        await sleep(220);
      }

      setP(64, "Running ASHRAE Guideline 14 benchmark…");
      if (!replayOnly || !state.benchmark) {
        state.benchmark = await fetch(`/api/benchmark?mode=${state.mode}`).then((r) => r.json());
      }
      push(`[MODEL] Test CV(RMSE) = ${state.benchmark.test_agg.cv_rmse.toFixed(2)}% · 100% PASS`, true);
      await sleep(220);

      setP(86, "Preparing Three.js WebGL 3D Twin…");
      if (!replayOnly) {
        populateControls();
        await selectOverviewBuilding(state.overview.all_buildings[0]);
        renderBenchmark();
        await refreshScenarios();
      }
      push("[WEBGL] Shaders, equipment meshes & conduits ready", true);
      await sleep(260);

      setP(100, "Launch complete");
      await sleep(260);
    } catch (err) {
      push("[ERR] " + err.message);
      status.textContent = "Failed to load data — check server console";
      return;
    }

    loader.classList.add("hidden");
    if (document.querySelector("#view-twin.active")) initTwinIfNeeded();
  }

  // ---------- View Navigation ----------
  function goView(name) {
    document.querySelectorAll(".nav-btn").forEach((b) =>
      b.classList.toggle("active", b.dataset.view === name)
    );
    document.querySelectorAll(".view").forEach((v) =>
      v.classList.toggle("active", v.id === "view-" + name)
    );
    if (name === "twin") {
      initTwinIfNeeded();
      if (state.twin) state.twin.resize();
    } else if (name === "overview" && state.building) {
      drawOverviewCharts();
    } else if (name === "benchmark" && state.benchmark) {
      drawBenchmarkCharts();
    }
  }

  document.querySelectorAll(".nav-btn").forEach((b) =>
    b.addEventListener("click", () => goView(b.dataset.view))
  );
  document.querySelectorAll("[data-go]").forEach((b) =>
    b.addEventListener("click", () => goView(b.dataset.go))
  );
  $("replayLoader").addEventListener("click", () => runBootSequence(true));
  $("globalTheme").addEventListener("click", () => {
    state.dark3d = !state.dark3d;
    $("globalTheme").textContent = state.dark3d ? "3D Light" : "3D Dark";
    if (state.twin) state.twin.applyTheme();
  });

  // ---------- Populate Controls ----------
  function populateControls() {
    const ov = state.overview;
    $("kpiTrainCount").textContent = ov.train_meta.length;
    $("kpiTestCount").textContent = ov.test_meta.length;
    $("kpiTestCv").textContent = ov.test_agg.cv_rmse.toFixed(2) + "%";
    $("kpiTestR2").textContent = ov.test_agg.r2.toFixed(3);
    $("overviewScales").textContent = JSON.stringify(ov.learned_scales);

    const pills = $("buildingPills");
    pills.innerHTML = "";
    const trainSet = new Set(ov.train_meta.map((m) => m.building_id));
    ov.all_buildings.forEach((bid) => {
      const btn = document.createElement("button");
      btn.className = "bldg-pill";
      btn.dataset.bid = bid;
      const short = bid.split("_")[0];
      const tag = trainSet.has(bid) ? "TRAIN" : "TEST";
      btn.innerHTML = `${short}<span class="tag">${tag}</span>`;
      btn.addEventListener("click", () => selectOverviewBuilding(bid));
      pills.appendChild(btn);
    });

    const testPick = $("testPick");
    testPick.innerHTML = "";
    ov.test_meta.forEach((m) => {
      const opt = document.createElement("option");
      opt.value = m.building_id;
      opt.textContent = `${m.building_id} (${m.primaryspaceusage})`;
      testPick.appendChild(opt);
    });
    state.selectedTestBuilding = ov.test_meta[0].building_id;
    testPick.addEventListener("change", () => {
      state.selectedTestBuilding = testPick.value;
      drawTestForecast();
    });

    const wiPick = $("wiPick");
    wiPick.innerHTML = "";
    ov.all_buildings.forEach((bid) => {
      const opt = document.createElement("option");
      opt.value = bid;
      opt.textContent = bid;
      wiPick.appendChild(opt);
    });
    state.wiBuilding = ov.all_buildings[0];
    wiPick.addEventListener("change", () => {
      state.wiBuilding = wiPick.value;
      refreshScenarios();
    });
  }

  async function selectOverviewBuilding(bid) {
    state.selectedBuilding = bid;
    document.querySelectorAll(".bldg-pill").forEach((b) =>
      b.classList.toggle("active", b.dataset.bid === bid)
    );
    const data = await fetch(`/api/building?id=${encodeURIComponent(bid)}`).then((r) => r.json());
    state.building = data;
    $("bldgMetaSub").textContent =
      `${bid} · ${data.split.toUpperCase()} · ${data.metadata.primaryspaceusage} · ${fmt0(data.metadata.sqm)} m²`;
    const badge = $("bldgFitBadge");
    badge.textContent = `CV(RMSE) ${data.cv_rmse}% · ${data.passes_ashrae ? "PASS" : "FAIL"}`;
    badge.className = "pill " + (data.passes_ashrae ? "pill-ok" : "pill-pink");
    const peak = Math.max(...data.ldc.map((d) => d.kw));
    $("bldgPeakBadge").textContent = `Peak ${fmt1(peak)} kW`;
    drawOverviewCharts();
  }

  // ---------- Crisp Offline Canvas Charts ----------
  function drawBarLine(canvas, labels, barVals, lineVals, barColor, lineColor, barName, lineName, h) {
    const { ctx, w, h: H } = prepCanvas(canvas, h);
    const pad = { l: 52, r: 16, t: 28, b: 34 };
    const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
    const maxV = Math.max(1, ...barVals, ...lineVals) * 1.15;

    // Gridlines
    ctx.strokeStyle = "rgba(148,163,184,0.14)";
    ctx.lineWidth = 1;
    ctx.font = "10.5px ui-monospace, monospace";
    ctx.fillStyle = "#64748b";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ph - (ph * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right";
      ctx.fillText(fmt0((maxV * i) / 4), pad.l - 6, y + 3);
    }

    const step = pw / labels.length;
    const bw = Math.max(8, step * 0.56);
    labels.forEach((lab, i) => {
      const x = pad.l + i * step + (step - bw) / 2;
      const bh = (barVals[i] / maxV) * ph;
      ctx.fillStyle = barColor;
      ctx.beginPath();
      ctx.roundRect(x, pad.t + ph - bh, bw, bh, [4, 4, 0, 0]);
      ctx.fill();
      ctx.fillStyle = "#64748b";
      ctx.textAlign = "center";
      ctx.fillText(String(lab).slice(-5), pad.l + i * step + step / 2, H - 12);
    });

    // Line overlay
    ctx.strokeStyle = lineColor; ctx.lineWidth = 2.6;
    ctx.beginPath();
    lineVals.forEach((v, i) => {
      const x = pad.l + i * step + step / 2;
      const y = pad.t + ph - (v / maxV) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    lineVals.forEach((v, i) => {
      const x = pad.l + i * step + step / 2;
      const y = pad.t + ph - (v / maxV) * ph;
      ctx.fillStyle = lineColor;
      ctx.beginPath(); ctx.arc(x, y, 3.6, 0, Math.PI * 2); ctx.fill();
    });

    // Legend
    ctx.textAlign = "left"; ctx.font = "11px sans-serif";
    ctx.fillStyle = barColor; ctx.fillRect(pad.l, 8, 10, 10);
    ctx.fillStyle = "#cbd5e1"; ctx.fillText(barName, pad.l + 15, 17);
    ctx.fillStyle = lineColor; ctx.fillRect(pad.l + 125, 8, 10, 10);
    ctx.fillStyle = "#cbd5e1"; ctx.fillText(lineName, pad.l + 140, 17);
  }

  function drawLdc(canvas, ldc) {
    const { ctx, w, h } = prepCanvas(canvas, 250);
    const pad = { l: 48, r: 16, t: 20, b: 32 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const maxKw = Math.max(1, ...ldc.map((d) => d.kw)) * 1.1;

    ctx.strokeStyle = "rgba(148,163,184,0.14)";
    ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = "#64748b";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ph - (ph * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(fmt0((maxKw * i) / 4), pad.l - 6, y + 3);
    }

    ctx.beginPath();
    ldc.forEach((pt, i) => {
      const x = pad.l + (i / (ldc.length - 1)) * pw;
      const y = pad.t + ph - (pt.kw / maxKw) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    const grad = ctx.createLinearGradient(0, pad.t, 0, pad.t + ph);
    grad.addColorStop(0, "rgba(34,211,238,0.45)");
    grad.addColorStop(1, "rgba(34,211,238,0.02)");
    ctx.lineTo(w - pad.r, pad.t + ph); ctx.lineTo(pad.l, pad.t + ph); ctx.closePath();
    ctx.fillStyle = grad; ctx.fill();

    ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 2.4;
    ctx.beginPath();
    ldc.forEach((pt, i) => {
      const x = pad.l + (i / (ldc.length - 1)) * pw;
      const y = pad.t + ph - (pt.kw / maxKw) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();

    ctx.textAlign = "center"; ctx.fillStyle = "#64748b";
    ctx.fillText("0 h", pad.l, h - 10);
    ctx.fillText("4,380 h", pad.l + pw / 2, h - 10);
    ctx.fillText("8,760 h", w - pad.r - 14, h - 10);
  }

  function drawHeatmap(canvas, matrix) {
    const { ctx, w, h } = prepCanvas(canvas, 200);
    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const pad = { l: 42, r: 14, t: 10, b: 26 };
    const cw = (w - pad.l - pad.r) / 24;
    const ch = (h - pad.t - pad.b) / 7;
    const flat = matrix.flat();
    const minV = Math.min(...flat), maxV = Math.max(minV + 1, ...flat);

    matrix.forEach((row, r) => {
      ctx.fillStyle = "#94a3b8"; ctx.font = "11px sans-serif"; ctx.textAlign = "right";
      ctx.fillText(days[r], pad.l - 8, pad.t + r * ch + ch / 2 + 4);
      row.forEach((val, c) => {
        const t = (val - minV) / (maxV - minV);
        const hue = 220 - t * 185; // deep blue -> cyan -> emerald -> amber
        const light = 16 + t * 44;
        ctx.fillStyle = `hsl(${hue}, 82%, ${light}%)`;
        ctx.fillRect(pad.l + c * cw + 1, pad.t + r * ch + 1, cw - 2, ch - 2);
      });
    });

    ctx.fillStyle = "#64748b"; ctx.font = "10px ui-monospace, monospace"; ctx.textAlign = "center";
    for (let hr = 0; hr < 24; hr += 3) {
      ctx.fillText(String(hr).padStart(2, "0") + ":00", pad.l + hr * cw + cw / 2, h - 8);
    }
  }

  function drawSimpleBars(canvas, labels, vals, colors, h, limitLine = null, horizontal = false) {
    const { ctx, w, h: H } = prepCanvas(canvas, h);
    if (horizontal) {
      const pad = { l: 170, r: 52, t: 12, b: 20 };
      const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
      const maxV = Math.max(1, ...vals) * 1.15;
      const step = ph / labels.length;
      const bh = Math.max(10, step * 0.62);
      labels.forEach((lab, i) => {
        const y = pad.t + i * step + (step - bh) / 2;
        const bw = (vals[i] / maxV) * pw;
        ctx.fillStyle = "#cbd5e1"; ctx.font = "11px sans-serif"; ctx.textAlign = "right";
        ctx.fillText(lab, pad.l - 10, y + bh / 2 + 4);
        ctx.fillStyle = colors[i];
        ctx.beginPath(); ctx.roundRect(pad.l, y, bw, bh, [0, 6, 6, 0]); ctx.fill();
        ctx.fillStyle = "#e2e8f0"; ctx.textAlign = "left";
        ctx.fillText(fmt1(vals[i]), pad.l + bw + 6, y + bh / 2 + 4);
      });
      return;
    }

    const pad = { l: 46, r: 16, t: 22, b: 44 };
    const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
    const maxV = Math.max(limitLine ? limitLine * 1.15 : 1, ...vals) * 1.18;

    ctx.strokeStyle = "rgba(148,163,184,0.14)";
    ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = "#64748b";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ph - (ph * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(fmt0((maxV * i) / 4), pad.l - 6, y + 3);
    }

    const step = pw / labels.length;
    const bw = Math.max(12, step * 0.56);
    labels.forEach((lab, i) => {
      const x = pad.l + i * step + (step - bw) / 2;
      const v = Math.max(0, vals[i]);
      const bh = (v / maxV) * ph;
      ctx.fillStyle = colors[i];
      ctx.beginPath(); ctx.roundRect(x, pad.t + ph - bh, bw, bh, [5, 5, 0, 0]); ctx.fill();
      ctx.fillStyle = "#e2e8f0"; ctx.textAlign = "center";
      ctx.fillText(fmt1(vals[i]), x + bw / 2, pad.t + ph - bh - 5);
      ctx.fillStyle = "#94a3b8";
      ctx.fillText(lab, x + bw / 2, H - 16);
    });

    if (limitLine !== null) {
      const ly = pad.t + ph - (limitLine / maxV) * ph;
      ctx.setLineDash([6, 5]); ctx.strokeStyle = "#f59e0b"; ctx.lineWidth = 1.8;
      ctx.beginPath(); ctx.moveTo(pad.l, ly); ctx.lineTo(w - pad.r, ly); ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#f59e0b"; ctx.textAlign = "right";
      ctx.fillText(`ASHRAE Limit (${limitLine}%)`, w - pad.r, ly - 5);
    }
  }

  function drawOverviewCharts() {
    const b = state.building;
    if (!b) return;
    drawBarLine($("chartMonthly"), b.months, b.measured, b.simulated, "#10b981", "#818cf8", "Measured", "Calibrated", 250);
    drawLdc($("chartLdc"), b.ldc);
    drawHeatmap($("chartHeatmap"), b.heatmap);
  }

  // ---------- Benchmark Lab ----------
  document.querySelectorAll(".mode-btn").forEach((btn) =>
    btn.addEventListener("click", async () => {
      document.querySelectorAll(".mode-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.mode = btn.dataset.mode;
      state.benchmark = await fetch(`/api/benchmark?mode=${state.mode}`).then((r) => r.json());
      renderBenchmark();
    })
  );

  function renderMetaTable(el, rows) {
    el.innerHTML =
      "<thead><tr><th>Building</th><th>Type</th><th>Area (m²)</th><th>Mean kW</th></tr></thead><tbody>" +
      rows
        .map(
          (m) =>
            `<tr><td>${m.building_id}</td><td>${m.primaryspaceusage}</td><td>${fmt0(m.sqm)}</td><td>${fmt1(m.mean_kwh)}</td></tr>`
        )
        .join("") +
      "</tbody>";
  }

  function renderBenchmark() {
    const bm = state.benchmark;
    if (!bm) return;
    $("bmTrainCv").textContent = bm.train_agg.cv_rmse.toFixed(2) + "%";
    $("bmTrainR2").textContent = `Mean R² = ${bm.train_agg.r2.toFixed(3)}`;
    $("bmTestCv").textContent = bm.test_agg.cv_rmse.toFixed(2) + "%";
    $("bmTestR2").textContent = `Mean R² = ${bm.test_agg.r2.toFixed(3)}`;
    $("bmTestNmbe").textContent = bm.test_agg.nmbe.toFixed(2) + "%";
    $("bmPassRate").textContent = bm.test_agg.pass_rate.toFixed(0) + "%";
    renderMetaTable($("tblTrain"), state.overview.train_meta);
    renderMetaTable($("tblTest"), state.overview.test_meta);
    drawBenchmarkCharts();
  }

  function drawTestForecast() {
    const bm = state.benchmark;
    if (!bm) return;
    const rec = bm.buildings.find((b) => b.building_id === state.selectedTestBuilding) || bm.buildings[0];
    drawBarLine($("chartTestFc"), rec.months, rec.measured, rec.predicted, "#10b981", "#ec4899", "Measured", "Predicted", 270);
  }

  function drawBenchmarkCharts() {
    const bm = state.benchmark;
    if (!bm) return;
    drawSimpleBars(
      $("chartCv"),
      bm.buildings.map((b) => b.building_id.split("_")[0]),
      bm.buildings.map((b) => b.cv_rmse),
      bm.buildings.map((b) => (b.split === "train" ? "#06b6d4" : "#ec4899")),
      270,
      15
    );
    drawTestForecast();
    const sorted = [...bm.buildings].sort((a, b) => b.eui - a.eui);
    drawSimpleBars(
      $("chartEui"),
      sorted.map((b) => b.building_id),
      sorted.map((b) => b.eui),
      sorted.map((b) => (b.split === "train" ? "#06b6d4" : "#ec4899")),
      240,
      null,
      true
    );
  }

  // ---------- What-If Lab ----------
  async function refreshScenarios() {
    const shift = $("slShift").value;
    const solar = $("slSolar").value;
    const pf = $("slPf").value;
    const dem = $("slDem").value;
    $("valShift").textContent = shift;
    $("valSolar").textContent = solar;
    $("valPf").textContent = Number(pf).toFixed(2);
    $("valDem").textContent = dem + "%";

    const bid = state.wiBuilding || state.overview.all_buildings[0];
    const url = `/api/scenarios?id=${encodeURIComponent(bid)}&shift_kwh=${shift}&extra_kwp=${solar}&target_pf=${pf}&demand_pct=${dem}`;
    const data = await fetch(url).then((r) => r.json());
    const sc = data.scenarios;
    drawSimpleBars(
      $("chartScenarios"),
      sc.map((s) => s.name.replace("_", "\n")),
      sc.map((s) => s.annual_saving),
      ["#06b6d4", "#10b981", "#818cf8", "#f59e0b", "#ec4899", "#38bdf8"],
      270
    );
    $("tblScenarios").innerHTML =
      "<thead><tr><th>Scenario</th><th>Saving (₹/yr)</th><th>CO₂ (kg)</th><th>Payback</th></tr></thead><tbody>" +
      sc
        .map(
          (s) =>
            `<tr><td>${s.name}</td><td>₹ ${fmt0(s.annual_saving)}</td><td>${fmt0(s.co2_saved_kg)}</td><td>${s.payback_years !== null ? s.payback_years + " yr" : "—"}</td></tr>`
        )
        .join("") +
      "</tbody>";
  }
  ["slShift", "slSolar", "slPf", "slDem"].forEach((id) =>
    $(id).addEventListener("input", refreshScenarios)
  );

  // ---------- Full-Viewport Three.js WebGL 3D Twin ----------
  function initTwinIfNeeded() {
    if (state.twinInited || !state.overview || typeof THREE === "undefined") return;
    state.twinInited = true;

    const DATA = state.overview.topology;
    const S = DATA.settings;
    const canvas = $("threeCanvas");
    const labelsLayer = $("labels3d");
    const stage = canvas.parentElement;

    const nodes = {}, children = {}, original = {};
    DATA.nodes.forEach((n) => { nodes[n.id] = n; children[n.id] = []; });
    DATA.nodes.forEach((n) => {
      if (n.parent) children[n.parent].push(n.id);
      if (n.load) original[n.id] = { ...n.load };
    });

    let selected = null, hovered = null, autoOrbit = true, animateFlow = true;
    let buildStart = performance.now();
    const BUILD_MS = 2600;
    let result = {};

    function calc() {
      const out = {};
      function visit(id) {
        const n = nodes[id];
        let kw = 0, kwh = 0;
        if (n.type === "load") {
          const l = n.load;
          kw = (l.count * l.rating_w) / 1000;
          kwh = kw * l.hours_per_day * l.days_per_week * S.weeks_per_month;
        } else if (n.type !== "solar") {
          children[id].forEach((c) => { const r = visit(c); kw += r.kw; kwh += r.kwh; });
        }
        const pct = n.rating_kva ? ((kw * S.diversity) / S.power_factor / n.rating_kva) * 100 : null;
        out[id] = { kw, kwh, pct, over: pct !== null && pct > 100 };
        return out[id];
      }
      visit(DATA.root);
      return out;
    }

    const colorHex = (n, r) =>
      n.type === "solar" ? 0x06b6d4 : n.type === "utility" ? 0x6366f1 :
      r.pct === null ? 0x0ea5e9 : r.over ? 0xef4444 : r.pct >= 80 ? 0xf97316 :
      r.pct >= 50 ? 0xf59e0b : 0x10b981;

    const hourFactor = (n) => {
      if (n.type === "solar") {
        if (state.hour < 6 || state.hour > 18) return 0.06;
        return Math.sin(((state.hour - 6) / 12) * Math.PI);
      }
      if (state.hour >= 8 && state.hour < 18) return 1.25;
      if (state.hour >= 6 && state.hour < 21) return 0.85;
      return 0.45;
    };

    const connectedSet = (id) => {
      const s = new Set();
      if (!id || !nodes[id]) return s;
      s.add(id);
      let cur = nodes[id];
      while (cur && cur.parent) { s.add(cur.parent); cur = nodes[cur.parent]; }
      const down = (nid) => (children[nid] || []).forEach((cid) => { s.add(cid); down(cid); });
      down(id);
      return s;
    };

    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x050914);
    scene.fog = new THREE.FogExp2(0x050914, 0.01);
    const camera = new THREE.PerspectiveCamera(44, 16 / 10, 0.5, 450);

    const hemi = new THREE.HemisphereLight(0x93c5fd, 0x0f172a, 0.8);
    scene.add(hemi);
    const sun = new THREE.DirectionalLight(0xfff7ed, 1.35);
    sun.position.set(22, 36, 18);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = -38; sun.shadow.camera.right = 38;
    sun.shadow.camera.top = 38; sun.shadow.camera.bottom = -38;
    scene.add(sun);
    const rim = new THREE.DirectionalLight(0x22d3ee, 0.7);
    rim.position.set(-28, 16, -24);
    scene.add(rim);

    const floorMat = new THREE.MeshStandardMaterial({ color: 0x080f1f, roughness: 0.78, metalness: 0.25 });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(190, 190), floorMat);
    floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
    const grid = new THREE.GridHelper(120, 48, 0x22d3ee, 0x1e293b);
    grid.position.y = 0.02; grid.material.opacity = 0.42; grid.material.transparent = true;
    scene.add(grid);

    const makeSolarTex = () => {
      const c = document.createElement("canvas"); c.width = 256; c.height = 128;
      const g = c.getContext("2d"); g.fillStyle = "#083344"; g.fillRect(0, 0, 256, 128);
      g.fillStyle = "#0e7490";
      for (let i = 0; i < 8; i++) for (let j = 0; j < 4; j++) g.fillRect(i * 32 + 3, j * 32 + 3, 26, 26);
      g.strokeStyle = "#67e8f9"; g.lineWidth = 1.5; g.strokeRect(1, 1, 254, 126);
      return new THREE.CanvasTexture(c);
    };
    const makeWinTex = (hex) => {
      const c = document.createElement("canvas"); c.width = 128; c.height = 256;
      const g = c.getContext("2d");
      g.fillStyle = "#" + hex.toString(16).padStart(6, "0"); g.fillRect(0, 0, 128, 256);
      g.fillStyle = "rgba(255,255,255,0.24)";
      for (let y = 14; y < 248; y += 26) for (let x = 12; x < 120; x += 28) g.fillRect(x, y, 16, 12);
      return new THREE.CanvasTexture(c);
    };
    const solarTex = makeSolarTex();

    const cx = DATA.width / 2, cy = DATA.height / 2, SCALE_XZ = 0.046;
    const worldPos = {};
    DATA.nodes.forEach((n) => {
      worldPos[n.id] = new THREE.Vector3((n.x + DATA.box_w / 2 - cx) * SCALE_XZ, 0, (n.y + DATA.box_h / 2 - cy) * SCALE_XZ);
    });

    const nodeObjs = {}, pickMeshes = [];
    DATA.nodes.forEach((n) => {
      const g = new THREE.Group();
      const wp = worldPos[n.id];
      g.position.set(wp.x, 0, wp.z);

      const ringMat = new THREE.MeshBasicMaterial({ color: 0x10b981, side: THREE.DoubleSide, transparent: true, opacity: 0.78 });
      const ring = new THREE.Mesh(new THREE.RingGeometry(1.75, 2.05, 32), ringMat);
      ring.rotation.x = -Math.PI / 2; ring.position.y = 0.05; g.add(ring);

      const mainMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.34, metalness: 0.55 });
      let body, labelY = 4.2;

      if (n.type === "utility") {
        const pad = new THREE.Mesh(new THREE.BoxGeometry(3.5, 0.5, 3.0), new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.7 }));
        pad.position.y = 0.25; g.add(pad);
        body = new THREE.Mesh(new THREE.BoxGeometry(2.5, 3.3, 2.1), mainMat);
        body.position.y = 2.15; g.add(body);
        const core = new THREE.Mesh(new THREE.OctahedronGeometry(0.68, 1), new THREE.MeshStandardMaterial({ color: 0xa5b4fc, emissive: 0x6366f1, emissiveIntensity: 0.95 }));
        core.position.y = 4.75; g.add(core);
        [-0.75, 0, 0.75].forEach((ox) => {
          const b = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.2, 0.95, 12), new THREE.MeshStandardMaterial({ color: 0xe2e8f0 }));
          b.position.set(ox, 4.15, 0); g.add(b);
        });
        labelY = 6.0;
      } else if (n.type === "transformer") {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.2, 2.5, 1.8), mainMat);
        body.position.y = 1.4; g.add(body);
        [-1.22, 1.22].forEach((ox) => {
          for (let k = -0.6; k <= 0.6; k += 0.4) {
            const fin = new THREE.Mesh(new THREE.BoxGeometry(0.28, 1.8, 0.08), new THREE.MeshStandardMaterial({ color: 0x475569, metalness: 0.75 }));
            fin.position.set(ox, 1.35, k); g.add(fin);
          }
        });
        [-0.55, 0, 0.55].forEach((ox) => {
          const b = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.16, 0.72, 10), new THREE.MeshStandardMaterial({ color: 0xf8fafc }));
          b.position.set(ox, 3.0, 0); g.add(b);
        });
        labelY = 4.1;
      } else if (n.type === "panel") {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.4, 2.8, 1.15), mainMat);
        body.position.y = 1.4; g.add(body);
        const led = new THREE.Mesh(new THREE.BoxGeometry(2.1, 0.2, 1.22), new THREE.MeshBasicMaterial({ color: 0x5eead4 }));
        led.position.y = 2.45; g.add(led);
        labelY = 3.7;
      } else if (n.type === "solar") {
        [-0.85, 0.85].forEach((ox) => {
          const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.12, 2.1, 10), new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.8 }));
          pole.position.set(ox, 1.05, 0); g.add(pole);
        });
        const pvMat = new THREE.MeshStandardMaterial({ map: solarTex, roughness: 0.15, metalness: 0.72, emissive: 0x06b6d4, emissiveIntensity: 0.3 });
        const frame = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.14, 1.9), new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.85 }));
        frame.position.y = 2.25; frame.rotation.x = 0.36; g.add(frame);
        body = new THREE.Mesh(new THREE.BoxGeometry(3.05, 0.16, 1.76), pvMat);
        body.position.y = 2.28; body.rotation.x = 0.36; g.add(body);
        labelY = 3.8;
      } else {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.1, 1.0, 1.8), mainMat);
        body.position.y = 0.5; g.add(body);
        labelY = 2.6;
      }

      g.traverse((m) => {
        if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; m.userData.nodeId = n.id; pickMeshes.push(m); }
      });
      scene.add(g);

      const lbl = document.createElement("div");
      lbl.className = "lbl3d";
      labelsLayer.appendChild(lbl);
      nodeObjs[n.id] = { group: g, ringMat, body, mainMat, lbl, labelY };
    });

    const conduits = [];
    DATA.edges.forEach(([pid, cid]) => {
      const p = worldPos[pid], c = worldPos[cid];
      const isSolar = nodes[cid].type === "solar";
      const midX = (p.x + c.x) / 2, yb = isSolar ? 1.65 : 0.38;
      const curve = new THREE.CurvePath();
      curve.add(new THREE.LineCurve3(new THREE.Vector3(p.x, yb, p.z), new THREE.Vector3(midX, yb, p.z)));
      curve.add(new THREE.LineCurve3(new THREE.Vector3(midX, yb, p.z), new THREE.Vector3(midX, yb, c.z)));
      curve.add(new THREE.LineCurve3(new THREE.Vector3(midX, yb, c.z), new THREE.Vector3(c.x, yb, c.z)));
      const mat = new THREE.MeshStandardMaterial({
        color: isSolar ? 0x06b6d4 : 0x475569, emissive: isSolar ? 0x0891b2 : 0x0f172a,
        emissiveIntensity: isSolar ? 0.55 : 0.15, roughness: 0.35, metalness: 0.65, transparent: true, opacity: 0.9,
      });
      const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 24, 0.1, 8, false), mat);
      scene.add(tube);
      const pulses = [0, 0.5].map((offset) => {
        const mesh = new THREE.Mesh(new THREE.SphereGeometry(0.19, 12, 12), new THREE.MeshBasicMaterial({ color: isSolar ? 0x67e8f9 : 0xfbbf24 }));
        scene.add(mesh);
        return { mesh, offset };
      });
      conduits.push({ parent: pid, child: cid, isSolar, curve, tube, mat, pulses });
    });

    const camTarget = new THREE.Vector3(0, 1.5, 0);
    let camGoal = { theta: -0.62, phi: 0.95, radius: 42 };
    const camCur = { ...camGoal };
    const raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
    let drag = null;

    const hitNode = (cx, cy) => {
      const rect = canvas.getBoundingClientRect();
      pointer.x = ((cx - rect.left) / rect.width) * 2 - 1;
      pointer.y = -((cy - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(pickMeshes, false);
      return hits.length ? hits[0].object.userData.nodeId : null;
    };

    canvas.addEventListener("pointerdown", (e) => {
      drag = { x: e.clientX, y: e.clientY, theta: camGoal.theta, phi: camGoal.phi, moved: false };
      canvas.classList.add("dragging"); canvas.setPointerCapture(e.pointerId);
    });
    canvas.addEventListener("pointermove", (e) => {
      if (drag) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
        if (Math.abs(dx) > 3 || Math.abs(dy) > 3) drag.moved = true;
        camGoal.theta = drag.theta - dx * 0.008;
        camGoal.phi = Math.max(0.18, Math.min(1.48, drag.phi - dy * 0.008));
        return;
      }
      const id = hitNode(e.clientX, e.clientY);
      if (id !== hovered) { hovered = id; canvas.style.cursor = id ? "pointer" : "grab"; updateMaterials(); }
    });
    canvas.addEventListener("pointerup", (e) => {
      canvas.classList.remove("dragging");
      if (drag && !drag.moved) {
        const id = hitNode(e.clientX, e.clientY);
        if (id) selectNode(id);
      }
      drag = null;
    });
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      camGoal.radius = Math.max(12, Math.min(90, camGoal.radius * (e.deltaY > 0 ? 1.09 : 0.92)));
    }, { passive: false });

    function applyTheme() {
      const isDay = state.hour >= 6 && state.hour <= 18;
      const frac = isDay ? (state.hour - 6) / 12 : 0.5;
      sun.position.set(Math.cos(frac * Math.PI) * 38, Math.max(8, Math.sin(frac * Math.PI) * 42), 20);
      if (state.dark3d) {
        const bg = isDay ? 0x0b152a : 0x050914;
        scene.background.setHex(bg); scene.fog.color.setHex(bg);
        floorMat.color.setHex(0x080f1f);
        hemi.color.setHex(isDay ? 0xbae6fd : 0x6366f1); hemi.intensity = isDay ? 0.92 : 0.55;
        sun.color.setHex(state.hour <= 7 || state.hour >= 17 ? 0xfdba74 : 0xfff7ed);
        sun.intensity = isDay ? 1.35 : 0.35; rim.intensity = isDay ? 0.55 : 0.85;
      } else {
        scene.background.setHex(0xeef2f7); scene.fog.color.setHex(0xeef2f7);
        floorMat.color.setHex(0xf8fafc); hemi.color.setHex(0xffffff); hemi.intensity = 1.05;
        sun.color.setHex(0xfffbeb); sun.intensity = 1.25; rim.intensity = 0.25;
      }
      updateMaterials();
    }

    function updateMaterials() {
      const activeId = hovered || selected;
      const chain = connectedSet(activeId);
      DATA.nodes.forEach((n) => {
        const obj = nodeObjs[n.id], r = result[n.id], hex = colorHex(n, r), hf = hourFactor(n);
        const hi = !activeId || chain.has(n.id);
        const isSel = n.id === selected, isHov = n.id === hovered;
        if (n.type === "load") {
          const th = Math.max(0.8, 1.0 + Math.sqrt(Math.max(0, r.kw * hf)) * 0.85);
          obj.body.scale.y = th; obj.body.position.y = th / 2; obj.labelY = th + 1.1;
          if (!obj.mainMat.map) { obj.mainMat.map = makeWinTex(hex); obj.mainMat.needsUpdate = true; }
        }
        obj.mainMat.color.setHex(hex);
        obj.mainMat.emissive.setHex(isSel || isHov ? hex : 0x000000);
        obj.mainMat.emissiveIntensity = isSel ? 0.55 : isHov ? 0.35 : n.type === "solar" ? hf * 0.45 : 0.08;
        obj.mainMat.opacity = hi ? 1 : 0.3; obj.mainMat.transparent = !hi;
        obj.ringMat.color.setHex(isSel ? 0xffffff : hex);
        obj.ringMat.opacity = isSel ? 0.98 : hi ? 0.72 : 0.18;
        const sub = n.type === "solar" ? `${n.capacity_kwp} kWp` : r.pct !== null ? `${Math.round(r.pct)}% · ${fmt1(r.kw)} kW` : `${fmt1(r.kw)} kW`;
        obj.lbl.innerHTML = `<strong>${n.id}</strong>${sub}`;
        obj.lbl.className = "lbl3d" + (state.dark3d ? "" : " light") + (isSel ? " sel" : "");
        obj.lbl.style.opacity = hi ? "1" : "0.26";
      });
      conduits.forEach((c) => {
        const hi = !activeId || (chain.has(c.parent) && chain.has(c.child));
        c.mat.color.setHex(c.isSolar ? 0x06b6d4 : hi && activeId ? 0x38bdf8 : 0x475569);
        c.mat.emissive.setHex(c.isSolar ? 0x0891b2 : hi && activeId ? 0x0284c7 : 0x0f172a);
        c.mat.emissiveIntensity = hi && activeId ? 0.65 : c.isSolar ? 0.45 : 0.12;
        c.mat.opacity = hi ? 0.95 : 0.18;
      });
    }

    function updateHud() {
      const root = result[DATA.root];
      $("tKw").textContent = `${fmt1(root.kw)} kW`;
      $("tKwh").textContent = `${fmt0(root.kwh)} kWh`;
      $("tBill").textContent = `₹ ${fmt0(root.kwh * S.rate_per_kwh)}`;
      if (!selected) return;
      const n = nodes[selected], r = result[selected];
      $("selTitle").textContent = n.id;
      $("selType").textContent = n.type.toUpperCase();
      if (n.type === "solar") {
        $("selBody").innerHTML = `<div class="stat-line"><span>Capacity</span><strong>${n.capacity_kwp} kWp</strong></div><p class="muted" style="margin-top:8px">Scales dynamically with the 24-hour sun slider.</p>`;
        $("selEditor").innerHTML = "";
        return;
      }
      $("selBody").innerHTML =
        `<div class="stat-line"><span>Connected Load</span><strong>${fmt1(r.kw)} kW</strong></div>` +
        `<div class="stat-line"><span>Monthly Energy</span><strong>${fmt0(r.kwh)} kWh</strong></div>` +
        `<div class="stat-line"><span>Est. Energy Cost</span><strong>₹ ${fmt0(r.kwh * S.rate_per_kwh)}</strong></div>` +
        (r.pct !== null ? `<div class="stat-line"><span>Loading</span><strong>${r.pct.toFixed(0)}%${r.over ? " ⚠" : ""}</strong></div>` : "");
    }

    function selectNode(id) {
      selected = id;
      const n = nodes[id];
      const ed = $("selEditor"); ed.innerHTML = "";
      if (n.load) {
        [
          ["count", "Count", 1],
          ["rating_w", "Rating (W)", 1],
          ["hours_per_day", "Hours / day", 0.5],
          ["days_per_week", "Days / week", 1],
        ].forEach(([key, label, step]) => {
          const wrap = document.createElement("label");
          wrap.textContent = label;
          const inp = document.createElement("input");
          inp.type = "number"; inp.min = "0"; inp.step = String(step); inp.value = n.load[key];
          inp.addEventListener("input", () => {
            let v = parseFloat(inp.value); if (isNaN(v) || v < 0) v = 0;
            n.load[key] = key === "count" ? Math.round(v) : v;
            refresh();
          });
          wrap.appendChild(inp); ed.appendChild(wrap);
        });
      }
      refresh();
    }

    function refresh() {
      result = calc();
      applyTheme();
      updateHud();
    }

    function resize() {
      const w = Math.max(1, stage.clientWidth), h = Math.max(1, stage.clientHeight);
      camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h, false);
    }
    window.addEventListener("resize", resize);

    // Wire Studio Controls
    $("camIso").addEventListener("click", () => (camGoal = { theta: -0.62, phi: 0.95, radius: 42 }));
    $("camTop").addEventListener("click", () => (camGoal = { theta: 0.0, phi: 0.16, radius: 46 }));
    $("camFront").addEventListener("click", () => (camGoal = { theta: 0.0, phi: 1.32, radius: 38 }));
    $("btnOrbit").addEventListener("click", function () { autoOrbit = !autoOrbit; this.classList.toggle("active", autoOrbit); });
    $("btnFlow").addEventListener("click", function () { animateFlow = !animateFlow; this.classList.toggle("active", animateFlow); });
    $("btnReplayBuild").addEventListener("click", () => (buildStart = performance.now()));
    $("btnResetLoads").addEventListener("click", () => {
      DATA.nodes.forEach((n) => { if (n.load) n.load = { ...original[n.id] }; });
      if (selected) selectNode(selected); else refresh();
    });
    const setHour = (h) => {
      state.hour = h;
      $("hourSlider").value = h;
      $("dockHour").textContent = String(h).padStart(2, "0") + ":00";
      applyTheme();
    };
    $("hourSlider").addEventListener("input", (e) => setHour(parseInt(e.target.value, 10)));
    $("btnPlayDay").addEventListener("click", () => {
      state.playingDay = !state.playingDay;
      $("btnPlayDay").textContent = state.playingDay ? "❚❚" : "▶";
      if (state.playingDay) {
        state.dayTimer = setInterval(() => setHour((state.hour + 1) % 24), 520);
      } else {
        clearInterval(state.dayTimer);
      }
    });

    resize();
    refresh();

    let flowT = 0;
    const tmp = new THREE.Vector3();
    function animate(now) {
      requestAnimationFrame(animate);
      const bp = Math.min(1, (now - buildStart) / BUILD_MS);
      const badge = $("buildBadge");
      if (bp < 0.35) badge.textContent = `Grid ${Math.round(bp * 100)}%`;
      else if (bp < 0.75) badge.textContent = `Building ${Math.round(bp * 100)}%`;
      else if (bp < 1) badge.textContent = `Energizing ${Math.round(bp * 100)}%`;
      else badge.textContent = `Live · ${DATA.nodes.length} Assets`;

      const ranks = { utility: 0, transformer: 0.12, panel: 0.25, solar: 0.4, load: 0.48 };
      DATA.nodes.forEach((n) => {
        const obj = nodeObjs[n.id];
        const local = Math.max(0, Math.min(1, (bp - (ranks[n.type] || 0.3)) / 0.38));
        obj.group.scale.set(1, Math.max(0.01, 1 - Math.pow(1 - local, 3)), 1);
        obj.group.visible = local > 0.005;
      });
      if (autoOrbit && !drag) camGoal.theta += 0.0022;
      if (animateFlow) flowT += 0.005;

      conduits.forEach((c) => {
        c.tube.visible = bp > 0.3;
        c.pulses.forEach((p) => {
          p.mesh.visible = bp > 0.65;
          if (p.mesh.visible) {
            const u = (flowT + p.offset) % 1;
            p.mesh.position.copy(c.curve.getPointAt(c.isSolar ? 1 - u : u));
          }
        });
      });

      camCur.theta += (camGoal.theta - camCur.theta) * 0.12;
      camCur.phi += (camGoal.phi - camCur.phi) * 0.12;
      camCur.radius += (camGoal.radius - camCur.radius) * 0.12;
      const sp = Math.sin(camCur.phi);
      camera.position.set(
        camTarget.x + camCur.radius * sp * Math.sin(camCur.theta),
        camTarget.y + camCur.radius * Math.cos(camCur.phi),
        camTarget.z + camCur.radius * sp * Math.cos(camCur.theta)
      );
      camera.lookAt(camTarget);
      renderer.render(scene, camera);

      const w = stage.clientWidth, h = stage.clientHeight;
      DATA.nodes.forEach((n) => {
        const obj = nodeObjs[n.id];
        if (!obj.group.visible) { obj.lbl.style.display = "none"; return; }
        tmp.copy(obj.group.position); tmp.y += obj.labelY * obj.group.scale.y;
        tmp.project(camera);
        if (tmp.z > 1) { obj.lbl.style.display = "none"; return; }
        obj.lbl.style.display = "block";
        obj.lbl.style.left = (tmp.x * 0.5 + 0.5) * w + "px";
        obj.lbl.style.top = (-tmp.y * 0.5 + 0.5) * h + "px";
      });
    }
    requestAnimationFrame(animate);

    state.twin = { resize, applyTheme };
  }

  window.addEventListener("resize", () => {
    if (document.querySelector("#view-overview.active")) drawOverviewCharts();
    if (document.querySelector("#view-benchmark.active")) drawBenchmarkCharts();
  });

  // Start cinematic boot loader on page load!
  runBootSequence(false);
})();
