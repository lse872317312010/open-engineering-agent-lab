// All selectors project recorded endpoints or precomputed certificates.
const colors = ["#006f69", "#ac4c0b", "#5754ae", "#9e285b"];
const series = (data, index, color, dash=false) =>
  ({data:data.map(row=>[1000*row[0],row[index]]), color:colors[color], dash});
const line = (data, value) =>
  ({data:[[1000*data[0][0],value],[1000*data.at(-1)[0],value]], color:colors[3], dash:true});
const early = V.rows[8].slice(0,24);
chart("prefixPlot", [series(V.rows[0],1,0), series(V.legacy,1,1),
                     series(early,1,2), line(early,.6)], "时间 (ms)", "轴矩 (pu)");
V.labels.forEach((v,i)=>el("which").add(new Option(v,i)));
el("which").value = 8;
function plotTrial(){
  const data = V.rows[+el("which").value], key = +el("signal").value;
  const curves = key===1 ? [line(data,.6),line(data,-.6)] : [series(data,3,1,true)];
  chart("trialPlot",[series(data,key,0), ...curves],"时间 (ms)", key===1?"轴矩 (pu)":"负载转速 (pu)");
  el("description").textContent = "绿色为原生端点，虚线为"+(key===1?"轴矩限值":"本拍目标")+
    "。"+(data.length<240?"第 "+data.length+" 拍拒绝，曲线终止。":"全程完成 240 拍。");
}
const choices = V.grid.filter(r=>r.tick===8);
for(let k=8;k<=18;k++) el("tick").add(new Option(k,k));
choices.forEach((r,i)=>{
  const title = (r.truth?"真状态":"旧估计")+" · "+(r.matched?"台架":"标称")+
    (r.queued?" · 在途 q,u,v,v":r.endpoints===3?" · 立即 u,v,v":" · 立即 u,v,v,v");
  el("basis").add(new Option(title,i));
});
el("tick").value = 14;
el("basis").value = choices.findIndex(r=>r.truth && r.matched && r.queued);
function showGrid(){
  const k = +el("tick").value, r=V.grid.filter(v=>v.tick===k)[+el("basis").value];
  const levels = [-1,-.5,0,.5,1];
  let html = "<caption>首个自由指令 u × 第二指令 v</caption><tr><th>u ＼ v</th>";
  levels.forEach(v=>{html+="<th>"+v+"</th>";});
  html+="</tr>";
  levels.forEach((u,i)=>{
    html+="<tr><th>"+u+"</th>";
    levels.forEach((v,j)=>{
      html+=r.pair_mask & (1<<(5*i+j)) ? '<td class="ok">可</td>' : '<td class="no">×</td>';
    });
    html+="</tr>";
  });
  el("mask").innerHTML=html;
  const count=r.feasible_pairs+" / 25 对可行。";
  const status=r.first_empty_stage?"第 "+r.first_empty_stage+" 个端点后已无可行对。":"";
  el("maskInfo").textContent=count+status+" 离散最优最小余量约 "+format(r.discrete_pu,7)+
    " pu。连续幅值最优余量下界约 "+format(r.lower_pu,7)+"，上界约 "+format(r.upper_pu,7)+
    " pu。下一端点轴矩范围 ["+format(r.first_min_pu,7)+", "+format(r.first_max_pu,7)+"] pu。"+
    (k===18?"拒绝拍仅有条件推算。":"");
}
["which","signal"].forEach(id=>el(id).onchange=plotTrial);
["tick","basis"].forEach(id=>el(id).onchange=showGrid);
plotTrial();
showGrid();
