/* Read-only bindings. Numeric traces are precomputed, including refused operating points. */
const el = id => document.getElementById(id), colors = ["#006f69","#ac4c0b","#5754ae","#9e285b"];
const cases = el("case"), selector = el("signal"), cursor = el("cursor"), magnet = V.study==="magnet";
const signals = new Map(V.signals.map((s,i)=>[s.id,{...s,i}]));
const blocks = new Map(V.nodes.map(n=>[n.id,n]));
const current = ()=>V.cases[+cases.value], value = (r,k)=>V.values[r][signals.get(k).i];
const fmt = v=>Number(v.toPrecision(7)), text = (id,str)=>el(id).textContent=str;
function item(tag,title,fn) {
  const b=document.createElement(tag);
  b.textContent=title;
  if(fn) b.onclick=fn;
  return b;
}
function pick(key) {
  selector.value=key;
  render();
}
function block(n) {
  const b=item("button",(n.parent==="pi"?"PI · ":"")+n.label,()=>pick(n.signals[0]));
  b.setAttribute("aria-pressed",signals.get(selector.value).node_id===n.id);
  return b;
}
function structure(s,c) {
  const n=blocks.get(s.node_id);
  el("nodes").replaceChildren(...V.nodes.map(block));
  text("block",n.label);
  text("formula",n.equation);
  text("source",(n.id==="plant"?c.detail.plant_source:n.source)+"　·　"+V.actual_head.slice(0,12));
  text("params",JSON.stringify({工况:c.detail,模块:n.parameters,配置:V.parameters},null,2));
  const ports=el("ports");
  ports.replaceChildren();
  if(n.parent) ports.append(item("button","↑ "+blocks.get(n.parent).label,()=>pick(blocks.get(n.parent).signals[0])));
  for(const e of V.edges.filter(e=>e.source===n.id||e.target===n.id)) {
    ports.append(item("button",blocks.get(e.source).label+" → "+blocks.get(e.target).label+
      " · "+e.signal+" ["+e.unit+"]",()=>pick(e.signal)));
  }
}
function comparison(s) {
  const key=s.id;
  if(V.study==="heat" && /^(next_|tnn_|oltem_|known_|hold_)/.test(key)){
    const tail=key.split("_").slice(-2).join("_"), port=V.operator;
    const group=["next_"+tail,port+"_measured_"+tail,port+"_blind_"+tail,
      (key.startsWith("hold_")?"hold_":"known_")+(key.includes("_blind_")?"blind_":"measured_")+tail];
    return group.filter(k=>signals.has(k));
  }
  if(V.study==="drive" && /^(pi|mpc)_/.test(key)){
    const tail=key.slice(key.indexOf("_"));
    if(signals.has("mpc"+tail)&&signals.has("pi"+tail)) return ["pi"+tail,"mpc"+tail];
  }
  return [key];
}
function draw() {
  el("chart").setAttribute("viewBox",innerWidth<=620?"0 0 550 320":"0 0 960 305");
  const c=current(), s=signals.get(selector.value), sequence=c.rows, row=sequence[+cursor.value];
  const v=k=>value(row,k), branch=i=>V.parameters.branches[i];
  const x=magnet?"rpm":s.epoch.startsWith("k+1")?"next_time_s":"time_s";
  const keys=magnet?[0,1,2].filter(i=>sequence.some(r=>value(r,"branch")===i)):comparison(s);
  const points=keys.map((k,i)=>{
    const rows=magnet?sequence.filter(r=>value(r,"branch")===k):sequence;
    return {data:rows.map(r=>[value(r,x),value(r,magnet?s.id:k)]),dash:i%2,rows};
  });
  const gate=s.id==="required_v"?v("limit_v"):s.id.endsWith("_margin_pu")?0:null;
  const guide=gate===null?[]:[{data:sequence.map(r=>[value(r,x),gate]),color:"#912636",dash:true}];
  chart("chart",points.concat(guide),magnet?"rpm":"s",s.unit,v(x));
  // Static operating points have no interpolated trajectory. Retain the P6 axes only.
  if(magnet) el("chart").querySelectorAll("polyline").forEach((line,i)=>{
    if(i>=points.length) return;
    points[i].rows.forEach((r,j)=>{
      const p=line.points.getItem(j), dot=document.createElementNS("http://www.w3.org/2000/svg","circle");
      dot.setAttribute("cx",p.x); dot.setAttribute("cy",p.y); dot.setAttribute("r",r===row?7:4);
      dot.setAttribute("fill",colors[i]); dot.setAttribute("stroke",value(r,"accepted")?"white":"#70282a");
      dot.style.cursor="pointer"; dot.onclick=()=>{cursor.value=sequence.indexOf(r);draw()};
      el("chart").append(dot);
    });
    line.remove();
  });
  text("clock",s.label+" ["+s.unit+"]　·　"+s.epoch+"　·　"+V.native_csv+
    (gate===null?"":"　·　红虚线为门槛 "+fmt(gate)+" "+s.unit));
  text("reading","CSV 数据行 "+(row+1)+"　·　"+(magnet? v("rpm")+" rpm · "+branch(v("branch")):
    fmt(v("time_s"))+" → "+fmt(v("next_time_s"))+" s")+"　·　"+s.id+" = "+fmt(v(s.id))+" "+s.unit);
  el("values").replaceChildren(...keys.map((k,i)=>{
    const r=magnet?points[i].rows.find(r=>value(r,x)===v(x)):row;
    const b=item("button",magnet?branch(k):k,()=>{if(magnet){cursor.value=sequence.indexOf(r);draw()}else pick(k)});
    b.disabled=r===undefined;
    b.style.borderLeftColor=colors[i];
    b.append(item("b",b.disabled?"同电流圆上无解":fmt(value(r,magnet?s.id:k))+" "+s.unit+
      (magnet?(value(r,"accepted")?" · 可行":" · 拒绝"):"")));
    return b;
  }));
  const ok=k=>v(k)?"通过":"拒绝";
  if(magnet) {
    const at=i=>value(points[i].rows.find(r=>value(r,x)===v(x)),"torque_nm");
    text("flags","电流 "+ok("current_ok")+"　电压 "+ok("voltage_ok")+"　拟合支撑 "+ok("fit_ok")+
      "　·　"+(v("paired")?"式 (21) 减零 d 轴的拟合转矩差 "+fmt(at(1)-at(0))+" N·m":
      "式 (21) 与零 d 轴未共同通过，跳过转矩比较")+"　·　Vdc/√3 = "+fmt(v("limit_v"))+" V");
  }
  else if(V.study==="drive") text("flags","该拍目标 "+v("target_pu")+" pu · 负载 "+v("load_pu")+
    " pu · PI / MPC 轴矩余量 "+fmt(v("pi_shaft_margin_pu"))+" / "+fmt(v("mpc_shaft_margin_pu"))+
    " pu · MPC 在 k 的整窗预测轴矩余量 "+fmt(v("mpc_pred_shaft_margin_pu"))+
    " pu"+(v("rejected_at_next_tick")?" · 下一拍无解，两支路同停":""));
  else text("flags","热容 × "+v("capacity_ratio")+"　热导 × "+v("conductance_ratio")+
    "　·　"+(v("profile")?"两种初值均观测壳体与散热器。":"仅定标，未评分。"));
  text("raw",V.signals.map(t=>t.id+" = "+v(t.id)+" "+t.unit+" · "+t.epoch).join("\n"));
}
function render() {
  const c=current();
  text("status",c.status);
  el("stats").replaceChildren(...c.stats.map(([k,x])=>{
    const node=item("div","");node.append(item("small",k),item("b",x));return node;
  }));
  structure(signals.get(selector.value),c);
  draw();
}
function reset() {
  const seq=current().rows;
  cursor.max=seq.length-1;
  const rated=magnet?seq.findIndex(r=>value(r,"rpm")===current().detail.rated_rpm && value(r,"branch")===1):0;
  const violation=V.study==="drive"?seq.findIndex(r=>value(r,"mpc_shaft_margin_pu")<0):-1;
  cursor.value=Math.max(0,rated,violation);
  render();
}
V.cases.forEach((c,i)=>cases.add(new Option(c.label,i,false,c.default)));
V.signals.forEach(s=>selector.add(new Option(blocks.get(s.node_id).label+" · "+s.id,s.id,false,s.id===V.focus)));
cases.onchange=reset; selector.onchange=render; cursor.oninput=draw;
window.addEventListener("resize",draw); reset();
