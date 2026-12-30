"use strict";

Object.assign(paths, {
  cube: '<path d="m12 2 9 5v10l-9 5-9-5V7z"/><path d="m3 7 9 5 9-5m-9 5v10"/>',
  building: '<path d="M4 21V5l9-3v19m0-14 7 3v11M2 21h20M7 8h3m-3 4h3m-3 4h3m6-5h2m-2 4h2"/>',
  arrow: '<path d="M5 12h14m-6-6 6 6-6 6"/>'
});
document.querySelectorAll("[data-icon]").forEach(el => { el.innerHTML = icon(el.dataset.icon); });

const pageInfo = {
  overview: ["BUILDING SNAPSHOT","Energy overview","Measured electricity and model performance for the selected building."],
  hourly: ["METER DIAGNOSTICS","Hourly electricity","Explore measured demand by weekday and hour."],
  calibration: ["MODEL ANALYSIS","Model calibration","Inspect fitted parameters and monthly differences."],
  circuit: ["ELECTRICAL NETWORK","3D circuit twin","Explore the representative electrical network and edit load assumptions."],
  scenarios: ["DECISION SUPPORT","Scenario studio","Project the effect of changes to demand, power factor and solar capacity."],
  benchmark: ["MODEL EVALUATION","Train / test benchmark","Evaluate shared calibration factors on held-out buildings."]
};

