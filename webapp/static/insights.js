"use strict";

const weekdays = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"];
const hourLabel = hour => String(hour).padStart(2,"0")+":00";
let durationPlot = null;

function heatColor(value, max) {
  if (value == null) return "#f0f2f7";
  const t = max > 0 ? Math.max(0,Math.min(1,value/max)) : 0;
  const low=[235,241,255], high=[41,56,177];
  return "rgb("+low.map((v,i) => Math.round(v+(high[i]-v)*t)).join(",")+")";
}
function heatDescription(d, index) {
  const day=Math.floor(index/24), hour=index%24, value=d.diagnostics.heatmap[day][hour];
  return weekdays[day]+" · "+hourLabel(hour)+" · "+(value == null ? "No readings" : num(value,1)+" kW average");
}
function hourlyView(d) {
  const h=d.diagnostics, values=h.heatmap.flat().filter(v => v != null);
  const max=Math.max(0,...values);
  const first=h.heatmap.flat().findIndex(v => v != null);
  const selected=Number.isInteger(state.heat) && h.heatmap.flat()[state.heat] != null ? state.heat : first;
  state.heat=selected;
  let grid='<span></span>'+Array.from({length:24},(_,i) =>
    '<span class="heat-hour">'+(i%3===0 ? String(i).padStart(2,"0") : "")+'</span>').join("");
  h.heatmap.forEach((row,day) => {
    grid+='<span class="heat-day">'+weekdays[day].slice(0,3)+'</span>';
    row.forEach((v,hour) => {
      const index=day*24+hour, label=esc(heatDescription(d,index));
      grid+='<button class="heat-cell" data-heat="'+index+'" style="background:'+heatColor(v,max)+'" '+
        'title="'+label+'" aria-label="'+label+'" tabindex="'+(index===selected?0:-1)+'" '+
        'aria-pressed="'+(index===selected)+'"'+(v==null?" disabled":"")+'></button>';
    });
  });
  return '<div class="metrics three">'+
    metric("Hourly peak",num(h.peak_kw,1),"kW","Highest one-hour average","gauge")+
    metric("Average load",num(h.mean_kw,1),"kW","Across recorded hours","bolt")+
    metric("Load factor",h.load_factor == null?"—":num(h.load_factor*100,1),"%","Average ÷ hourly peak","target")+
    '</div><article class="card heat-card"><div class="card-kicker">WEEKLY PATTERN</div>'+
    '<h2>Weekday and hour</h2><p class="card-sub">Mean measured load for each weekday and hour across the available readings.</p>'+
    '<div class="heat-scroll"><div class="heat-grid" aria-label="Weekday by hour heatmap">'+grid+'</div></div>'+
    '<div class="heat-legend"><span>Low</span><i></i><span>High</span><strong>kW</strong></div>'+
    '<p id="heat-detail" class="heat-detail" aria-live="polite">'+(selected<0?"No readings":heatDescription(d,selected))+'</p>'+
    '</article><article class="card duration-card"><div class="card-kicker">LOAD DISTRIBUTION</div>'+
    '<h2>Load-duration curve</h2><p class="card-sub">Hourly readings ranked from highest to lowest. The horizontal axis shows the share of recorded hours.</p>'+
    '<div id="duration-chart" class="duration-chart"></div>'+
    '<label class="field duration-control">Explore ranked hours'+
    '<input id="duration-range" class="range" type="range" min="0" max="'+Math.max(0,h.duration.length-1)+
    '" value="'+Math.min(state.durationIndex||0,Math.max(0,h.duration.length-1))+'"></label>'+
    '<p id="duration-detail" class="heat-detail" aria-live="polite"></p></article>'+
    tip("Data coverage",num(h.reading_count)+" measured hourly intervals. Each kWh reading represents the average kW over one hour. Missing intervals are excluded.");
}
function selectHeat(index, focus=false) {
  if (!state.data || !state.data.diagnostics || state.data.diagnostics.heatmap.flat()[index] == null) return;
  state.heat=index;
  document.querySelectorAll("[data-heat]").forEach(el => {
    const selected=Number(el.dataset.heat)===index;
    el.setAttribute("aria-pressed",String(selected)); el.tabIndex=selected?0:-1;
    if (selected && focus) el.focus();
  });
  const detail=$("#heat-detail");
  if (detail) detail.textContent=heatDescription(state.data,index);
}
function moveHeat(index, key) {
  const row=Math.floor(index/24), col=index%24;
  const delta={ArrowLeft:-1,ArrowRight:1,ArrowUp:-24,ArrowDown:24,Home:-col,End:23-col};
  let next=index+delta[key];
  while (next>=0 && next<168) {
    if ((key==="ArrowLeft" || key==="ArrowRight") && Math.floor(next/24)!==row) return;
    if (state.data.diagnostics.heatmap.flat()[next] != null) { selectHeat(next,true); return; }
    if (key==="Home" || key==="End") return;
    next+=delta[key];
  }
}
function drawDuration() {
  const el=$("#duration-chart");
  if (!el || !state.data) return;
  const points=state.data.diagnostics.duration;
  if (!points.length) return;
  const W=Math.max(270,Math.min(950,el.clientWidth||760)), H=250;
  const L=51,R=16,T=18,B=35, pw=W-L-R,ph=H-T-B;
  const raw=Math.max(1,...points.map(p => p.kw)), mag=Math.pow(10,Math.floor(Math.log10(raw)));
  const max=Math.ceil(raw/(mag/2))*(mag/2);
  const x=p => L+p/100*pw, y=v => T+ph-v/max*ph;
  const line=points.map((p,i) => (i?"L":"M")+x(p.percent)+" "+y(p.kw)).join(" ");
  let svg='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="Load duration in kilowatts by percentage of recorded hours">'+
    '<defs><linearGradient id="duration-fill" x2="0" y2="1"><stop stop-color="#6380ff" stop-opacity=".34"/>'+
    '<stop offset="1" stop-color="#6380ff" stop-opacity=".02"/></linearGradient></defs>';
  for (let i=0;i<=4;i++) {
    const v=max*i/4, yy=y(v);
    svg+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+yy+'" y2="'+yy+'" stroke="#e0e5f0" stroke-dasharray="4 4"/>'+
      '<text x="'+(L-8)+'" y="'+(yy+4)+'" text-anchor="end" fill="#65718a" font-size="11">'+compact(v)+'</text>';
  }
  [0,25,50,75,100].forEach(p => {
    svg+='<text x="'+x(p)+'" y="'+(H-10)+'" text-anchor="middle" fill="#65718a" font-size="11">'+p+'%</text>';
  });
  svg+='<path d="'+line+' L'+x(points[points.length-1].percent)+' '+(T+ph)+' L'+x(points[0].percent)+' '+(T+ph)+
    ' Z" fill="url(#duration-fill)"/><path d="'+line+'" fill="none" stroke="#405be1" stroke-width="3" stroke-linejoin="round"/>'+
    '<line id="duration-guide" y1="'+T+'" y2="'+(T+ph)+'" stroke="#8796d7" stroke-dasharray="4 4"/>'+
    '<circle id="duration-dot" r="5" fill="#2639c9" stroke="white" stroke-width="2"/></svg>';
  el.innerHTML=svg;
  durationPlot={points,x,y};
  updateDuration(state.durationIndex||0);
}
function updateDuration(index) {
  if (!durationPlot || !$("#duration-range")) return;
  const {points,x,y}=durationPlot;
  index=Math.max(0,Math.min(points.length-1,index)); state.durationIndex=index;
  const p=points[index], guide=$("#duration-guide"), dot=$("#duration-dot");
  if (!guide || !dot) return;
  guide.setAttribute("x1",x(p.percent)); guide.setAttribute("x2",x(p.percent));
  dot.setAttribute("cx",x(p.percent)); dot.setAttribute("cy",y(p.kw));
  $("#duration-detail").textContent=num(p.percent,1)+"% of recorded hours · "+num(p.kw,1)+" kW";
}
