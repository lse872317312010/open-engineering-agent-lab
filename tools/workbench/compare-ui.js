;(() => {
  const $ = id => document.getElementById('cmp-'+id)
  const data = window.OEALCompareData, sim = window.OEALStep
  const esc = value => String(value).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
  const types = {step:'电流指令',locked:'锁轴',motion:'带载旋转'}
  const waves = {step:'阶跃',pulse:'脉冲归零',reverse:'正负切换',sine:'正弦跟踪'}
  const colors = ['#00776c','#cd591e','#5360bd','#a02d70']
  const options = (pairs, current) => pairs.map(([id,label]) =>
    '<option value="'+esc(id)+'"'+(id===current?' selected':'')+'>'+esc(label)+'</option>').join('')
  let c, ids, field='iq_a', model, live=null, dispose, generation=0, panel=false, message=''
  const memory = new Map()
  function stop(){
    ++generation
    dispose?.()
    dispose=null
  }
  function use(next){
    if(c) memory.set(c.id,{ids,live,field,model})
    const old=memory.get(next.id)
    c=next
    ids=old?.ids || c.algorithms.slice(0,2)
    model=old?.model || ids[0]
    live=old?.live || null
    field=old?.field || (c.signals.some(s=>s.id===field)?field:'iq_a')
    if(!ids.includes(model)) model=ids[0]
    message=''
  }
  function paramRows(){
    return c.params.map(([k,v])=>[k,live && k==='Iq 给定' ? waves[live.kind]+' · '+live.amplitude+' A' : v])
  }
  function drawModel(){
    const title=data.algorithms[model]
    window.OEALCompareModel.mount($('diagram'),{
      algorithm:{id:model,label:title},condition:{...c,params:paramRows(),live},signals:c.signals,field,
      onSignal(id){
        if(!c.signals.some(s=>s.id===id))return
        field=id
        $('field').value=id
        drawPlot()
        $('plot').scrollIntoView({block:'nearest'})
      }
    })
  }
  function compute(){
    const signal=c.signals.find(s=>s.id===field)
    let reference=null
    const traces=ids.map(id=>{
      const row=sim.solve(c,live,id)
      const t=row.t,y=row[field]
      if(field==='iq_a')reference={t,y:row.iq_reference_a,label:'Iq 给定'}
      return {t,y,id,label:data.algorithms[id],source:'OEAL · 本地计算 · '+c.id+' · '+JSON.stringify(live),
        metrics:data.summarize(t,y,reference?.y)}
    })
    return {traces,reference,signal,unit:signal.unit}
  }
  async function drawPlot(){
    stop()
    const token=generation
    const host=$('plot')
    $('sources').replaceChildren()
    host.innerHTML='<p role="status">正在读取同工况的原始采样…</p>'
    try{
      const result=live?compute():await data.load(c.id,ids,field)
      if(token!==generation || !host.isConnected)return
      dispose=window.OEALComparePlot.mount(host,result)
      const records=result.traces.map(r=>{
        const status=(r.group==='observer_replay'?' · 观察回放':r.group==='holdout'?' · 留出验证':'')+
          (r.passed===false?' · 联合判定未通过':r.passed===true?' · 联合判定通过':'')
        return '<li><b>'+esc(r.label+status)+'</b> '+esc(r.source||'')+'</li>'
      }).join('')
      $('sources').innerHTML='<details><summary>数据来源与比较条件</summary><p>'+
        (live?'浏览器按固定电频的线性 SPMSM 模型重新计算。半周期电压保持，48 V 母线，超出线性范围时停止。仅供仿真比较。':
        '读取原始仿真归档，保留各自的采样时刻。相同目标与初态不保证所有策略均通过验收。')+
        '</p><ul>'+records+'</ul></details>'
    }catch(err){
      if(token!==generation)return
      host.replaceChildren()
      const alert=document.createElement('p')
      alert.setAttribute('role','alert');alert.textContent=err.message
      host.append(alert)
      const retry=document.createElement('button')
      retry.textContent=live?'恢复归档':'重新读取'
      retry.onclick=()=>{live=null;render()}
      host.append(retry)
    }
  }
  function help(){
    const b=$('help'),note=$('note')
    let timeout,locked=false
    function show(){
      clearTimeout(timeout)
      if(!b.isConnected)return
      if(!note.matches(':popover-open'))note.showPopover()
      const box=b.getBoundingClientRect(), below=innerHeight-box.bottom-15, above=box.top-15
      note.style.maxHeight=Math.max(90,above,below)+'px'
      note.style.left=Math.max(8,Math.min(innerWidth-note.offsetWidth-8,box.left-note.offsetWidth/2))+'px'
      note.style.top=(below>=note.offsetHeight || below>=above?box.bottom+5:box.top-note.offsetHeight-5)+'px'
      b.setAttribute('aria-expanded','true')
    }
    function leave(){
      clearTimeout(timeout)
      if(!locked)timeout=setTimeout(()=>note.hidePopover(),150)
    }
    b.onpointerenter=e=>{
      clearTimeout(timeout)
      if(e.pointerType==='mouse')timeout=setTimeout(show,200)
    }
    b.onpointerleave=note.onpointerleave=leave
    note.onpointerenter=()=>clearTimeout(timeout)
    b.onfocus=()=>{if(b.matches(':focus-visible'))show()}
    b.onblur=leave
    b.onclick=e=>{
      e.preventDefault()
      if(locked)note.hidePopover()
      else {locked=true;show()}
    }
    note.ontoggle=()=>{
      if(!note.matches(':popover-open')){locked=false;b.setAttribute('aria-expanded','false')}
    }
  }
  function editor(){
    if(c.kind!=='step')return
    const p={...(live||sim.defaults(c))}
    const input=(key,title,min,max,step)=>'<label>'+title+'<input required type="number" name="'+key+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+esc(p[key])+'"></label>'
    const form=$('form')
    form.innerHTML='<div class="cmp-fields"><label>Iq 激励<select name="kind">'+options(Object.entries(waves),p.kind)+'</select></label>'+
      input('amplitude','幅值 / A',.01,1,.01)+input('start','起点 / 拍',1,100,1)+input('end','切换 / 拍',2,158,1)+
      input('frequency','频率 / Hz',10,4000,1)+'</div><svg id="cmp-wave" viewBox="0 0 600 105" role="img" aria-label="共享电流给定预览"></svg>'+
      '<div class="cmp-fields">'+input('kp','PI · Kp / V·A⁻¹',.01,20,'any')+input('ki','PI · Ki / V·(A·s)⁻¹',1,10000,'any')+
      input('k','Hu · K',.01,.8,'any')+'<button type="submit" class="cmp-main">运行仿真</button><button type="button" id="cmp-reset">恢复归档</button><button type="button" id="cmp-save">保存到本机</button><button type="button" id="cmp-restore">载入设置</button></div>'+
      '<p id="cmp-hint" role="status"></p>'
    const el=k=>form.elements.namedItem(k)
    const wave=$('wave')
    const storageKey='oeal.current.v1.'+c.id
    $('save').onclick=()=>{
      if(!form.reportValidity())return
      try{
        localStorage.setItem(storageKey,JSON.stringify(p))
        $('hint').textContent='已在此浏览器保存本电频和电感下的参数。'
      }catch{$('hint').textContent='浏览器不允许本地存储。'}
    }
    $('restore').onclick=()=>{
      try{
        const saved=JSON.parse(localStorage.getItem(storageKey))
        if(!saved || !Object.hasOwn(waves,saved.kind))throw Error()
        for(const key of Object.keys(p))el(key).value=saved[key]
        preview()
        $('hint').textContent='已载入参数。点击运行仿真后应用到波形。'
      }catch{$('hint').textContent='此电频和电感下还没有保存的设置。'}
    }
    let drag
    wave.onpointerdown=e=>{
      drag=e.target.dataset.drag
      if(drag)wave.setPointerCapture(e.pointerId)
    }
    wave.onpointermove=e=>{
      if(!drag || !wave.hasPointerCapture(e.pointerId))return
      const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform(wave.getScreenCTM().inverse())
      const input=el(drag)
      const value=drag==='amplitude'?Math.round((46-pt.y)/37*100)/100:Math.round((pt.x-40)/3.4)
      input.value=Math.max(Number(input.min),Math.min(Number(input.max),value))
      preview()
    }
    wave.onlostpointercapture=()=>{drag=null}
    const preview=()=>{
      for(const key of Object.keys(p)) p[key]=key==='kind'?el(key).value:el(key).valueAsNumber
      const two=['pulse','reverse'].includes(p.kind)
      for(const key of ['frequency','end']){
        const disabled=key==='end'?!two:p.kind!=='sine'
        el(key).disabled=disabled
        el(key).parentElement.hidden=disabled
      }
      el('end').setCustomValidity(two && p.end<=p.start?'切换时刻须晚于起点':'')
      const valid=[...form.elements].every(x=>x.validity.valid)
      const coords=Array.from({length:160},(_,i)=>[40+3.4*i,46-37*sim.reference(p,i)])
      $('wave').innerHTML=valid?'<path stroke="#c9d6e2" d="M40 46H584"/><path fill="none" stroke="#00776c" stroke-width="2" d="M'+coords[0].join(' ')+coords.slice(1).map(([x,y])=>'H'+x+'V'+y).join('')+'"/><g fill="#496677" font-size="13"><text x="3" y="16">'+p.amplitude+'</text><text x="3" y="50">0 A</text><text x="39" y="100">0</text><text x="300" y="100">4 ms</text><text x="550" y="100">8 ms</text></g>':''
      if(valid){
        const handle=(key,x,y)=>'<circle data-drag="'+key+'" cx="'+x+'" cy="'+y+'" r="7" fill="#00776c" stroke="white" stroke-width="2" style="cursor:'+(key==='amplitude'?'ns':'ew')+'-resize"/>'
        wave.insertAdjacentHTML('beforeend',handle('start',40+3.4*p.start,46)+(two?handle('end',40+3.4*p.end,46):'')+handle('amplitude',563,46-37*p.amplitude))
      }
      $('hint').textContent='拖动圆点调节时刻和幅值，1 拍 = 50 μs。点击运行后更新波形。'
    }
    form.oninput=preview
    preview()
    form.onsubmit=e=>{
      e.preventDefault()
      live={...p}
      render()
    }
    $('reset').onclick=()=>{live=null;render()}
  }
  function render(){
    const root=$('root')
    if(!root)return
    const view=root.dataset.view==='model'
    root.innerHTML='<section class="cmp-config" aria-label="算法和共享工况">'+
      '<div class="cmp-line"><b>控制算法</b><div class="cmp-pills">'+Object.entries(data.algorithms).map(([id,label])=>{
        const i=ids.indexOf(id),ok=c.algorithms.includes(id)
        return '<button data-algo="'+id+'" aria-pressed="'+(i>=0)+'" '+(!ok?'disabled title="该工况尚未计算"':'')+
          ' style="--series:'+(colors[i]||'#607386')+'">'+(i>=0?'<i>'+String.fromCharCode(65+i)+'</i>':'')+label+'</button>'
      }).join('')+'</div><span class="cmp-muted">'+(live?'本地仿真 · '+waves[live.kind]+' '+live.amplitude+' A':c.kind==='step'?'归档 · 0.25 A 阶跃':'归档回放')+'</span></div>'+
      '<div class="cmp-line"><b>共享工况</b><div class="cmp-pills">'+Object.entries(types).map(([k,name])=>
        '<button data-kind="'+k+'" aria-pressed="'+(k===c.kind)+'">'+name+'</button>').join('')+'</div>'+
      '<div class="cmp-picker"><select id="cmp-case" aria-label="共同实验条件">'+options(data.cases.filter(x=>x.kind===c.kind).map(x=>[x.id,x.label.replace('阶跃 · ','')]),c.id)+'</select>'+
      '<button id="cmp-help" aria-label="查看共享工况" aria-expanded="false" aria-controls="cmp-note" popovertarget="cmp-note">ⓘ</button></div>'+
      '<div id="cmp-note" popover><strong>共享工况</strong><div class="cmp-strip">'+paramRows().map(([k,v])=>'<span>'+esc(k)+' <b>'+esc(v)+'</b></span>').join('')+'</div><p>仅启用具有相同输入、初态和模型的算法。未提供的组合尚未计算。</p></div>'+
      (c.kind==='step'?'<button id="cmp-edit" aria-expanded="'+panel+'">激励与整定</button>':'')+
      '<a class="cmp-link" href="#'+(view?'compare':'model')+'">'+(view?'返回算法对比':'查看算法框图')+'</a></div>'+
      '<div class="cmp-foot"><span role="status">'+esc(message)+'</span></div>'+
      (c.kind==='step' && panel?'<form id="cmp-form"></form>':'')+'</section>'+
      (view?'<section class="cmp-diagram"><div class="cmp-line"><b>算法模型</b><select id="cmp-model" aria-label="要展开的算法">'+options(ids.map(id=>[id,data.algorithms[id]]),model)+'</select></div><div id="cmp-diagram"></div></section>':'')+
      '<section class="cmp-results"><div class="cmp-line"><label>观测量 <select id="cmp-field">'+options(c.signals.map(s=>[s.id,s.label+' / '+s.unit]),field)+'</select></label>'+
      '<a href="#analysis/overlay/'+({step:'step',motion:'loaded',locked:'locked'}[c.kind])+'">原始实验库</a></div><div id="cmp-plot"></div><div id="cmp-sources"></div></section>'
    help()
    root.querySelectorAll('[data-algo]').forEach(btn=>btn.onclick=()=>{
      const id=btn.dataset.algo
      if(ids.length===1 && ids[0]===id){root.querySelector('.cmp-foot span').textContent='至少保留一个控制算法。';return}
      ids=ids.includes(id)?ids.filter(x=>x!==id):[...ids,id]
      if(!ids.includes(model))model=ids[0]
      message=''
      render()
      root.querySelector('[data-algo="'+id+'"]').focus({preventScroll:true})
    })
    root.querySelectorAll('[data-kind]').forEach(btn=>btn.onclick=()=>{
      if(c.kind===btn.dataset.kind)return
      use(data.cases.find(x=>x.kind===btn.dataset.kind))
      panel=false
      message=''
      render()
    })
    $('case').onchange=e=>{
      const keep=ids, last=c, prior=live
      use(data.cases.find(x=>x.id===e.target.value))
      if(prior && c.kind==='step' && !live){
        const defaults=sim.defaults(last)
        live={...prior}
        if(prior.kp===defaults.kp && prior.ki===defaults.ki){
          const {kp,ki}=sim.defaults(c)
          Object.assign(live,{kp,ki})
        }
      }
      const shared=keep.filter(id=>c.algorithms.includes(id))
      if(shared.length)ids=shared
      if(!ids.includes(model))model=ids[0]
      if(shared.length!==keep.length)message='缺少对应记录，已移除不可比较的算法。'
      render()
    }
    $('field').onchange=e=>{field=e.target.value;if(view)drawModel();drawPlot()}
    if($('edit'))$('edit').onclick=()=>{panel=!panel;render()}
    if($('form'))editor()
    if(view){
      $('model').onchange=e=>{model=e.target.value;drawModel()}
      drawModel()
    }
    drawPlot()
  }
  function open(page){
    if(!c)use(data.cases[0])
    document.getElementById('heading').textContent=page==='model'?'模型设计':'算法对比'
    document.getElementById('subtitle').textContent=page==='model'?'展开控制器，查看方程与参数，选择信号查看波形。':'选择控制算法，再用同一组输入比较响应。'
    document.getElementById('content').innerHTML='<div id="cmp-root" data-view="'+page+'"></div>'
    render()
  }
  window.OEALWorkspace={open,stop}
})()