function limitBar(label, value, limit) {
  const percent = Math.min(100, Math.abs(value) / limit * 100);
  return '<div class="limit-block"><div class="limit-head"><strong>' + label + '</strong><span>' +
    num(value,2) + '% / ' + num(limit) + '% limit</span></div><div class="limit-track"><i style="width:' +
    percent + '%"></i></div></div>';
}
function healthCard(d) {
  return '<article class="card health-card"><div class="card-kicker">CALIBRATION CHECK</div>' +
    '<h2>Model health</h2><p class="health-lead">Monthly fit against Guideline 14 reference limits.</p>' +
    limitBar("CV(RMSE)", d.cv_rmse, 15) + limitBar("|NMBE|", Math.abs(d.nmbe), 5) +
    '<div class="health-line"><span>Monthly limits</span><span class="health-status ' + (d.passes ? "" : "warn") +
    '">' + (d.passes ? "Within limits" : "Outside limits") + '</span></div>' +
    '<a class="text-button" href="#calibration">Inspect calibration ' + icon("arrow") + '</a></article>';
}
function chartCard() {
  return '<article class="card profile-card"><div class="card-head"><div><div class="card-kicker">ENERGY PROFILE</div>' +
    '<h2>' + (state.chart === "monthly" ? "Consumption over time" : "Average hourly demand") + '</h2>' +
    '<p class="card-sub">' + (state.chart === "monthly" ? "Monthly measured and calibrated energy · kWh" :
      "Measured hourly energy averaged by hour · kWh") + '</p></div>' +
    '<div class="segmented" aria-label="Chart view">' + ["monthly","daily"].map(v =>
      '<button data-chart="' + v + '" class="' + (state.chart === v ? "active" : "") +
      '" aria-pressed="' + (state.chart === v) + '">' + (v === "monthly" ? "Monthly" : "Hourly") + '</button>'
    ).join("") + '</div></div>' +
    (state.chart === "monthly" ? '<div class="legend"><span><i></i> Measured</span><span><i class="model-line"></i> Modelled</span></div>' :
      '<label class="field">Month<select id="chart-month">' + monthNames.map((m,i) =>
        '<option value="' + i + '"' + (i === state.month ? " selected" : "") + '>' + m + '</option>').join("") +
        '</select></label>') + '<div class="chart" id="chart"></div>' +
        '<a class="text-button" href="#hourly">Explore hourly diagnostics '+icon("arrow")+'</a></article>';
}
function drawChart() {
  const el = $("#chart");
  if (!el || !state.data) return;
  const d = state.data, monthly = state.chart === "monthly";
  const labels = monthly ? d.months.map(m => monthNames[Number(m.month.slice(5,7))-1]) :
    Array.from({length:24}, (_,i) => String(i).padStart(2,"0") + ":00");
  const series = monthly ? [
    {name:"Measured",color:"#405be1",values:d.months.map(m => m.measured)},
    {name:"Modelled",color:"#eb963e",values:d.months.map(m => m.modelled)}
  ] : [{name:"Measured",color:"#405be1",values:d.daily[state.month]}];
  const W=Math.max(280,Math.min(760,el.clientWidth || 760)), H=W<500?220:270;
  const L=W<500?42:57, R=17,T=18,B=34,pw=W-L-R,ph=H-T-B;
  const raw=Math.max(...series.flatMap(s => s.values),1), mag=Math.pow(10,Math.floor(Math.log10(raw)));
  const max=Math.ceil(raw/(mag/2))*(mag/2);
  const x=i => L+i*pw/Math.max(labels.length-1,1), y=v => T+ph-v/max*ph;
  function curve(values) {
    let p="M"+x(0)+" "+y(values[0]);
    for (let i=1;i<values.length;i++) {
      const mid=(x(i-1)+x(i))/2;
      p+=" C"+mid+" "+y(values[i-1])+" "+mid+" "+y(values[i])+" "+x(i)+" "+y(values[i]);
    }
    return p;
  }
  let svg='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Energy profile in kilowatt hours">' +
    '<defs><linearGradient id="profile-fill" x2="0" y2="1"><stop stop-color="#6380ff" stop-opacity=".32"/>' +
    '<stop offset="1" stop-color="#6380ff" stop-opacity=".015"/></linearGradient></defs>';
  for (let i=0;i<=4;i++) {
    const v=max*i/4, yy=y(v);
    svg+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#e0e5f0" stroke-dasharray="4 4"/>' +
      '<text x="'+(L-9)+'" y="'+(yy+4)+'" text-anchor="end" fill="#65718a" font-size="12">'+compact(v)+'</text>';
  }
  series.forEach((s,i) => {
    const p=curve(s.values);
    if (!i) svg+='<path d="'+p+' L'+(W-R)+' '+(T+ph)+' L'+L+' '+(T+ph)+' Z" fill="url(#profile-fill)"/>';
    svg+='<path d="'+p+'" fill="none" stroke="'+s.color+'" stroke-width="'+(i?2.3:3.3)+'" ' +
      'stroke-linecap="round" stroke-linejoin="round"'+(i?' stroke-dasharray="6 4"':'')+'/>';
  });
  labels.forEach((label,i) => {
    const showLabel=monthly ? (W>=500 || i%2===0 || i===labels.length-1) : i%(W<500?6:3)===0;
    if (showLabel) svg+='<text x="'+x(i)+'" y="'+(H-9)+'" text-anchor="middle" fill="#65718a" font-size="12">'+label+'</text>';
    svg+='<rect class="chart-hit" tabindex="0" data-i="'+i+'" x="'+(x(i)-pw/(labels.length-1)/2)+'" y="'+T+
      '" width="'+(pw/(labels.length-1))+'" height="'+ph+'" fill="transparent" aria-label="'+
      esc(label+": "+series.map(s => s.name+" "+num(s.values[i])+" kWh").join(", "))+'"/>';
  });
  el.innerHTML=svg+'</svg><div class="chart-tooltip" hidden></div>';
  const tooltip=el.querySelector(".chart-tooltip");
  const show=i => {
    tooltip.innerHTML='<strong>'+labels[i]+'</strong><br>'+series.map(s => s.name+" · "+num(s.values[i])+" kWh").join("<br>");
    tooltip.hidden=false;
    tooltip.style.left=Math.max(0,Math.min(x(i)/W*el.clientWidth+8,el.clientWidth-tooltip.offsetWidth))+"px";
    tooltip.style.top="4px";
  };
  el.querySelectorAll(".chart-hit").forEach(hit => {
    hit.addEventListener("pointerenter", () => show(Number(hit.dataset.i)));
    hit.addEventListener("focus", () => show(Number(hit.dataset.i)));
    hit.addEventListener("blur", () => { tooltip.hidden=true; });
  });
  el.addEventListener("pointerleave", () => { tooltip.hidden=true; }, {once:true});
}
function overviewView(d) {
  return '<div class="metrics">' +
    metric("Annual electricity", compact(d.annual_kwh), "kWh", "Measured over "+d.months.length+" months", "bolt") +
    metric("Peak demand", num(d.peak_kva,1), "kVA", "Hourly peak · assumed PF 0.92", "gauge") +
    metric("CV(RMSE)", num(d.cv_rmse,1), "%", "Monthly model error", "target") +
    metric("NMBE", num(d.nmbe,2), "%", "Monthly model bias", "calibration") +
    '</div><div class="dashboard-grid">'+chartCard()+healthCard(d)+'</div>' +
    tip("Reading this workspace","BDG2 supplies measured electricity. Inventory, seasonal shapes, tariff and circuit details are representative assumptions. The fit uses the months shown. Benchmark evaluates held-out buildings.");
}
function calibrationView(d) {
  const rows=Object.entries(d.scales).map(([k,v]) => '<div class="scale-row"><span>'+esc(k)+
    '</span><strong>'+num(v,3)+'×</strong></div>').join("");
  const residuals=d.months.map(m => '<tr><td>'+esc(m.month)+'</td><td>'+num(m.measured)+
    '</td><td>'+num(m.modelled)+'</td><td>'+num(m.measured-m.modelled)+'</td></tr>').join("");
  return '<div class="controls">'+modeSelect()+'</div><div class="two-col"><article class="card"><div class="card-kicker">PARAMETERS</div>' +
    '<h2>Fitted scale factors</h2><p class="card-sub">Multipliers applied to representative load groups</p>'+rows+
    '</article>'+healthCard(d)+'</div><div style="margin-top:15px">'+chartCard()+'</div>' +
    '<article class="card" style="margin-top:15px"><h2>Monthly residuals</h2><div class="table-wrap"><table>' +
    '<thead><tr><th>Month</th><th>Measured kWh</th><th>Modelled kWh</th><th>Residual kWh</th></tr></thead><tbody>'+
    residuals+'</tbody></table></div></article>'+
    tip("Interpretation","Monthly limits use |NMBE| ≤ 5% and CV(RMSE) ≤ 15%. Per-load-type factors can be difficult to identify from monthly totals.");
}
function render() {
  if (!state.data) return;
  const d=state.data;
  $("#context-line").textContent = ["circuit","benchmark"].includes(state.page) ? pageInfo[state.page][2] :
    d.building.usage+" · "+num(d.building.area)+" m² · "+num(d.hours)+" hourly readings";
  $("#export").href="/api/workspace/export?"+params();
  $("#report").href="/api/workspace/report?"+params();
  if (state.page==="overview") $("#view").innerHTML=overviewView(d);
  if (state.page==="calibration") $("#view").innerHTML=calibrationView(d);
  if (state.page==="hourly") { $("#view").innerHTML=hourlyView(d); drawDuration(); }
  if (state.page==="circuit") renderCircuit();
  if (state.page==="scenarios") renderScenario();
  if (state.page==="benchmark") renderBenchmark();
  drawChart();
}
async function loadData() {
  const token=++state.request;
  notice(); $("#view").innerHTML='<div class="loading">Loading building model…</div>';
  try {
    const d=await api("/api/overview");
    if (token!==state.request) return;
    state.data=d; render();
  } catch (e) {
    if (token!==state.request) return;
    $("#view").innerHTML=""; notice(e.message);
  }
}
function navigate(page) {
  if (!pageInfo[page]) page="overview";
  state.page=page;
  $("#hero").hidden=page!=="overview";
  const [kicker,title,description]=pageInfo[page];
  $("#section-kicker").textContent=kicker;
  $("#section-title").textContent=title;
  $("#context-line").textContent=description;
  $(".building-picker").hidden=["circuit","benchmark"].includes(page);
  document.querySelectorAll(".main-nav a").forEach(a => {
    a.classList.toggle("active",a.dataset.page===page);
    if (a.dataset.page===page) a.setAttribute("aria-current","page"); else a.removeAttribute("aria-current");
  });
  $(".export-menu").open=false; notice();
  if (state.data) render();
}
document.addEventListener("click", e => {
  if (e.target.closest("#save-scenario")) { saveScenario(); return; }
  const remove=e.target.closest("[data-remove-scenario]");
  if (remove) { state.savedScenarios.splice(Number(remove.dataset.removeScenario),1); notice(); renderComparison(); return; }
  const heat=e.target.closest("[data-heat]");
  if (heat) { selectHeat(Number(heat.dataset.heat)); return; }
  const cv=e.target.closest("[data-circuit-view]");
  if (cv) { state.circuitView=cv.dataset.circuitView; renderCircuit(); return; }
  if (e.target.closest("#circuit-zoom")) { state.circuitZoom=!state.circuitZoom; renderCircuit(); return; }
  if (snapshot && e.target.closest("#export")) {
    e.preventDefault();
    const rows=[["Month","Measured kWh","Modelled kWh","Peak kVA (assumed PF)","Example bill INR"],
      ...state.data.months.map(m => [m.month,m.measured,m.modelled,m.peak_kva,m.bill])];
    const url=URL.createObjectURL(new Blob([rows.map(r => r.join(",")).join("\n")],{type:"text/csv"}));
    const a=document.createElement("a"); a.href=url; a.download="urbansynq-monthly.csv"; a.click(); URL.revokeObjectURL(url);
    $(".export-menu").open=false; return;
  }
  if (snapshot && e.target.closest("#report")) {
    e.preventDefault();
    const d=state.data, report=document.createElement("section"); report.id="print-report";
    report.innerHTML='<h1>UrbanSynq energy report</h1><h2>'+esc(d.building.id)+'</h2>' +
      '<p>BDG2 measured energy · Annual '+num(d.annual_kwh)+' kWh</p><p>Monthly calibration · NMBE '+
      num(d.nmbe,2)+'% · CV(RMSE) '+num(d.cv_rmse,2)+'%</p><table><thead><tr><th>Month</th><th>Measured kWh</th><th>Modelled kWh</th></tr></thead><tbody>'+
      d.months.map(m => '<tr><td>'+esc(m.month)+'</td><td>'+num(m.measured)+'</td><td>'+num(m.modelled)+'</td></tr>').join("")+
      '</tbody></table><p>Inventory, seasonal shapes, power factor and tariff are assumed. Calibration uses the same months shown.</p>';
    document.body.appendChild(report); window.print(); report.remove(); $(".export-menu").open=false; return;
  }
  if (e.target.closest("#sensitivity")) { runSensitivity(); return; }
  if (e.target.closest("#apply-node")) { previewCircuit(false); return; }
  if (e.target.closest("#reset-node")) { previewCircuit(true); return; }
  const chart=e.target.closest("[data-chart]");
  if (chart) { state.chart=chart.dataset.chart; render(); return; }
  const node=e.target.closest("[data-node]");
  if (node && state.circuit) {
    state.selected=node.dataset.node;
    document.querySelectorAll(".circuit-node").forEach(n => n.classList.toggle("selected",n.dataset.node===state.selected));
    showNode(state.circuit.nodes.find(n => n.id===state.selected));
  }
  if (!e.target.closest(".export-menu")) $(".export-menu").open=false;
});
document.addEventListener("keydown", e => {
  const heat=e.target.closest("[data-heat]");
  if (heat && ["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Home","End"].includes(e.key)) {
    e.preventDefault(); moveHeat(Number(heat.dataset.heat),e.key); return;
  }
  if ((e.key==="Enter" || e.key===" ") && e.target.closest(".circuit-node")) {
    e.preventDefault(); e.target.closest(".circuit-node").dispatchEvent(new MouseEvent("click",{bubbles:true}));
  }
  if (e.key==="Escape") $(".export-menu").open=false;
});
document.addEventListener("change", e => {
  if (e.target.id==="building") { state.building=e.target.value; state.savedScenarios=[]; loadData(); }
  if (e.target.id==="mode") { state.mode=e.target.value; state.benchmark=null; state.savedScenarios=[]; loadData(); }
  if (e.target.id==="chart-month") { state.month=Number(e.target.value); drawChart(); }
  if (e.target.id==="scenario-kind") {
    state.kind=e.target.value;
    const defaults={demand:[10,50000],pf:[.98,1200],solar:[15,45000],shift:[500,0],existing:[0,0],self:[0,0]};
    [state.value,state.cost]=defaults[state.kind]; renderScenario();
  }
});
let timer;
document.addEventListener("input", e => {
  if (e.target.id==="duration-range") { updateDuration(Number(e.target.value)); return; }
  if (e.target.id==="scenario-range") {
    state.value=Number(e.target.value);
    $("#range-value").textContent=(state.kind==="pf"?num(state.value,2):num(state.value))+e.target.dataset.unit;
  } else if (["scenario-cost","generation","exports"].includes(e.target.id)) {
    if (!e.target.reportValidity()) return;
    state[e.target.id==="scenario-cost"?"cost":e.target.id]=Number(e.target.value);
  } else return;
  state.lastScenario=null; ++state.scenarioRequest;
  const save=$("#save-scenario"); if (save) save.disabled=true;
  if ($("#sensitivity-output")) $("#sensitivity-output").innerHTML="";
  clearTimeout(timer); timer=setTimeout(updateScenario,160);
});
window.addEventListener("hashchange", () => navigate(location.hash.slice(1)));
let resizeTimer;
window.addEventListener("resize", () => {
  clearTimeout(resizeTimer); resizeTimer=setTimeout(() => { drawChart(); drawDuration(); },120);
});
window.addEventListener("message", e => {
  const frame=$("#twin-frame");
  if (!frame || e.source!==frame.contentWindow || !e.data) return;
  if (e.data.type==="urbansynq-twin-size" && Number.isFinite(e.data.height))
    frame.style.height=Math.max(420,Math.min(1600,e.data.height+2))+"px";
  if (e.data.type==="urbansynq-twin-unavailable") {
    state.circuitView="2d"; renderCircuit(); notice("WebGL is unavailable in this browser. The 2D circuit view is open.");
  }
});
async function start() {
  try {
    if (snapshot) { $("#data-status").textContent="Offline BDG2 snapshot"; $("#report").setAttribute("aria-label","Print or save PDF report"); }
    else $("#data-status").textContent="BDG2 model connected";
    const list=await api("/api/buildings");
    if (!list.length) throw new Error("No BDG2 buildings are available.");
    $("#building").innerHTML=list.map(b => '<option value="'+esc(b.id)+'">'+esc(b.name)+" · "+esc(b.site)+'</option>').join("");
    state.building=list[0].id;
    navigate(location.hash.slice(1)); await loadData();
  } catch (e) { notice(e.message); }
}
start();


