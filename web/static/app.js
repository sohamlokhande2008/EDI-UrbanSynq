/* UrbanSynq Minimalist SPA + Three.js WebGL 3D Twin */
(() => {
  const $ = (id) => document.getElementById(id);
  const state = {
    overview: null,
    benchmark: null,
    building: null,
    mode: "ac_vs_rest",
    holdout: "spatial",
    trainMonths: 8,
    selectedBuilding: null,
    selectedTestBuilding: null,
    wiBuilding: null,
    dark3d: true,
    xray: false,
    hour: 13,
    playingDay: false,
    dayTimer: null,
    twinInited: false,
    twin: null,
  };

  const fmt0 = (v) => Math.round(Number(v) || 0).toLocaleString("en-IN");
  const fmt1 = (v) => (Number(v) || 0).toFixed(1);
  const fmt2 = (v) => (Number(v) || 0).toFixed(2);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // ---------- Tooltip Helper ----------
  const tip = $("tooltip");
  function showTip(e, html) {
    tip.innerHTML = html;
    tip.hidden = false;
    const x = Math.min(window.innerWidth - tip.offsetWidth - 12, e.clientX + 12);
    const y = Math.max(12, e.clientY - tip.offsetHeight - 10);
    tip.style.left = x + "px";
    tip.style.top = y + "px";
  }
  function hideTip() {
    tip.hidden = true;
  }

  function prepCanvas(canvas, cssH) {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = canvas.getBoundingClientRect().width || 300;
    const h = cssH || Number(canvas.getAttribute("height")) || 240;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    canvas.style.height = h + "px";
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    return { ctx, w, h };
  }

  // ---------- Minimalist Loader ----------
  async function runBoot(replayOnly = false) {
    const loader = $("loader");
    const setP = (p, msg) => {
      $("loaderFill").style.width = p + "%";
      $("loaderPct").textContent = p + "%";
      $("loaderStatus").textContent = msg;
    };
    loader.classList.remove("hidden");
    try {
      setP(18, "Loading BDG2 datasets…");
      if (!replayOnly || !state.overview) {
        state.overview = await fetch("/api/overview").then((r) => r.json());
      } else {
        await sleep(180);
      }

      setP(56, "Running train / test validation…");
      if (!replayOnly || !state.benchmark) {
        state.benchmark = await fetchBenchmark();
      } else {
        await sleep(180);
      }

      setP(86, "Preparing interface…");
      if (!replayOnly) {
        populateControls();
        await selectOverviewBuilding(state.overview.all_buildings[0]);
        renderBenchmark();
        await refreshScenarios();
      } else {
        await sleep(160);
      }
      setP(100, "Ready");
      await sleep(180);
    } catch (err) {
      $("loaderStatus").textContent = "Error: " + err.message;
      return;
    }
    loader.classList.add("hidden");
    if (document.querySelector("#view-twin.active")) initTwinIfNeeded();
  }

  function fetchBenchmark() {
    const q = `mode=${state.mode}&holdout=${state.holdout}&train_months=${state.trainMonths}`;
    return fetch(`/api/benchmark?${q}`).then((r) => r.json());
  }

  // ---------- Navigation & Shortcuts ----------
  function goView(name) {
    document.querySelectorAll(".nav-btn").forEach((b) =>
      b.classList.toggle("active", b.dataset.view === name)
    );
    document.querySelectorAll(".view").forEach((v) =>
      v.classList.toggle("active", v.id === "view-" + name)
    );
    hideTip();
    if (name === "twin") {
      initTwinIfNeeded();
      if (state.twin) state.twin.resize();
    } else if (name === "overview" && state.building) {
      drawOverviewCharts();
    } else if (name === "whatif") {
      requestAnimationFrame(() => refreshScenarios());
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
  $("replayLoader").addEventListener("click", () => runBoot(true));
  $("globalTheme").addEventListener("click", () => {
    state.dark3d = !state.dark3d;
    $("globalTheme").textContent = state.dark3d ? "Light 3D" : "Dark 3D";
    if (state.twin) state.twin.applyTheme();
  });

  window.addEventListener("keydown", (e) => {
    if (["INPUT", "SELECT", "TEXTAREA"].includes(e.target.tagName)) return;
    if (e.key === "1") goView("overview");
    else if (e.key === "2") goView("twin");
    else if (e.key === "3") goView("benchmark");
    else if (e.key === "4") goView("whatif");
    else if (state.twin && document.querySelector("#view-twin.active")) {
      if (e.key.toLowerCase() === "b") state.twin.replayBuild();
      else if (e.key.toLowerCase() === "r") state.twin.resetCam();
      else if (e.key === " ") { e.preventDefault(); $("btnPlayDay").click(); }
    }
  });

  // ---------- Populate Controls ----------
  function populateControls() {
    const ov = state.overview;
    $("kpiTrainCount").textContent = ov.train_meta.length;
    $("kpiTestCount").textContent = ov.test_meta.length;
    $("kpiTestCv").textContent = fmt2(ov.test_agg.cv_rmse) + "%";
    $("kpiGenGap").textContent = (ov.generalization.cv_rmse_gap >= 0 ? "+" : "") + fmt2(ov.generalization.cv_rmse_gap) + "%";
    $("kpiGenStatus").textContent = ov.generalization.status;
    $("kpiTestR2").textContent = `${ov.test_agg.r2.toFixed(3)} · ${Math.round(ov.test_agg.pass_rate)}%`;
    $("overviewScales").textContent = Object.entries(ov.learned_scales)
      .map(([k, v]) => `${k}: ${v}`)
      .join("  ·  ");

    const pills = $("buildingPills");
    pills.innerHTML = "";
    const trainSet = new Set(ov.train_meta.map((m) => m.building_id));
    ov.all_buildings.forEach((bid) => {
      const btn = document.createElement("button");
      btn.className = "bldg-pill";
      btn.dataset.bid = bid;
      btn.innerHTML = `${bid.split("_")[0]}<span class="tag">${trainSet.has(bid) ? "TR" : "TE"}</span>`;
      btn.addEventListener("click", () => selectOverviewBuilding(bid));
      pills.appendChild(btn);
    });

    const wiPick = $("wiPick");
    wiPick.innerHTML = "";
    ov.all_buildings.forEach((bid) => {
      const opt = document.createElement("option");
      opt.value = bid; opt.textContent = bid; wiPick.appendChild(opt);
    });
    state.wiBuilding = ov.all_buildings[0];
    wiPick.addEventListener("change", () => { state.wiBuilding = wiPick.value; refreshScenarios(); });
  }

  async function selectOverviewBuilding(bid) {
    state.selectedBuilding = bid;
    document.querySelectorAll(".bldg-pill").forEach((b) =>
      b.classList.toggle("active", b.dataset.bid === bid)
    );
    const data = await fetch(`/api/building?id=${encodeURIComponent(bid)}`).then((r) => r.json());
    state.building = data;
    $("bldgMetaSub").textContent = `${bid} · ${data.split.toUpperCase()} · ${data.metadata.primaryspaceusage} · ${fmt0(data.metadata.sqm)} m²`;
    const badge = $("bldgFitBadge");
    badge.textContent = `CV(RMSE) ${data.cv_rmse}% · ${data.passes_ashrae ? "PASS" : "FAIL"}`;
    badge.className = "badge " + (data.passes_ashrae ? "ok" : "fail");
    const peak = Math.max(...data.ldc.map((d) => d.kw));
    $("bldgPeakBadge").textContent = `Peak ${fmt1(peak)} kW`;
    drawOverviewCharts();
  }

  // ---------- Minimalist Canvas Charts with Hover Tooltips ----------
  function attachHover(canvas, regions) {
    canvas.onmousemove = (e) => {
      const r = canvas.getBoundingClientRect();
      const mx = e.clientX - r.left, my = e.clientY - r.top;
      const hit = regions.find((g) => mx >= g.x0 && mx <= g.x1 && my >= g.y0 && my <= g.y1);
      if (hit) showTip(e, hit.html);
      else hideTip();
    };
    canvas.onmouseleave = hideTip;
  }

  function drawBarLine(canvas, labels, bars, line, barCol, lineCol, h = 240, barLabel = "Measured", lineLabel = "Model") {
    const { ctx, w, h: H } = prepCanvas(canvas, h);
    const pad = { l: 48, r: 12, t: 18, b: 28 };
    const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
    const maxV = Math.max(1, ...bars, ...line) * 1.14;
    ctx.strokeStyle = "#1f1f24"; ctx.lineWidth = 1;
    ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = "#71717a";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ph - (ph * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(fmt0((maxV * i) / 4), pad.l - 6, y + 3);
    }
    const step = pw / Math.max(1, labels.length);
    const bw = Math.max(6, step * 0.56);
    const hits = [];
    labels.forEach((lab, i) => {
      const x = pad.l + i * step + (step - bw) / 2;
      const bh = (bars[i] / maxV) * ph;
      ctx.fillStyle = barCol;
      ctx.beginPath(); ctx.roundRect(x, pad.t + ph - bh, bw, bh, [3, 3, 0, 0]); ctx.fill();
      ctx.fillStyle = "#71717a"; ctx.textAlign = "center";
      ctx.fillText(String(lab).slice(-5), pad.l + i * step + step / 2, H - 9);
      const errPct = bars[i] ? ((bars[i] - line[i]) / bars[i]) * 100 : 0;
      hits.push({
        x0: pad.l + i * step, x1: pad.l + (i + 1) * step, y0: pad.t, y1: pad.t + ph,
        html: `<strong>${lab}</strong><br>${barLabel}: ${fmt0(bars[i])} kWh<br>${lineLabel}: ${fmt0(line[i])} kWh<br>Error: ${errPct >= 0 ? "+" : ""}${errPct.toFixed(1)}%`,
      });
    });
    ctx.strokeStyle = lineCol; ctx.lineWidth = 2;
    ctx.beginPath();
    line.forEach((v, i) => {
      const x = pad.l + i * step + step / 2, y = pad.t + ph - (v / maxV) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    line.forEach((v, i) => {
      const x = pad.l + i * step + step / 2, y = pad.t + ph - (v / maxV) * ph;
      ctx.fillStyle = lineCol; ctx.beginPath(); ctx.arc(x, y, 3, 0, Math.PI * 2); ctx.fill();
    });
    attachHover(canvas, hits);
  }

  function drawLdc(canvas, ldc) {
    const { ctx, w, h } = prepCanvas(canvas, 240);
    const pad = { l: 44, r: 12, t: 16, b: 28 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const maxKw = Math.max(1, ...ldc.map((d) => d.kw)) * 1.1;
    ctx.strokeStyle = "#1f1f24"; ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = "#71717a";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ph - (ph * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(fmt0((maxKw * i) / 4), pad.l - 6, y + 3);
    }
    ctx.beginPath();
    ldc.forEach((pt, i) => {
      const x = pad.l + (i / (ldc.length - 1)) * pw, y = pad.t + ph - (pt.kw / maxKw) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.lineTo(w - pad.r, pad.t + ph); ctx.lineTo(pad.l, pad.t + ph); ctx.closePath();
    ctx.fillStyle = "rgba(34, 211, 238, 0.12)"; ctx.fill();
    ctx.strokeStyle = "#22d3ee"; ctx.lineWidth = 2;
    ctx.beginPath();
    ldc.forEach((pt, i) => {
      const x = pad.l + (i / (ldc.length - 1)) * pw, y = pad.t + ph - (pt.kw / maxKw) * ph;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    ctx.textAlign = "center"; ctx.fillStyle = "#71717a";
    ctx.fillText("0 h", pad.l, h - 9);
    ctx.fillText("4,380 h", pad.l + pw / 2, h - 9);
    ctx.fillText("8,760 h", w - pad.r - 12, h - 9);
  }

  function drawHeatmap(canvas, matrix) {
    const { ctx, w, h } = prepCanvas(canvas, 190);
    const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const pad = { l: 40, r: 10, t: 8, b: 24 };
    const cw = (w - pad.l - pad.r) / 24, ch = (h - pad.t - pad.b) / 7;
    const flat = matrix.flat();
    const minV = Math.min(...flat), maxV = Math.max(minV + 1, ...flat);
    const hits = [];
    matrix.forEach((row, r) => {
      ctx.fillStyle = "#71717a"; ctx.font = "11px sans-serif"; ctx.textAlign = "right";
      ctx.fillText(days[r], pad.l - 8, pad.t + r * ch + ch / 2 + 4);
      row.forEach((val, c) => {
        const t = (val - minV) / (maxV - minV);
        const x = pad.l + c * cw, y = pad.t + r * ch;
        ctx.fillStyle = `rgba(34, 211, 238, ${(0.08 + t * 0.85).toFixed(2)})`;
        ctx.fillRect(x + 1, y + 1, cw - 2, ch - 2);
        hits.push({
          x0: x, x1: x + cw, y0: y, y1: y + ch,
          html: `<strong>${days[r]} ${String(c).padStart(2, "0")}:00</strong><br>${fmt1(val)} kWh avg`,
        });
      });
    });
    ctx.fillStyle = "#71717a"; ctx.font = "10px ui-monospace, monospace"; ctx.textAlign = "center";
    for (let hr = 0; hr < 24; hr += 3) ctx.fillText(String(hr).padStart(2, "0"), pad.l + hr * cw + cw / 2, h - 7);
    attachHover(canvas, hits);
  }

  function axisNumber(v) {
    const n = Math.abs(v);
    return (v < 0 ? "−" : "") + (n >= 10000000 ? (n / 10000000).toFixed(1) + "Cr" :
      n >= 100000 ? (n / 100000).toFixed(1) + "L" : n >= 1000 ? (n / 1000).toFixed(1) + "k" : Math.round(n));
  }

  function drawBars(canvas, labels, vals, colors, h = 250, limitLine = null, horizontal = false, suffix = "") {
    const { ctx, w, h: H } = prepCanvas(canvas, h);
    const hits = [];
    if (horizontal) {
      const pad = { l: 175, r: 46, t: 10, b: 14 };
      const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
      const maxV = Math.max(1, ...vals) * 1.15;
      const step = ph / Math.max(1, labels.length), bh = Math.max(8, step * 0.58);
      labels.forEach((lab, i) => {
        const y = pad.t + i * step + (step - bh) / 2, bw = (vals[i] / maxV) * pw;
        ctx.fillStyle = "#a1a1aa"; ctx.font = "11px sans-serif"; ctx.textAlign = "right";
        ctx.fillText(lab, pad.l - 10, y + bh / 2 + 4);
        ctx.fillStyle = colors[i];
        ctx.beginPath(); ctx.roundRect(pad.l, y, bw, bh, [0, 3, 3, 0]); ctx.fill();
        ctx.fillStyle = "#e4e4e7"; ctx.textAlign = "left";
        ctx.fillText(fmt1(vals[i]), pad.l + bw + 6, y + bh / 2 + 4);
        hits.push({ x0: pad.l, x1: w - pad.r, y0: y, y1: y + bh, html: `<strong>${lab}</strong><br>${fmt1(vals[i])}${suffix}` });
      });
      attachHover(canvas, hits);
      return;
    }
    const pad = { l: 44, r: 12, t: 18, b: 38 };
    const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
    const minV = Math.min(0, ...vals);
    const maxV = Math.max(limitLine ? limitLine * 1.15 : 1, ...vals) * 1.15;
    const span = Math.max(1e-6, maxV - minV);
    const yOf = (v) => pad.t + ph - ((v - minV) / span) * ph;

    ctx.strokeStyle = "#1f1f24"; ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = "#71717a";
    for (let i = 0; i <= 4; i++) {
      const v = minV + (span * i) / 4, y = yOf(v);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(axisNumber(v), pad.l - 6, y + 3);
    }
    const zeroY = yOf(0);
    const step = pw / Math.max(1, labels.length), bw = Math.max(8, step * 0.56);
    labels.forEach((lab, i) => {
      const x = pad.l + i * step + (step - bw) / 2;
      const yTop = Math.min(zeroY, yOf(vals[i]));
      const bh = Math.max(2, Math.abs(zeroY - yOf(vals[i])));
      ctx.fillStyle = colors[i];
      ctx.beginPath(); ctx.roundRect(x, yTop, bw, bh, 3); ctx.fill();
      ctx.fillStyle = "#71717a"; ctx.textAlign = "center";
      if (w / labels.length >= 42 || i % Math.ceil(42 * labels.length / w) === 0)
        ctx.fillText(lab, x + bw / 2, H - 14);
      hits.push({
        x0: pad.l + i * step, x1: pad.l + (i + 1) * step, y0: pad.t, y1: pad.t + ph,
        html: `<strong>${lab}</strong><br>${fmt2(vals[i])}${suffix}`,
      });
    });
    if (limitLine !== null) {
      [limitLine].forEach((lim) => {
        const ly = yOf(lim);
        ctx.setLineDash([5, 4]); ctx.strokeStyle = "#f59e0b"; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(pad.l, ly); ctx.lineTo(w - pad.r, ly); ctx.stroke();
        ctx.setLineDash([]);
      });
    }
    attachHover(canvas, hits);
  }

  function drawParity(canvas, buildings) {
    const { ctx, w, h } = prepCanvas(canvas, 250);
    const pad = { l: 50, r: 16, t: 16, b: 30 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const allPts = [];
    buildings.forEach((b) =>
      b.measured.forEach((m, i) => allPts.push({ m, p: b.predicted[i], split: b.split, id: b.building_id, mo: b.months[i] }))
    );
    const maxV = Math.max(1, ...allPts.map((x) => Math.max(x.m, x.p))) * 1.08;
    const xOf = (v) => pad.l + (v / maxV) * pw;
    const yOf = (v) => pad.t + ph - (v / maxV) * ph;

    ctx.strokeStyle = "#1f1f24"; ctx.font = "10px ui-monospace, monospace"; ctx.fillStyle = "#71717a";
    for (let i = 0; i <= 4; i++) {
      const y = pad.t + ph - (ph * i) / 4;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(fmt0((maxV * i) / 4), pad.l - 6, y + 3);
    }
    // Ideal y = x diagonal
    ctx.setLineDash([5, 4]); ctx.strokeStyle = "#52525b"; ctx.lineWidth = 1.4;
    ctx.beginPath(); ctx.moveTo(xOf(0), yOf(0)); ctx.lineTo(xOf(maxV), yOf(maxV)); ctx.stroke();
    ctx.setLineDash([]);

    const hits = [];
    allPts.forEach((pt) => {
      const x = xOf(pt.m), y = yOf(pt.p);
      ctx.fillStyle = pt.split === "train" ? "rgba(34,211,238,0.75)" : "rgba(244,114,182,0.85)";
      ctx.beginPath(); ctx.arc(x, y, 3.6, 0, Math.PI * 2); ctx.fill();
      hits.push({
        x0: x - 5, x1: x + 5, y0: y - 5, y1: y + 5,
        html: `<strong>${pt.id.split("_")[0]} · ${pt.mo}</strong> (${pt.split.toUpperCase()})<br>Actual: ${fmt0(pt.m)} kWh<br>Model: ${fmt0(pt.p)} kWh`,
      });
    });
    attachHover(canvas, hits);
  }

  function drawLineArea(canvas, labels, vals, h = 250) {
    const { ctx, w, h: H } = prepCanvas(canvas, h);
    const pad = { l: 58, r: 14, t: 18, b: 28 };
    const pw = w - pad.l - pad.r, ph = H - pad.t - pad.b;
    const minV = Math.min(0, ...vals) * 1.1;
    const maxV = Math.max(1000, ...vals) * 1.12;
    const span = Math.max(1, maxV - minV);
    const yOf = (v) => pad.t + ph - ((v - minV) / span) * ph;
    const xOf = (i) => pad.l + (i / Math.max(1, labels.length - 1)) * pw;

    ctx.strokeStyle = "#1f1f24"; ctx.font = "10.5px ui-monospace, monospace"; ctx.fillStyle = "#71717a";
    for (let i = 0; i <= 4; i++) {
      const v = minV + (span * i) / 4, y = yOf(v);
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.textAlign = "right"; ctx.fillText(axisNumber(v), pad.l - 6, y + 3);
    }
    const zy = yOf(0);
    ctx.setLineDash([4, 4]); ctx.strokeStyle = "#52525b";
    ctx.beginPath(); ctx.moveTo(pad.l, zy); ctx.lineTo(w - pad.r, zy); ctx.stroke();
    ctx.setLineDash([]);

    ctx.strokeStyle = vals[vals.length - 1] >= 0 ? "#10b981" : "#f472b6";
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    vals.forEach((v, i) => { if (i === 0) ctx.moveTo(xOf(i), yOf(v)); else ctx.lineTo(xOf(i), yOf(v)); });
    ctx.stroke();

    const hits = [];
    vals.forEach((v, i) => {
      const x = xOf(i), y = yOf(v);
      ctx.fillStyle = v >= 0 ? "#10b981" : "#f472b6";
      ctx.beginPath(); ctx.arc(x, y, 3.2, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#71717a"; ctx.textAlign = "center";
      if (w >= 450 || i % 2 === 0) ctx.fillText(labels[i], x, H - 9);
      hits.push({ x0: x - 14, x1: x + 14, y0: pad.t, y1: pad.t + ph, html: `<strong>Year ${labels[i]}</strong><br>Cumulative NPV: ₹ ${fmt0(v)}` });
    });
    attachHover(canvas, hits);
  }

  function drawOverviewCharts() {
    const b = state.building;
    if (!b) return;
    drawBarLine($("chartMonthly"), b.months, b.measured, b.simulated, "rgba(34,211,238,0.65)", "#10b981", 240);
    drawLdc($("chartLdc"), b.ldc);
    drawHeatmap($("chartHeatmap"), b.heatmap);
  }

  // ---------- Train / Test Lab ----------
  async function reloadBenchmark() {
    state.benchmark = await fetchBenchmark();
    renderBenchmark();
  }
  document.querySelectorAll("#modeSwitch .seg-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      document.querySelectorAll("#modeSwitch .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.mode = btn.dataset.mode;
      reloadBenchmark();
    })
  );
  document.querySelectorAll("#holdoutSwitch .seg-btn").forEach((btn) =>
    btn.addEventListener("click", () => {
      document.querySelectorAll("#holdoutSwitch .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.holdout = btn.dataset.holdout;
      $("temporalBar").hidden = state.holdout !== "temporal";
      reloadBenchmark();
    })
  );
  $("slTrainMonths").addEventListener("input", (e) => {
    state.trainMonths = parseInt(e.target.value, 10);
    $("valTrainMonths").textContent = state.trainMonths + " mo";
    reloadBenchmark();
  });

  function renderBenchmark() {
    const bm = state.benchmark;
    if (!bm) return;
    $("bmTrainCv").textContent = fmt2(bm.train_agg.cv_rmse) + "%";
    $("bmTrainSub").textContent = `${bm.train_agg.count} sets · R² ${bm.train_agg.r2.toFixed(3)} · MAE ${fmt0(bm.train_agg.mae_kwh)}`;
    $("bmTestCv").textContent = fmt2(bm.test_agg.cv_rmse) + "%";
    $("bmTestSub").textContent = `${bm.test_agg.count} sets · R² ${bm.test_agg.r2.toFixed(3)} · MAE ${fmt0(bm.test_agg.mae_kwh)}`;
    const g = bm.generalization.cv_rmse_gap;
    $("bmGap").textContent = (g >= 0 ? "+" : "") + fmt2(g) + "%";
    $("bmGapSub").textContent = `${bm.generalization.status} (Test − Train CV)`;
    $("bmTestNmbe").textContent = `${fmt2(bm.test_agg.nmbe)}% / ${fmt2(bm.test_agg.mape_pct)}%`;
    $("bmPassRate").textContent = `${Math.round(bm.test_agg.pass_rate)}% ASHRAE 14 PASS`;
    $("dlResults").href = `/api/download/results.csv?mode=${bm.mode}&holdout=${bm.holdout}&train_months=${bm.train_months}`;

    // Parameter stability table
    $("tblParams").innerHTML =
      "<thead><tr><th>Parameter</th><th>Mean (Frozen)</th><th>Std</th><th>Range</th><th>CV %</th></tr></thead><tbody>" +
      bm.param_stats
        .map(
          (p) =>
            `<tr><td><code>${p.param}</code></td><td class="num">${p.mean.toFixed(4)}</td><td class="num">${p.std.toFixed(4)}</td><td class="num">${p.min.toFixed(3)}–${p.max.toFixed(3)}</td><td class="num">${p.cv_pct}%</td></tr>`
        )
        .join("") +
      "</tbody>";

    // Test selector
    const testPick = $("testPick");
    testPick.innerHTML = "";
    bm.test_records.forEach((r) => {
      const opt = document.createElement("option");
      opt.value = r.building_id;
      opt.textContent = `${r.building_id} (${r.usage})`;
      testPick.appendChild(opt);
    });
    if (!bm.test_records.some((r) => r.building_id === state.selectedTestBuilding)) {
      state.selectedTestBuilding = bm.test_records[0].building_id;
    }
    testPick.value = state.selectedTestBuilding;
    testPick.onchange = () => { state.selectedTestBuilding = testPick.value; drawTestForecastAndResid(); };

    // Evaluation matrix
    $("tblMatrix").innerHTML =
      "<thead><tr><th>Building</th><th>Split</th><th>Type</th><th>Mo</th><th>NMBE %</th><th>CV(RMSE) %</th><th>RMSE</th><th>MAE</th><th>MAPE %</th><th>R²</th><th>EUI</th><th>Status</th></tr></thead><tbody>" +
      bm.buildings
        .map(
          (b) =>
            `<tr class="clickable" data-bid="${b.building_id}" data-split="${b.split}">` +
            `<td>${b.building_id}</td>` +
            `<td><span class="badge ${b.split === "train" ? "" : "warn"}">${b.split.toUpperCase()}</span></td>` +
            `<td>${b.usage}</td><td class="num">${b.n_months}</td>` +
            `<td class="num">${b.nmbe >= 0 ? "+" : ""}${b.nmbe}</td>` +
            `<td class="num">${b.cv_rmse}</td><td class="num">${fmt0(b.rmse_kwh)}</td>` +
            `<td class="num">${fmt0(b.mae_kwh)}</td><td class="num">${b.mape_pct}</td>` +
            `<td class="num">${b.r2.toFixed(3)}</td><td class="num">${b.eui}</td>` +
            `<td><span class="badge ${b.passes_ashrae ? "ok" : "fail"}">${b.passes_ashrae ? "PASS" : "FAIL"}</span></td></tr>`
        )
        .join("") +
      "</tbody>";
    document.querySelectorAll("#tblMatrix tr.clickable").forEach((tr) =>
      tr.addEventListener("click", () => {
        if (tr.dataset.split === "test") {
          state.selectedTestBuilding = tr.dataset.bid;
          testPick.value = tr.dataset.bid;
          drawTestForecastAndResid();
        }
      })
    );

    drawBenchmarkCharts();
  }

  function drawTestForecastAndResid() {
    const bm = state.benchmark;
    if (!bm) return;
    const rec = bm.test_records.find((b) => b.building_id === state.selectedTestBuilding) || bm.test_records[0];
    drawBarLine($("chartTestFc"), rec.months, rec.measured, rec.predicted, "rgba(16,185,129,0.7)", "#f472b6", 240, "Actual", "Predicted");
    drawBars(
      $("chartResid"),
      rec.months.map((m) => m.slice(-5)),
      rec.residuals_pct,
      rec.residuals_pct.map((v) => (v >= 0 ? "#22d3ee" : "#f472b6")),
      240,
      null,
      false,
      "%"
    );
  }

  function drawBenchmarkCharts() {
    const bm = state.benchmark;
    if (!bm) return;
    drawBars(
      $("chartCv"),
      bm.buildings.map((b) => `${b.building_id.split("_")[0]}(${b.split === "train" ? "T" : "E"})`),
      bm.buildings.map((b) => b.cv_rmse),
      bm.buildings.map((b) => (b.split === "train" ? "#22d3ee" : "#f472b6")),
      250,
      15,
      false,
      "%"
    );
    drawParity($("chartParity"), bm.buildings);
    drawTestForecastAndResid();
    const uniq = [...new Map(bm.buildings.map((b) => [b.building_id, b])).values()].sort((a, b) => b.eui - a.eui);
    drawBars($("chartEui"), uniq.map((b) => b.building_id), uniq.map((b) => b.eui), uniq.map(() => "#22d3ee"), 230, null, true, " kWh/m²/yr");
  }

  // ---------- What-If Lab ----------
  async function refreshScenarios() {
    const shift = $("slShift").value, solar = $("slSolar").value;
    const pf = $("slPf").value, dem = $("slDem").value;
    const esc = $("slEsc").value, disc = $("slDisc").value;
    $("valShift").textContent = shift; $("valSolar").textContent = solar;
    $("valPf").textContent = Number(pf).toFixed(2); $("valDem").textContent = dem + "%";
    $("valEsc").textContent = esc + "%"; $("valDisc").textContent = disc + "%";

    const bid = state.wiBuilding || state.overview.all_buildings[0];
    const url = `/api/scenarios?id=${encodeURIComponent(bid)}&shift_kwh=${shift}&extra_kwp=${solar}&target_pf=${pf}&demand_pct=${dem}&escalation_pct=${esc}&discount_pct=${disc}`;
    const data = await fetch(url).then((r) => r.json());
    const sc = data.scenarios;

    drawBars(
      $("chartScenarios"),
      sc.map((s) => s.name.split("_")[0]),
      sc.map((s) => s.annual_saving),
      ["#22d3ee", "#10b981", "#818cf8", "#f59e0b", "#f472b6", "#38bdf8"],
      250,
      null,
      false,
      " ₹/yr"
    );

    const npv = data.solar_npv_10y;
    const npvBadge = $("wiNpvBadge");
    npvBadge.textContent = `NPV ₹ ${fmt0(npv)}`;
    npvBadge.className = "badge " + (npv >= 0 ? "ok" : "fail");
    drawLineArea(
      $("chartCashflow"),
      data.solar_cashflow_10y.map((c) => "Y" + c.year),
      data.solar_cashflow_10y.map((c) => c.cumulative_npv),
      250
    );

    $("tblScenarios").innerHTML =
      "<thead><tr><th>Scenario</th><th>Saving (₹/yr)</th><th>Max Demand (kVA)</th><th>CO₂ (kg/yr)</th><th>Trees eq.</th><th>Capex (₹)</th><th>Payback</th></tr></thead><tbody>" +
      sc
        .map(
          (s) =>
            `<tr><td>${s.name}</td><td class="num">₹ ${fmt0(s.annual_saving)}</td><td class="num">${fmt1(s.new_max_demand_kva)}</td><td class="num">${fmt0(s.co2_saved_kg)}</td><td class="num">${s.trees_eq}</td><td class="num">${s.cost ? "₹ " + fmt0(s.cost) : "—"}</td><td class="num">${s.payback_years !== null ? s.payback_years + " yr" : "—"}</td></tr>`
        )
        .join("") +
      "</tbody>";
  }
  ["slShift", "slSolar", "slPf", "slDem", "slEsc", "slDisc"].forEach((id) =>
    $(id).addEventListener("input", refreshScenarios)
  );

  // ---------- Minimalist Three.js 3D Twin Studio ----------
  function initTwinIfNeeded() {
    if (state.twinInited || !state.overview || typeof THREE === "undefined") return;
    state.twinInited = true;

    const DATA = state.overview.topology, S = DATA.settings;
    const canvas = $("threeCanvas"), labelsLayer = $("labels3d"), stage = canvas.parentElement;
    const nodes = {}, children = {}, original = {};
    DATA.nodes.forEach((n) => { nodes[n.id] = n; children[n.id] = []; });
    DATA.nodes.forEach((n) => {
      if (n.parent) children[n.parent].push(n.id);
      if (n.load) original[n.id] = { ...n.load };
    });

    let selected = null, hovered = null, autoOrbit = true, animateFlow = true;
    let buildStart = performance.now(), result = {};
    const BUILD_MS = 2400;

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
      n.type === "solar" ? 0x06b6d4 : n.type === "utility" ? 0x818cf8 :
      r.pct === null ? 0x38bdf8 : r.over ? 0xf43f5e : r.pct >= 80 ? 0xf97316 :
      r.pct >= 50 ? 0xf59e0b : 0x10b981;

    const hourFactor = (n) => {
      if (n.type === "solar") return state.hour < 6 || state.hour > 18 ? 0.06 : Math.sin(((state.hour - 6) / 12) * Math.PI);
      return state.hour >= 8 && state.hour < 18 ? 1.25 : state.hour >= 6 && state.hour < 21 ? 0.85 : 0.45;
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

    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0x09090b);
    scene.fog = new THREE.FogExp2(0x09090b, 0.0095);
    const camera = new THREE.PerspectiveCamera(42, 16 / 10, 0.5, 450);

    const hemi = new THREE.HemisphereLight(0xd4d4d8, 0x18181b, 0.85);
    scene.add(hemi);
    const sun = new THREE.DirectionalLight(0xffffff, 1.3);
    sun.position.set(22, 36, 18); sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.camera.left = -38; sun.shadow.camera.right = 38;
    sun.shadow.camera.top = 38; sun.shadow.camera.bottom = -38;
    scene.add(sun);
    const rim = new THREE.DirectionalLight(0x22d3ee, 0.55);
    rim.position.set(-28, 16, -24); scene.add(rim);

    const floorMat = new THREE.MeshStandardMaterial({ color: 0x0c0c0f, roughness: 0.85, metalness: 0.2 });
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(190, 190), floorMat);
    floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
    const grid = new THREE.GridHelper(110, 44, 0x27272a, 0x18181b);
    grid.position.y = 0.02; scene.add(grid);

    const makeSolarTex = () => {
      const c = document.createElement("canvas"); c.width = 256; c.height = 128;
      const g = c.getContext("2d"); g.fillStyle = "#083344"; g.fillRect(0, 0, 256, 128);
      g.fillStyle = "#0e7490";
      for (let i = 0; i < 8; i++) for (let j = 0; j < 4; j++) g.fillRect(i * 32 + 3, j * 32 + 3, 26, 26);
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

      const ringMat = new THREE.MeshBasicMaterial({ color: 0x10b981, side: THREE.DoubleSide, transparent: true, opacity: 0.72 });
      const ring = new THREE.Mesh(new THREE.RingGeometry(1.7, 1.9, 32), ringMat);
      ring.rotation.x = -Math.PI / 2; ring.position.y = 0.05; g.add(ring);

      const mainMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, roughness: 0.36, metalness: 0.5 });
      let body, labelY = 4.2;

      if (n.type === "utility") {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.5, 3.2, 2.1), mainMat);
        body.position.y = 1.6; g.add(body);
        [-0.75, 0, 0.75].forEach((ox) => {
          const b = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.18, 0.9, 10), new THREE.MeshStandardMaterial({ color: 0xe4e4e7 }));
          b.position.set(ox, 3.65, 0); g.add(b);
        });
        labelY = 4.9;
      } else if (n.type === "transformer") {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.2, 2.4, 1.8), mainMat);
        body.position.y = 1.2; g.add(body);
        [-1.2, 1.2].forEach((ox) => {
          for (let k = -0.5; k <= 0.5; k += 0.5) {
            const fin = new THREE.Mesh(new THREE.BoxGeometry(0.24, 1.7, 0.08), new THREE.MeshStandardMaterial({ color: 0x52525b }));
            fin.position.set(ox, 1.2, k); g.add(fin);
          }
        });
        labelY = 3.6;
      } else if (n.type === "panel") {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.3, 2.7, 1.1), mainMat);
        body.position.y = 1.35; g.add(body);
        labelY = 3.6;
      } else if (n.type === "solar") {
        [-0.85, 0.85].forEach((ox) => {
          const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.11, 2.0, 10), new THREE.MeshStandardMaterial({ color: 0xa1a1aa }));
          pole.position.set(ox, 1.0, 0); g.add(pole);
        });
        body = new THREE.Mesh(new THREE.BoxGeometry(3.0, 0.14, 1.75), new THREE.MeshStandardMaterial({ map: solarTex, roughness: 0.2, metalness: 0.7 }));
        body.position.y = 2.2; body.rotation.x = 0.35; g.add(body);
        labelY = 3.6;
      } else {
        body = new THREE.Mesh(new THREE.BoxGeometry(2.0, 1.0, 1.7), mainMat);
        body.position.y = 0.5; g.add(body);
        labelY = 2.5;
      }

      g.traverse((m) => {
        if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; m.userData.nodeId = n.id; pickMeshes.push(m); }
      });
      scene.add(g);

      const lbl = document.createElement("div");
      lbl.className = "lbl3d"; labelsLayer.appendChild(lbl);
      nodeObjs[n.id] = { group: g, ringMat, body, mainMat, lbl, labelY };
    });

    const conduits = [];
    DATA.edges.forEach(([pid, cid]) => {
      const p = worldPos[pid], c = worldPos[cid];
      const isSolar = nodes[cid].type === "solar";
      const midX = (p.x + c.x) / 2, yb = isSolar ? 1.6 : 0.35;
      const curve = new THREE.CurvePath();
      curve.add(new THREE.LineCurve3(new THREE.Vector3(p.x, yb, p.z), new THREE.Vector3(midX, yb, p.z)));
      curve.add(new THREE.LineCurve3(new THREE.Vector3(midX, yb, p.z), new THREE.Vector3(midX, yb, c.z)));
      curve.add(new THREE.LineCurve3(new THREE.Vector3(midX, yb, c.z), new THREE.Vector3(c.x, yb, c.z)));
      const mat = new THREE.MeshStandardMaterial({ color: isSolar ? 0x06b6d4 : 0x52525b, roughness: 0.4, metalness: 0.6, transparent: true, opacity: 0.9 });
      const tube = new THREE.Mesh(new THREE.TubeGeometry(curve, 20, 0.085, 8, false), mat);
      scene.add(tube);
      const pulses = [0, 0.5].map((offset) => {
        const mesh = new THREE.Mesh(new THREE.SphereGeometry(0.16, 10, 10), new THREE.MeshBasicMaterial({ color: isSolar ? 0x67e8f9 : 0xfbbf24 }));
        scene.add(mesh); return { mesh, offset };
      });
      conduits.push({ parent: pid, child: cid, isSolar, curve, tube, mat, pulses });
    });

    const camTarget = new THREE.Vector3(0, 1.4, 0);
    let camGoal = { theta: -0.6, phi: 0.95, radius: 42 };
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
      if (drag && !drag.moved) { const id = hitNode(e.clientX, e.clientY); if (id) selectNode(id); }
      drag = null;
    });
    canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      camGoal.radius = Math.max(12, Math.min(90, camGoal.radius * (e.deltaY > 0 ? 1.09 : 0.92)));
    }, { passive: false });

    function applyTheme() {
      const isDay = state.hour >= 6 && state.hour <= 18;
      const angle = (isDay ? (state.hour - 6) / 12 : 0.5) * Math.PI;
      sun.position.set(Math.cos(angle) * 38, Math.max(8, Math.sin(angle) * 42), 20);
      if (state.dark3d) {
        scene.background.setHex(isDay ? 0x0c0c10 : 0x070709);
        scene.fog.color.setHex(isDay ? 0x0c0c10 : 0x070709);
        floorMat.color.setHex(0x0c0c0f);
        sun.intensity = isDay ? 1.3 : 0.35;
      } else {
        scene.background.setHex(0xf4f4f5); scene.fog.color.setHex(0xf4f4f5);
        floorMat.color.setHex(0xffffff); sun.intensity = 1.25;
      }
      updateMaterials();
    }

    function updateMaterials() {
      const activeId = hovered || selected;
      const chain = connectedSet(activeId);
      DATA.nodes.forEach((n) => {
        const obj = nodeObjs[n.id], r = result[n.id], hex = colorHex(n, r), hf = hourFactor(n);
        const hi = !activeId || chain.has(n.id);
        const isSel = n.id === selected;
        if (n.type === "load") {
          const th = Math.max(0.8, 1.0 + Math.sqrt(Math.max(0, r.kw * hf)) * 0.85);
          obj.body.scale.y = th; obj.body.position.y = th / 2; obj.labelY = th + 1.05;
        }
        obj.mainMat.color.setHex(hex);
        obj.mainMat.wireframe = state.xray;
        obj.mainMat.opacity = state.xray ? 0.55 : hi ? 1 : 0.25;
        obj.mainMat.transparent = state.xray || !hi;
        obj.ringMat.color.setHex(isSel ? 0xffffff : hex);
        obj.ringMat.opacity = isSel ? 0.95 : hi ? 0.65 : 0.15;
        const sub = n.type === "solar" ? `${n.capacity_kwp} kWp` : r.pct !== null ? `${Math.round(r.pct)}% · ${fmt1(r.kw)} kW` : `${fmt1(r.kw)} kW`;
        obj.lbl.innerHTML = `<strong>${n.id}</strong>${sub}`;
        obj.lbl.className = "lbl3d" + (state.dark3d ? "" : " light") + (isSel ? " sel" : "");
        obj.lbl.style.opacity = hi ? "1" : "0.22";
      });
      conduits.forEach((c) => {
        const hi = !activeId || (chain.has(c.parent) && chain.has(c.child));
        c.mat.color.setHex(c.isSolar ? 0x06b6d4 : hi && activeId ? 0x22d3ee : 0x52525b);
        c.mat.opacity = hi ? 0.92 : 0.16;
      });
    }

    function updateHud() {
      const root = result[DATA.root];
      $("tKw").textContent = `${fmt1(root.kw)} kW`;
      $("tKwh").textContent = `${fmt0(root.kwh)}`;
      $("tBill").textContent = `₹${fmt0(root.kwh * S.rate_per_kwh)}`;
      if (!selected) return;
      const n = nodes[selected], r = result[selected];
      $("selTitle").textContent = n.id;
      $("selType").textContent = n.type;
      $("selBody").innerHTML = n.type === "solar"
        ? `<div class="stat-line"><span>Capacity</span><strong class="num">${n.capacity_kwp} kWp</strong></div>`
        : `<div class="stat-line"><span>Load</span><strong class="num">${fmt1(r.kw)} kW</strong></div>` +
          `<div class="stat-line"><span>Energy</span><strong class="num">${fmt0(r.kwh)} kWh/mo</strong></div>` +
          `<div class="stat-line"><span>Est. Cost</span><strong class="num">₹ ${fmt0(r.kwh * S.rate_per_kwh)}</strong></div>` +
          (r.pct !== null ? `<div class="stat-line"><span>Loading</span><strong class="num">${r.pct.toFixed(0)}%</strong></div>` : "");
    }

    function selectNode(id) {
      selected = id;
      const n = nodes[id], ed = $("selEditor");
      ed.innerHTML = "";
      if (n.load) {
        [["count", "Count", 1], ["rating_w", "Rating (W)", 1], ["hours_per_day", "Hours/day", 0.5], ["days_per_week", "Days/wk", 1]].forEach(([k, l, st]) => {
          const w = document.createElement("label"); w.textContent = l;
          const inp = document.createElement("input");
          inp.type = "number"; inp.min = "0"; inp.step = String(st); inp.value = n.load[k];
          inp.addEventListener("input", () => {
            let v = parseFloat(inp.value); if (isNaN(v) || v < 0) v = 0;
            n.load[k] = k === "count" ? Math.round(v) : v; refresh();
          });
          w.appendChild(inp); ed.appendChild(w);
        });
      }
      refresh();
    }

    function refresh() { result = calc(); applyTheme(); updateHud(); }
    function resize() {
      const w = Math.max(1, stage.clientWidth), h = Math.max(1, stage.clientHeight);
      camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h, false);
    }
    window.addEventListener("resize", resize);

    const resetCam = () => (camGoal = { theta: -0.6, phi: 0.95, radius: 42 });
    const replayBuild = () => (buildStart = performance.now());
    $("camIso").addEventListener("click", resetCam);
    $("camTop").addEventListener("click", () => (camGoal = { theta: 0, phi: 0.16, radius: 46 }));
    $("camFront").addEventListener("click", () => (camGoal = { theta: 0, phi: 1.32, radius: 38 }));
    $("btnOrbit").addEventListener("click", function () { autoOrbit = !autoOrbit; this.classList.toggle("active", autoOrbit); });
    $("btnFlow").addEventListener("click", function () { animateFlow = !animateFlow; this.classList.toggle("active", animateFlow); });
    $("btnXray").addEventListener("click", function () { state.xray = !state.xray; this.classList.toggle("active", state.xray); updateMaterials(); });
    $("btnReplayBuild").addEventListener("click", replayBuild);
    $("btnResetLoads").addEventListener("click", () => {
      DATA.nodes.forEach((n) => { if (n.load) n.load = { ...original[n.id] }; });
      if (selected) selectNode(selected); else refresh();
    });
    const setHour = (h) => { state.hour = h; $("hourSlider").value = h; $("dockHour").textContent = String(h).padStart(2, "0") + ":00"; applyTheme(); };
    $("hourSlider").addEventListener("input", (e) => setHour(parseInt(e.target.value, 10)));
    $("btnPlayDay").addEventListener("click", () => {
      state.playingDay = !state.playingDay;
      $("btnPlayDay").textContent = state.playingDay ? "❚❚" : "▶";
      if (state.playingDay) state.dayTimer = setInterval(() => setHour((state.hour + 1) % 24), 520);
      else clearInterval(state.dayTimer);
    });

    resize(); refresh();
    let flowT = 0; const tmp = new THREE.Vector3();
    function animate(now) {
      requestAnimationFrame(animate);
      const bp = Math.min(1, (now - buildStart) / BUILD_MS);
      $("buildBadge").textContent = bp < 1 ? `Build ${Math.round(bp * 100)}%` : `Live · ${DATA.nodes.length}`;
      const ranks = { utility: 0, transformer: 0.12, panel: 0.25, solar: 0.4, load: 0.48 };
      DATA.nodes.forEach((n) => {
        const obj = nodeObjs[n.id];
        const local = Math.max(0, Math.min(1, (bp - (ranks[n.type] || 0.3)) / 0.38));
        obj.group.scale.set(1, Math.max(0.01, 1 - Math.pow(1 - local, 3)), 1);
        obj.group.visible = local > 0.005;
      });
      if (autoOrbit && !drag) camGoal.theta += 0.002;
      if (animateFlow) flowT += 0.005;
      conduits.forEach((c) => {
        c.tube.visible = bp > 0.3;
        c.pulses.forEach((p) => {
          p.mesh.visible = bp > 0.65;
          if (p.mesh.visible) p.mesh.position.copy(c.curve.getPointAt(c.isSolar ? 1 - ((flowT + p.offset) % 1) : (flowT + p.offset) % 1));
        });
      });
      camCur.theta += (camGoal.theta - camCur.theta) * 0.12;
      camCur.phi += (camGoal.phi - camCur.phi) * 0.12;
      camCur.radius += (camGoal.radius - camCur.radius) * 0.12;
      const sp = Math.sin(camCur.phi);
      camera.position.set(camTarget.x + camCur.radius * sp * Math.sin(camCur.theta), camTarget.y + camCur.radius * Math.cos(camCur.phi), camTarget.z + camCur.radius * sp * Math.cos(camCur.theta));
      camera.lookAt(camTarget);
      renderer.render(scene, camera);

      const w = stage.clientWidth, h = stage.clientHeight;
      DATA.nodes.forEach((n) => {
        const obj = nodeObjs[n.id];
        if (!obj.group.visible) { obj.lbl.style.display = "none"; return; }
        tmp.copy(obj.group.position); tmp.y += obj.labelY * obj.group.scale.y; tmp.project(camera);
        if (tmp.z > 1) { obj.lbl.style.display = "none"; return; }
        obj.lbl.style.display = "block";
        obj.lbl.style.left = (tmp.x * 0.5 + 0.5) * w + "px";
        obj.lbl.style.top = (-tmp.y * 0.5 + 0.5) * h + "px";
      });
    }
    requestAnimationFrame(animate);
    state.twin = { resize, applyTheme, replayBuild, resetCam };
  }

  window.addEventListener("resize", () => {
    if (document.querySelector("#view-overview.active")) drawOverviewCharts();
    if (document.querySelector("#view-benchmark.active")) drawBenchmarkCharts();
    if (document.querySelector("#view-whatif.active")) refreshScenarios();
  });

  runBoot(false);
})();
