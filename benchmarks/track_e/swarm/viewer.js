"use strict";
const $ = id => document.getElementById(id);
const D = JSON.parse($("payload").textContent), P = D.paper;
$("payload").remove();
const esc = x => String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const json = x => JSON.stringify(x,null,2);
const num = (x,n=6) => x==null?"未恢复":typeof x==="number"?String(Number(x.toPrecision(n))):String(x);
const btn = (key,val,text,active=false) => '<button type="button" data-'+key+'="'+esc(val)+'"'+(active?' class="active"':'')+'>'+esc(text)+'</button>';
const opt = (val,text) => '<option value="'+esc(val)+'">'+esc(text)+'</option>';
const codeText = x => "<code>"+esc(x)+"</code>";
const badge = r => '<span class="badge '+esc(r.badge[0])+'">'+esc(r.badge[1])+"</span>";
const table = (labels,rows) => "<table><thead><tr>"+labels.map(s=>"<th>"+esc(s)+"</th>").join("")+"</tr></thead><tbody>"+rows.map(row=>"<tr>"+row.map(x=>"<td>"+x+"</td>").join("")+"</tr>").join("")+"</tbody></table>";
const metrics = [...P.metric_order,"current_limited_ticks","voltage_limited_ticks"];
const cache = new Map();
let key=P.first, sid=key+"."+P.channel, layer="trial", group="", ticket=0;
let sample=null, idx=0, lo=0, hi=0, axis=null;
const caseNow = () => D.cases[key], graph = () => caseNow().graph;
const signal = () => graph().signals[sid], nodes = () => graph().nodes;
const block = id => nodes().find(n=>n.id===id);
const component = () => block(signal().node_id);
const allSignals = () => Object.values(graph().signals);
const sigButton = id => btn("sig",id,graph().signals[id].label+" ["+graph().signals[id].unit+"]",id===sid);
const element = (id,html) => {$(id).innerHTML=html};
const display = (id,value) => {$(id).textContent=value};
const visible = (id,state) => {$(id).hidden=!state};
const list = rows => rows.join("");
const isInner = s => s.run.endsWith("_inner");
const stream = s => caseNow().traces[s.run];
const errorMessage = e => {display("alert","无法读取所选记录。"+String(e));visible("alert",true);document.body.dataset.state="error"};
async function unpack(encoded,expected) {
    if (!globalThis.DecompressionStream) throw Error("浏览器缺少 gzip 支持，请直接读取包内 CSV。");
    const binary=atob(encoded), bytes=new Uint8Array(binary.length);
    for(let i=0;i<bytes.length;i++) bytes[i]=binary.charCodeAt(i);
    const response=new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip")));
    const raw=new Uint8Array(await response.arrayBuffer());
    if (globalThis.crypto && crypto.subtle) {
        const digest=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",raw)),b=>b.toString(16).padStart(2,"0")).join("");
        if(digest!==expected) throw Error("SHA-256 校验失败");
    }
    return raw;
}
async function loadTrace(t) {
    const h=t.csv_sha256;
    if(cache.has(h)) return cache.get(h);
    const raw=await unpack(t.data,h);
    const lines=new TextDecoder().decode(raw).trimEnd().split(/\r?\n/);
    if(lines.shift()!==t.columns.join(",") || lines.length!==t.rows) throw Error("行数或列名不符");
    const channels=t.columns.map(()=>new Float64Array(lines.length));
    lines.forEach((line,i)=>{
        const fields=line.split(",");
        if(fields.length!==channels.length) throw Error("数据列数不符");
        fields.forEach((str,j)=>{const n=Number(str);if(!Number.isFinite(n)||!str)throw Error("非法数值");channels[j][i]=n});
    });
    cache.set(h,{channels,lines});
    while(cache.size>4) cache.delete(cache.keys().next().value);
    return {channels,lines};
}
async function download(id) {
    const result=id==="original", t=caseNow().traces[id];
    const raw=await unpack(result?D.result_gzip:t.data,result?D.result_sha256:t.csv_sha256);
    const url=URL.createObjectURL(new Blob([raw],{type:result?"application/json":"text/csv"}));
    const a=document.createElement("a");
    a.href=url;a.download=result?D.name+"-result.json":t.csv;
    document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
function init() {
    display("title",P.title+"　"+P.name);display("article",P.doi+" ↗");$("article").href=P.url;
    display("question",P.question);display("criterion",P.criterion);display("clock",P.clock);
    display("boundary",P.caveat);display("footer","OEAL native  /  "+D.pin+"  /  model_simulated  /  scientific_acceptance = not_evaluated");
    display("counts",Object.keys(D.cases).length+" 组 · "+D.rows.toLocaleString("en-US")+" 行 CSV"+(D.extra_current_rows?" · 另存 "+D.extra_current_rows.toLocaleString("en-US")+" 行内环 NPZ":""));
    element("run",list(Object.entries(D.cases).map(([k,r])=>opt(k,r.label+"　/　"+r.badge[1]))));
    element("sources",["description","source","assumptions","caveat"].map((k,i)=>"<h3>"+["执行范围","论文依据","合成设定","证据缺口"][i]+"</h3><p>"+esc(P[k])+"</p>").join(""));
    $("run").onchange=()=>selectRun($("run").value);
    $("signal").onchange=()=>choose($("signal").value);
    $("local").onchange=renderGraph;
    $("compare").onchange=()=>loadChart(true);
    $("cursor").oninput=()=>move(+$("cursor").value);
    $("index").onchange=()=>move(+$("index").value);
    $("back").onclick=()=>move(idx-1);$("forward").onclick=()=>move(idx+1);
    $("reset").onclick=()=>{if(sample){lo=0;hi=sample.tr.rows-1;move(idx)}};
    $("zoom").onclick=()=>{if(sample){
        const radius=Math.max(4,Math.ceil((hi-lo)/10));
        lo=Math.max(0,idx-radius);hi=Math.min(sample.tr.rows-1,idx+radius);move(idx);
    }};
    $("plot").onpointerdown=e=>{
        if(!sample||!axis)return;
        let p=(e.clientX-$("plot").getBoundingClientRect().left-axis.left)/axis.width;
        move(Math.round(lo+Math.min(1,Math.max(0,p))*(hi-lo)));
    };
    window.addEventListener("resize",draw);
    $("slice").addEventListener("keydown",e=>{
        if(e.key==="Enter"||e.key===" "){e.preventDefault();e.target.dispatchEvent(new MouseEvent("click",{bubbles:true}))}
    });
    document.addEventListener("click",e=>{
        const b=e.target.closest("button,g[data-sig],g[data-node]");if(!b)return;
        const a=b.dataset;
        if(a.layer) showLayer(a.layer);
        if(a.run) selectRun(a.run);
        if(a.sig) choose(a.sig);
        if(a.node) selectNode(a.node);
        if(a.group!==undefined){group=a.group;renderGraph()}
        if(a.download) download(a.download).catch(errorMessage);
        if(a.atom){const d=$(a.atom);d.open=true;d.scrollIntoView({block:"nearest"})}
    });
    refresh(false);
}
function showLayer(mode) {
    layer=mode;
    for(const id of ["graph","settings","trial"]) visible(id,layer===id);
    document.querySelectorAll("nav button").forEach(b=>{
        b.classList.toggle("active",b.dataset.layer===layer);
        b.setAttribute("aria-pressed",String(b.dataset.layer===layer));
    });
    if(layer==="trial")draw();
}
function selectRun(name) {
    const s=signal();
    key=name;group="";
    const next=allSignals().find(x=>x.label===s.label&&isInner(x)===isInner(s));
    sid=next?next.id:key+"."+P.channel;
    refresh(false);
}
function selectNode(id){
    const n=block(id);
    if(!n || !n.signals.length) return;
    group=n.group;
    const first=n.signals.find(k=>graph().signals[k].label!=="time_s")||n.signals[0];
    choose(n.signals.includes(sid)?sid:first);
}
function choose(id) {
    const previous=signal();
    sid=id;
    if(group)group=component().group;
    refresh(previous.run===signal().run);
}
function refresh(keep) {
    const r=caseNow(), s=signal(), n=component(), tr=stream(s);
    $("run").value=key;
    element("signal",list(allSignals().map(x=>opt(x.id,(D.name==="wang"?(isInner(x)?"内环 · ":"外环 · "):"")+x.label+" ["+x.unit+"]"))));
    $("signal").value=sid;
    $("status").className="badge "+r.badge[0];display("status",r.badge[1]);
    element("stats",list(metrics.map(m=>'<div class="stat"><small>'+esc(D.metrics[m][0])+'</small><strong>'+esc(num(r.metrics[m]))+'</strong><small>'+esc(D.metrics[m][1])+'</small></div>')));
    element("focus",btn("layer","graph",n.cn)+" → "+btn("layer","settings",s.label+" ["+s.unit+"]")+" → "+btn("layer","trial",tr.csv)+"<span>"+num(tr.period_s*1e6)+" µs</span>");
    renderGraph();renderSettings();renderExperiment();renderLinks();showLayer(layer);
    loadChart(keep);
}
function renderGraph(){
    const g=graph(), n=component(), s=signal();
    let path=[btn("group","","完整系统"),btn("group",n.group,n.group)];
    let p=n, parents=[];
    while(p.parent){p=block(p.parent);parents.unshift(btn("node",p.id,p.cn))}
    element("crumb",[...path,...parents,esc(n.cn)].join(" / "));
    const groups=[...new Set(nodes().map(x=>x.group))];
    element("blocks",list(groups.filter(k=>!group||k===group).map(k=>{
        const ns=nodes().filter(x=>x.group===k);
        return '<div class="block '+(k===n.group?"selected":"")+'"><button class="tag" data-group="'+esc(k)+'">'+esc(k)+"　↗</button>"+
            list(ns.map(x=>btn("node",x.id,(x.parent?"↳ ":"")+x.cn+" · "+x.signals.length,x.id===n.id)))+"</div>";
    })));
    visible("inactive",!!g.inactive.length);
    element("slice",flow(n,g.edges));
    display("inactive","未记录 · 观测器旁路。以下零占位不作实测或仿真状态绘图　"+g.inactive.map(x=>x.label).join("、"));
    element("port","<h3>"+esc(n.cn)+" · 记录端口</h3><div class='chips'>"+list(n.signals.map(sigButton))+"</div>"+
        '<div class="row">'+btn("layer","settings","看方程与源码")+btn("layer","trial","打开 "+s.label+" 波形")+"</div>");
    const es=g.edges.filter(e=>!$("local").checked||e.source===n.id||e.target===n.id);
    element("wire","<h3>有向连接 · "+es.length+"</h3>"+table(["来源","信号 → 接收端","接收模块"],es.map(e=>[
        btn("node",e.source,block(e.source).cn,e.source===n.id),sigButton(e.signal)+" →",
        btn("node",e.target,block(e.target).cn,e.target===n.id)])));
}
function flow(n,edges){
    const inlets=edges.filter(x=>x.target===n.id), outlets=edges.filter(x=>x.source===n.id);
    const h=14+44*Math.max(1,inlets.length,outlets.length);
    const box=(x,y,w,t,key,id,selected=false)=>{
        const bg=selected?"#006a68":key==="node"?"#e5efea":"#ffffff", ink=selected?"#fff":"#18373a";
        return '<g tabindex="0" role="button" aria-label="'+esc(t)+'" data-'+key+'="'+esc(id)+'"><rect x="'+x+'" y="'+(y-16)+'" width="'+w+'" height="32" rx="5" fill="'+bg+'" stroke="#aec4bf"/>'+
               '<text text-anchor="middle" x="'+(x+w/2)+'" y="'+(y+4)+'" fill="'+ink+'">'+esc(t)+'</text></g>';
    };
    const link=(e,i,all,input)=>{
        const y=h/2 + (i-(all.length-1)/2)*44, s=graph().signals[e.signal];
        const start=input?156:580,end=input?420:844;
        const neighbor=block(input?e.source:e.target);
        return '<path d="M '+start+' '+y+' H '+end+'" marker-end="url(#tip)" stroke="#547b76" stroke-width="1.5"/>'+
            box(input?3:848,y,149,neighbor.cn,"node",neighbor.id)+
            box(start+17,y,222,s.label+" ["+s.unit+"]","sig",s.id,s.id===sid);
    };
    if(!inlets.length&&!outlets.length)return "<small>本块仅记录状态，未声明外部连接。</small>";
    return '<svg viewBox="0 0 1000 '+h+'" aria-label="所选块的输入和输出">'+
        '<defs><marker id="tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0 L10 5 L0 10z" fill="#547b76"/></marker></defs>'+
        '<rect x="423" y="4" width="154" height="'+(h-8)+'" rx="6" fill="#d6ece7" stroke="#88afa6"/>'+
        list(inlets.map((e,i,all)=>link(e,i,all,true)))+list(outlets.map((e,i,all)=>link(e,i,all,false)))+
        box(426,h/2,148,n.cn,"node",n.id,true)+'</svg>';
}
function renderSettings() {
    const s=signal(), r=caseNow(), n=component();
    element("equations",'<div class="pair"><h2>'+esc(n.cn)+'</h2>'+btn("layer","trial","定位信号")+'</div>'+
        '<div class="muted">'+esc(n.label)+"　/　"+esc(n.source)+'</div><div class="formula">'+esc(n.equation)+"</div>"+
        (n.explanation?'<p class="note">'+esc(n.explanation)+'</p>':"")+
        (n.parameters.length?'<div class="scroll">'+table(["参数","数值","单位","角色"],n.parameters.map(x=>[esc(x.name),esc(x.value),esc(x.unit),esc(x.role)]))+"</div>":"<p class='muted'>此模块没有单列增益。完整运行输入见下方。</p>")+
        '<div class="chips">'+list(n.signals.map(sigButton))+"</div>");
    const refs=Array.from(new Set([...n.code,...(n.drive?D.atoms.map(x=>x[2]):[])]));
    element("atoms",n.drive?"<h3>电流环执行顺序</h3><p class='muted'>clip₂ 是保方向的二维径向限幅。指令限幅不约束测得电流的瞬时峰值。下列内部运算可查源码，只有记录端口可绘图。</p><div class='scroll'>"+
        table(["顺序","运算","对应源码"],D.atoms.map((a,i)=>[String(i+1),codeText(a[1]),btn("atom","ref-"+refs.indexOf(a[2]),a[0])]))+"</div>":"");
    element("code","<h3>实现位置</h3>"+list(refs.map((ref,i)=>{
        const x=D.code[ref];
        const path=x.url?'<a href="'+esc(x.url)+'" target="_blank" rel="noreferrer">'+codeText(x.path)+'</a>':codeText(x.path)+" · 补丁新增，摘录如下";
        return '<details id="ref-'+i+'"><summary>'+esc(x.function)+" · "+esc(x.path.split("/").pop())+" L"+x.start+"–"+x.end+'</summary>'+path+'<div class="mono">SHA-256 '+esc(x.sha256)+'</div><pre class="source">'+esc(x.text)+"</pre></details>";
    })));
    display("timing",s.label+"  /  "+s.epoch+"　"+P.clock);
    element("inputs","<h3>"+esc(r.label)+"</h3>"+codeText("common_inputs_sha256  "+r.common_inputs_sha256)+
        "<pre>"+esc(json(r.inputs))+"</pre><p class='muted'>数值以键名后缀或原始配置的单位为准。未记录的内部状态、未报告的参数范围均未知。</p>");
}
function renderExperiment() {
    const r=caseNow(), s=signal(), tr=stream(s);
    let note="";
    if(D.name==="kahsay")note=" 直接状态反馈将真实轴转矩作为反馈值，其零估计误差来自定义。";
    if(D.name==="wang")note=" 真实角度残差由 50 µs 内环实际角度计算。residual_rad 来自每 1 ms 的量化采集。正常运行仅指未触发限幅和保护。";
    display("criterion",P.criterion+note+" 限幅计数仅用有效电流拍。");
    display("chartHeading",s.label+" ["+s.unit+"]");
    element("quick",list(P.focus.map(label=>allSignals().find(x=>x.label===label)).filter(Boolean).map(x=>sigButton(x.id))));
    const entries=Object.entries(D.cases);
    element("all",table(["工况","边界",...metrics.map(m=>D.metrics[m].join(" / "))],entries.map(([k,x])=>[btn("run",k,x.label,key===k),badge(x),...metrics.map(m=>esc(num(x.metrics[m])))])));
    $("all").querySelectorAll("tbody tr").forEach((e,i)=>e.classList.toggle("here",entries[i][0]===key));
    display("details",json({id:key,metrics:r.metrics,endpoint:r.endpoint,terminal:r.terminal,checks:r.checks,comparison:r.comparison,matched:r.matched}));
    display("sampling",tr.csv+"  /  "+tr.rows.toLocaleString("en-US")+" 行 · 每 "+num(tr.period_s*1e6)+" µs 记录　"+s.epoch+"。折线只连接相邻记录点，游标读取原始采样行。");
}
function renderLinks() {
    const r=caseNow(), base="../evidence/"+D.name+"/"+(r.collection||""), ledger="ledger/"+r.ledger+".json";
    element("downloads",list(Object.entries(r.traces).map(([k,t])=>btn("download",k,t.csv)))+btn("download","original","结果 JSON")+
        '<a class="btn" href="'+esc(D.name)+'-inputs.json" download>冻结输入</a>'+
        '<a class="btn" href="'+esc(base+ledger)+'" download>原始账本</a>'+
        (r.inner?'<a class="btn" href="'+esc(base+r.inner.npz)+'" download>50 µs 内环 NPZ</a>':""));
    const commands="PYTHONPATH=src:.:tests python benchmarks/track_e/swarm/"+D.name+"/closed/run.py --output /tmp/fresh-"+D.name;
    display("identity",json({id:key,doi:P.doi,base:D.pin,run:commands,verify:commands+" --verify",result_sha256:D.result_sha256,
        inputs_sha256:D.inputs_sha256,ledger_object_sha256:r.ledger,raw_sha256:D.raw_sha256,trace_files:Object.values(r.traces).map(({data,...rest})=>rest),
        inner:r.inner,matching_fixture_sha256:r.common_inputs_sha256}));
}
async function loadChart(keep) {
    const version=++ticket, s=signal(), r=caseNow(), tr=stream(s), peer=D.cases[r.pair];
    const other=Object.values(peer.graph.signals).find(x=>x.label===s.label && x.unit===s.unit && isInner(x)===isInner(s));
    const compare=$("compare").checked && other;
    $("compare").disabled=!other;
    const keepIndex=keep?idx:0, oldLo=lo, oldHi=hi;
    document.body.dataset.state="loading";visible("alert",false);sample=null;
    display("legend","读取本地记录…");display("reading","");display("paired","");display("rowValues","");
    display("compareMetrics","");
    $("plot").getContext("2d").clearRect(0,0,$("plot").width,$("plot").height);
    try {
        const [a,b]=await Promise.all([loadTrace(tr),compare?loadTrace(peer.traces[other.run]):null]);
        if(version!==ticket)return;
        const curves=[{name:r.label,color:"#006a68",values:a.channels[s.index],source:a,index:s.index}];
        if(b)curves.push({name:peer.label,color:"#b64c1c",values:b.channels[other.index],source:b,index:other.index});
        const ref=tr.columns.indexOf(P.reference);
        if(["load_speed_rad_s","motor_speed_rad_s","motor_actual_rad_s","angle_rad"].includes(s.label)&&ref>=0&&tr.units[ref]===s.unit){
            curves.push({name:P.reference,color:"#24559a",values:a.channels[ref],source:a,index:ref,ref:true});
        }
        sample={a,tr,s,curves};
        lo=keep?oldLo:0;hi=keep?oldHi:tr.rows-1;
        if(hi<1||hi>=tr.rows||lo>=hi){lo=0;hi=tr.rows-1}
        element("legend",list(curves.map(x=>'<span><i style="border-color:'+x.color+(x.ref?';border-top-style:dashed':'')+'"></i>'+esc(x.name)+"</span>")));
        const complete=r.matched.every(x=>x.full_horizon);
        const score=r.comparison;
        element("compareMetrics",table([complete?"同窗口指标":"仅共同前缀",r.label,peer.label],
            Object.keys(score.selected).map(k=>[esc(D.metrics[k].join(" / ")),esc(num(score.selected[k])),esc(num(score.comparator[k]))])));
        $("paired").className="note"+(complete?"":" danger");
        display("paired","配对基准　"+peer.label+"。硬件配置、时刻与外部输入已核对。"+
            (complete?"覆盖相同窗口。":"观测器保护触发，仅比较共同前缀（外环 "+r.matched[0].rows+" 行，内环 "+r.matched[1].rows+" 行）。后续没有样本。")+
            (other?"":"该对照没有同名同单位的记录端口，未叠加曲线。"));
        $("cursor").max=$("index").max=tr.rows-1;
        move(keepIndex);
        document.body.dataset.state="ready";
    }catch(e){if(version===ticket)errorMessage(e)}
}
function move(i) {
    if(!sample||!Number.isFinite(i))return;
    const {a,tr,curves,s}=sample;
    idx=Math.min(tr.rows-1,Math.max(0,Math.round(i)));
    if(idx<lo||idx>hi){lo=0;hi=tr.rows-1}
    $("index").value=$("cursor").value=idx;
    $("back").disabled=!idx;$("forward").disabled=idx===tr.rows-1;
    const fields=a.lines[idx].split(",");
    element("reading","<span><small>采样时刻 / s</small><br><b>"+esc(fields[0])+"</b></span>"+
        list(curves.map(c=>'<span><small style="color:'+c.color+'">'+esc(c.name+" / "+s.unit)+"</small><br><b>"+esc(c.source.lines[idx].split(",")[c.index])+"</b></span>")));
    element("rowValues",table(["字段","原始值","单位"],tr.columns.map((col,j)=>{
        const id=s.run+"."+col, active=graph().signals[id];
        return [active?btn("sig",id,col,id===sid):esc(col+" (旁路占位)"),esc(fields[j]),esc(tr.units[j])];
    })));
    draw();
}
function draw(){
    if(!sample||layer!=="trial")return;
    const canvas=$("plot"), w=canvas.clientWidth,h=canvas.clientHeight;
    if(!w||!h)return;
    const dpr=window.devicePixelRatio||1;
    canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    const g=canvas.getContext("2d");g.scale(dpr,dpr);
    const {a,curves}=sample, t=a.channels[0];
    const left=w<540?63:79,right=w-16,top=17,bottom=h-32;
    axis={left,width:right-left};
    let min=Infinity,max=-Infinity;
    for(const c of curves)for(let i=lo;i<=hi;i++){const v=c.values[i];min=Math.min(min,v);max=Math.max(max,v)}
    let margin=(max-min)*.065 || Math.max(1,Math.abs(max))*.06;min-=margin;max+=margin;
    const x=i=>left+(right-left)*(t[i]-t[lo])/(t[hi]-t[lo]),y=v=>bottom-(bottom-top)*(v-min)/(max-min);
    const line=(x0,y0,x1,y1,color)=>{g.lineWidth=1;g.strokeStyle=color;g.beginPath();g.moveTo(x0,y0);g.lineTo(x1,y1);g.stroke()};
    g.font=(w<540?"10":"12")+"px ui-monospace,monospace";g.fillStyle="#53666a";g.textAlign="right";
    for(let i=0;i<=4;i++){
        const v=min+(max-min)*i/4;
        line(left,y(v),right,y(v),"#dbe4e0");
        g.fillText(num(v,4),left-6,y(v)+4,left-8);
    }
    const n=w<540?3:6;
    for(let i=0;i<=n;i++){
        const j=Math.round(lo+i*(hi-lo)/n);
        g.textAlign=i===0?"left":i===n?"right":"center";
        g.fillText(num(1000*t[j],7)+(i===n?" ms":""),x(j),bottom+19,(right-left)/n);
    }
    for(const c of [...curves].reverse()){
        g.setLineDash(c.ref?[5,4]:[]);g.strokeStyle=c.color;g.lineWidth=c.ref?1.4:1.9;
        g.beginPath();g.moveTo(x(lo),y(c.values[lo]));
        for(let i=lo+1;i<=hi;i++)g.lineTo(x(i),y(c.values[i]));
        g.stroke();
    }
    g.setLineDash([]);line(x(idx),top,x(idx),bottom,"#172f36");
    for(const c of curves){g.fillStyle=c.color;g.beginPath();g.arc(x(idx),y(c.values[idx]),3.7,0,Math.PI*2);g.fill()}
}
init();