// The guide uses the existing page navigation and stays available in portable builds.
(function initWorkspaceGuide() {
  const dialog=document.getElementById("workspace-guide");
  const trigger=document.getElementById("workspace-tools");
  const search=document.getElementById("guide-search");
  const results=document.getElementById("guide-results");
  if (!dialog || !trigger || !search || !results) return;
  const views=[
    ["overview","Overview","Measured and modelled energy"],
    ["hourly","Hourly data","Weekday heatmap and load duration"],
    ["calibration","Calibration","Scale factors and monthly residuals"],
    ["circuit","3D twin","Representative electrical network"],
    ["scenarios","Scenarios","Compare projected interventions"],
    ["benchmark","Benchmark","Training and held-out evaluation"]
  ];
  function showResults() {
    const term=search.value.trim().toLowerCase();
    const matches=views.filter(v => v.join(" ").toLowerCase().includes(term));
    results.innerHTML=matches.length ? matches.map(([id,title,description]) =>
      '<a href="#'+id+'"'+(state.page===id?' aria-current="page"':'')+'>'+icon(id)+
      '<span><strong>'+title+'</strong><small>'+description+'</small></span></a>').join("") :
      '<p role="status">No matching views. Try another search.</p>';
  }
  trigger.addEventListener("click",() => {
    search.value=""; showResults(); dialog.showModal(); search.focus();
  });
  document.getElementById("close-guide").addEventListener("click",() => dialog.close());
  search.addEventListener("input",showResults);
  results.addEventListener("click",e => { if (e.target.closest("a")) dialog.close(); });
  dialog.addEventListener("close",() => trigger.focus());
  dialog.addEventListener("click",e => { if (e.target===dialog) {
    const r=dialog.getBoundingClientRect();
    if (e.clientX<r.left || e.clientX>r.right || e.clientY<r.top || e.clientY>r.bottom) dialog.close();
  }});
})();
