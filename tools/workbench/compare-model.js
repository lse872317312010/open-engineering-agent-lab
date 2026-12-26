/* OEAL model explorer. Source anchors follow the immutable revisions in
   prepare_control.py and prepare_motor.py. All values use the selected case. */
;(() => {
  const lab = 'https://github.com/lse872317312010/open-engineering-agent-lab/blob/'
  const step = lab + 'efdba38bba9c462304f4f2969c6c83f326613100/'
  const field = lab + '328bb082d02153bd6e6d460191e624ae0bd8dd36/'
  const hu = step + 'benchmarks/reproduce_hu_fscd.py'
  const loop = field + 'benchmarks/hu_recovery/run.py'
  const motion = field + 'experiments/hu_motion/drive.py'
  const locked = field + 'benchmarks/hu_field/simulate.py'
  const piSource = step + 'src/oeal/current_control.py#L69'
  const fmt = v => Number.isFinite(+v) ? String(+Number(v).toPrecision(6)) : '—'

  function blocks(id, c) {
    const pi = id === 'pi', moving = c.kind === 'motion', synthetic = c.kind === 'step'
    const live = c.live
    const excitation = {step:'阶跃',pulse:'脉冲',reverse:'反向切换',sine:'正弦'}[live?.kind]
    const source = synthetic ? hu + '#L151' : moving ? motion + '#L207' : locked + '#L105'
    const inputs = [
      '指令误差', 'e[k] = i*[k] − i[k]', '在 dq 坐标系中，将目标电流减去同一采样时刻的反馈。控制器用复数 i = id + j iq 表示两轴电流。',
      [['控制周期','50 µs'], ['激励', live ? excitation : synthetic ? '0.25 ms 后阶跃' : '0.25–2.25 ms 脉冲'],
        ['q 轴目标幅值',fmt(live?.amplitude ?? (synthetic ? 0.25 : c.target))+' A']],
      source,
    ]
    // Nominal q-channel cutoff matching at the two published speeds, before L scaling.
    const gains = +c.hz === 125 ? [6.351687967062311, 2381.8829876483665] : [7.773563362830494, 2915.086261061435]
    const controller = pi ? [
      '解耦 PI', 'z′ = z + Ki Ts e\nu = Kp e + z′ + u₀ + j ωₑ L₀ i',
      '每拍先积分，再叠加比例项、平衡电压和交叉耦合前馈。两轴共用增益。' + (live ? '' : '在标称对象上匹配 Hu 的 q 轴 −3 dB 频点后，电感偏差试验保持增益不变。'),
      [['Kp',fmt(live?.kp ?? gains[0])+' V/A'],['Ki',fmt(live?.ki ?? gains[1])+' V/(A·s)'],['名义 L₀','0.8 mH']], hu+'#L155-L164',
    ] : [
      'Hu 双指令', 'x[k] = x[k−1] + G (e[k] − g e[k−1])\nu₁ = u₀ + a x[k] + b x[k−1]\nu₂ = u₀ + c x[k] + d x[k−1]',
      '用当前误差和上一拍误差更新记忆量 x，一次生成两条电压指令。g 为名义离散状态系数，G 为归一化增益。' +
        (synthetic ? 'a 至 d 由名义模型与延迟确定。' : '上式采用未缩放记忆量。公开电机代码将 x 乘以 Ts 保存，再在输出时除以 Ts。'),
      [['增益 K',fmt(live?.k ?? 0.4)],['名义 L₀',synthetic?'0.8 mH':'1.35 mH'],['更新频率','20 kHz']],
      synthetic ? hu+'#L165-L170' : loop+'#L135-L148',
    ]
    const stages = {
      pi: ['矢量限幅','v = u · min(1, Umax / ‖u‖)\nz[k+1] = z′ + β (v − u)',
        '超出电压圆时按比例缩小两个分量，再用限幅残差回算积分状态。零输入保持为零。',
        [['电压上限','48/√3 V'],['参考限流','10 A']],piSource],
      hu_dual: ['双字时序','前半拍 u₂[k−1]  ｜  后半拍 u₁[k]',
        '每拍开始先执行上一拍排队的第二条指令，再切换到本拍的第一条指令。本拍的第二条留给下一周期。',
        [['半周期','25 µs'],['每拍指令数','2']],synthetic ? hu+'#L171-L178' : loop+'#L188-L203'],
      hu_tracking: ['双字回算','Δx ∝ g₁* (v₁ − u₁) + g₂* (v₂ − u₂)',
        '将两条指令的限幅误差按相应增益的共轭加权，回算下一拍的记忆量。已发出的两条指令保持原时序。',
        [['回算对象','控制器记忆量'],['周期','50 µs']],loop+'#L140-L148'],
      hu_return_edge: ['撤回归零','撤回 ∧（脉冲曾限幅 ∨ 撤回沿限幅）',
        '满足条件后，考虑已排队的指令，搜索可行的归零时域并清除控制器记忆。只在触发时进入归零分支。',
        [['归零带','‖i‖ ≤ 0.05 A'],['恢复目标','2 ms 内']],loop+'#L188-L203'],
      hu_bias_return: ['偏置归零','u₀′ = limit(u₀ + Δû)',
        '由上一周期的预计电流与新采样电流估计等效电压偏差。脉冲期间沿用双指令，触发归零后修正平衡电压。',
        [['滤波时间常数','0.30 ms'],['偏置上限','4 V']],motion+'#L143-L174'],
    }
    const plant = synthetic ? [
      '电机模型', 'v = R i + L di/dt + j ωₑ (L i + ψf)',
      '恒定电频率的合成表贴式永磁同步电机。按静止坐标系保持电压，实际 L 随工况变化，控制器仍使用名义值。',
      [['实际 L',fmt(0.8*(c.scale??1))+' mH'],['定子电阻','0.30 Ω'],['磁链','3 mWb'],['直流母线','48 V']],hu+'#L171-L199',
    ] : moving ? [
      '带载电机','J dωₘ/dt = Tₑ − Tᴸ − B ωₘ',
      'SPMSM_001 查表获得转矩和磁链。轴速由机械方程推进，直流母线与温度参与反馈。此处没有速度闭环。',
      [['转动惯量','0.002 kg·m²'],['极对数','4'],['电源','10.8 V']],motion+'#L176',
    ] : [
      '锁轴电机','ωₘ = 0　·　dψαβ/dt = vαβ − R iαβ',
      '固定机械角度，从 SPMSM_001 的电磁场表读取磁链与转矩。曲线采用场积分时钟，采样间隔可能小于控制周期。',
      [['定子电阻','0.34716 Ω'],['母线','10.8 V'],['极对数','4']],locked+'#L54-L104',
    ]
    if(pi && synthetic) stages.pi=['电压校验与延迟','u₁ = u₂ = u　·　前半拍 u₂[k−1] → 后半拍 u₁[k]',
      '电压余量等于母线线性上限减去指令幅值。本地求解器在越界时停止，因此不会产生饱和段的积分回算波形。',
      [['电压上限','48/√3 V'],['半周期','25 µs']],hu+'#L155-L178']
    return [inputs,controller,stages[id],plant]
  }

  function mount(element,{algorithm,condition,signals=condition.signals||[],onSignal,field}) {
    const id = algorithm.id || algorithm
    const parts = blocks(id,condition)
    const root = document.createElement('div')
    element.replaceChildren(root)
    root.className = 'ocm'
    if (parts.some(part=>!part)) {
      root.textContent = '该算法尚未提供可追溯的模型视图。'
      return
    }
    function node(parent,tag,cls,text) {
      const n = document.createElement(tag)
      n.className = cls
      if (text != null) n.textContent = text
      if (tag === 'button') n.type = 'button'
      parent.append(n)
      return n
    }
    const heading = node(root,'div','ocm-title')
    node(heading,'strong','',algorithm.label || id)
    node(heading,'span','',condition.label)
    const c=condition, stepCase=c.kind==='step', moving=c.kind==='motion', pi=id==='pi'
    const recovery=['hu_return_edge','hu_bias_return'].includes(id), bias=id==='hu_bias_return'
    const tune=c.live || (stepCase && window.OEALStep.defaults(c))
    const ports=new Map()
    function port(key,name,unit,value) {ports.set(key,{key,name,unit,value})}
    function pair(key,name,unit='V') {
      port(key+'d',name+' d',unit)
      port(key+'q',name+' q',unit)
      return [key+'d',key+'q']
    }
    for(const s of signals) port(s.id,s.label,s.unit)
    port('idRef','Id*','A',0)
    port('iq_reference_a','Iq*','A')
    port('id_a','Id','A')
    port('iq_a','Iq','A')
    const current=['id_a','iq_a'], error=pair('err','误差 e','A')
    const eq=pair('eq','平衡电压 u₀'), carry=pair('carry','排队 u₂[k−1]')
    const cmd=[...pair('u1','指令 u₁'),...pair('u2','指令 u₂')]
    const memory=pair(pi?'oldz':'oldx',pi?'积分 z[k−1]':'记忆 Ts·x[k−1]')
    const updated=pair(pi?'z':'x',pi?'积分 z′':'记忆 Ts·x[k]')
    const prev=pi?[]:pair('prev','上拍误差','A')
    port('ts','采样周期','µs',50)
    port('bus_v','Udc','V',moving?undefined:stepCase?48:10.8)
    port('limit','电压上限','V')
    port('margin','电压余量','V')
    port('w','ωₑ','rad/s',stepCase?2*Math.PI*c.hz:moving?undefined:0)
    port('L0','L₀','mH',stepCase?.8:1.35)
    port('Kp','Kp','V/A',tune?.kp)
    port('Ki','Ki','V/(A·s)',tune?.ki)
    port('K','Hu 增益 K','',tune?.k??.4)
    port('L','实际 L','mH',.8*c.scale)
    port('R','相电阻','Ω',stepCase?.3:moving?undefined:.34716)
    port('flux','永磁磁链','mWb',3)
    port('load','负载转矩','N·m',c.load)
    port('dead','死区','ns',c.deadtime)
    port('J','惯量','kg·m²',.002)
    port('p','极对数','',4)
    port('theta0','初始角','°',c.angle)
    port('temp0','初温','°C',c.temperature)
    port('supply','电源','V',10.8)
    port('speed0','初始轴速','rad/s',c.speed)
    port('refine','积分细化 n','',c.refinement)
    port('release','已撤回','')
    port('clip','脉冲曾限幅','')
    port('reason','触发原因码','')
    port('horizon','归零时域','拍')
    port('beta','跟踪系数 β','')
    port('tau','观测时间常数','ms',.3)
    port('biasMax','偏差上限','V',4)
    port('torque_nm','电磁转矩','N·m')
    port('gap_radial_t','径向磁密','T')
    port('gap_tangent_t','切向磁密','T')
    port('winding_c','绕组温度','°C')
    port('case_c','壳体温度','°C')
    port('copper_loss_w','铜损','W')
    const mechanics=['rotor_angle_rad','speed_rad_s']
    const fieldOut=['torque_nm','gap_radial_t','gap_tangent_t']
    const thermal=['winding_c','case_c','copper_loss_w']
    const inverter=moving ? [1,2].flatMap(i=>['a','b','c'].map(axis=>{
      const key='pwm'+i+axis
      port(key,'比较值 '+i+axis,'计数')
      return key
    })) : []
    const phases=moving?['a','b','c'].map(axis=>{
      port('i'+axis,'相电流 i'+axis,'A')
      return 'i'+axis
    }):[]
    port('alpha','施加电压 α','V')
    port('betaV','施加电压 β','V')
    const lockedOutputs=[]
    if(c.kind==='locked'){
      for(const axis of ['d','q'])port('applied_'+axis,'施加电压 '+axis,'V')
      for(const axis of ['a','b','c'])port('duty_'+axis,'占空比 '+axis,'')
      lockedOutputs.push('applied_d','applied_q','duty_a','duty_b','duty_c')
    }
    for(const axis of ['a','b','c'])port('compare_'+axis,'装载值 '+axis,'计数')
    const actuation=stepCase?[...carry,...cmd.slice(0,2)]:moving?[...inverter,'compare_a','compare_b','compare_c','alpha','betaV']:lockedOutputs
    const residual=pi||id==='hu_dual'?[]:[...pair('dv1','限幅残差 Δu₁'),...pair('dv2','限幅残差 Δu₂')]
    const io=[
      [['idRef','iq_reference_a',...current,'ts'],error],
      [[...error,...prev,...memory,...eq,'w','L0','ts',...(pi?['Kp','Ki',...current]:['K'])],
       [...cmd,...updated,...(pi?[...pair('prop','比例项'),...pair('cross','交叉解耦')]:[])]],
      [[...cmd,...carry,'bus_v','limit',...(moving?[...mechanics,'p','dead']:[]),
        ...(residual.length?['beta',...updated]:[]),
        ...(recovery?[...current,'release','clip',...eq]:[]),
        ...(bias?[...pair('pred','预测电流','A'),'tau','biasMax']:[])],
       [...actuation,'margin',...residual,...(residual.length?pair('corr','回算后记忆'):[]),
        ...(recovery?['reason','horizon',...pair('ret1','归零 u₁'),...pair('ret2','归零 u₂')]:[]),
        ...(bias?[...pair('bias','估计偏差'),...pair('beq','修正平衡电压')]:[])]],
      [[...actuation,...(stepCase?['w','L','R','flux','ts']:['theta0','p','R','refine']),
        ...(moving?['speed0','load','J','temp0','supply','dead']:[])],
       [...current,...(stepCase?pair('next','下拍电流','A'):fieldOut),
        ...(moving?[...mechanics,'bus_v',...phases,...thermal]:stepCase?[]:['flux_d_wb','flux_q_wb'])]]
    ]
    if(moving){
      for(const [key,name,unit] of [
        ['cmd','开关指令',''],['blank','消隐掩码',''],['rails','桥臂状态',''],
        ['bridge_a','桥电流','A'],['source_a','电源电流','A'],['sink_a','吸收电流','A'],
        ['flux_alpha_wb','α 磁链','Wb'],['flux_beta_wb','β 磁链','Wb']
      ])port(key,name,unit)
      io[2][1].push('cmd','blank','rails','bridge_a')
      io[3][1].push('source_a','sink_a','flux_alpha_wb','flux_beta_wb')
    }
    const labels=[
      ['Id* · Iq*','Id · Iq','ed · eq'],
      [pi?'e · z⁻ · i':'e · e⁻ · x⁻',pi?'Kp · Ki · ωₑ · L₀ · u₀':'K · ωₑ · L₀ · u₀',pi?'u₁ = u₂ · z′':'u₁ · u₂ · x'],
      ['u₁ · u₂ · u₂⁻',moving?'Udc · θ · ω · 死区':'Udc · Umax',stepCase?'u₂⁻ → u₁':moving?'PWM abc · Uαβ':'占空比 · Udq'],
      [stepCase?'Udq · ωₑ':moving?'Uαβ · θ':'Udq · θ',stepCase?'R · L · ψf':moving?'Tᴸ · J · T₀':'R · p · ω = 0',stepCase?'Id · Iq':moving?'Idq · θ · ω · Udc':'Idq · ψdq · Tₑ']
    ]
    const flow=node(root,'div','ocm-flow')
    const strip=node(flow,'div','ocm-nodes')
    const actions=parts.map(([title,,desc],i)=>{
      const b=node(strip,'button','ocm-box')
      node(b,'strong','',title)
      node(b,'span','','→ '+labels[i][0])
      node(b,'span','',labels[i][1])
      node(b,'span','ocm-out',labels[i][2]+' →')
      b.title=desc
      b.onclick=()=>select(i)
      return b
    })
    node(flow,'div','ocm-loop','←　采样反馈　Id · Iq'+(moving?' · θₘ · ωₘ · Udc':'')+'　←')
    const bar=node(root,'div','ocm-head')
    const label=node(bar,'strong','')
    const source=node(bar,'a','',c.live?'基准源码':'实验源码')
    source.target='_blank'
    source.rel='noopener noreferrer'
    const grid=node(root,'div','ocm-grid')
    const scope=node(root,'div','ocm-scope')
    const info=node(scope,'div','ocm-head')
    const reading=node(info,'strong','')
    const clock=node(info,'span','')
    const edgeButton=node(info,'button','ocm-edge','开关沿记录')
    edgeButton.hidden=true
    const canvas=node(scope,'canvas','')
    const slider=node(scope,'input','')
    slider.type='range'
    slider.min=0
    slider.setAttribute('aria-label','采样时刻')
    const hint=node(scope,'div','ocm-caption','正在读取端口…')
    const body=node(root,'section','ocm-detail')
    root.insertBefore(scope,grid)
    let row={}, cursor=0, chosen=field, active=1, edge=false, cells=[]
    function value(key){
      const p=ports.get(key), v=row[key]?.[cursor]??p.value
      return v==null?'—':fmt(v)+(p.unit?' '+p.unit:'')
    }
    function paint(){
      const p=ports.get(chosen), y=row[chosen]
      rawMenu.value=chosen.startsWith('raw_')?chosen:''
      reading.textContent=p.name+'　'+value(chosen)
      clock.textContent=row.t?'#'+cursor+'　'+fmt(row.t[cursor]*1000)+' ms':''
      cells.forEach(([key,b,out])=>{
        out.textContent=value(key)
        b.setAttribute('aria-pressed',String(key===chosen))
      })
      canvas.hidden=!y
      if(!y)return
      const w=canvas.width=Math.max(280,canvas.clientWidth*2),h=canvas.height=130
      const ctx=canvas.getContext('2d'),t=row.t
      let lo=Infinity,hi=-Infinity
      for(const v of y){if(!Number.isFinite(v))continue;lo=Math.min(lo,v);hi=Math.max(hi,v)}
      const x=i=>6+(w-12)*(t[i]-t[0])/(t.at(-1)-t[0])
      const z=i=>hi===lo?h/2:10+(h-20)*(hi-y[i])/(hi-lo)
      ctx.lineWidth=3
      ctx.strokeStyle='#08796c'
      ctx.beginPath()
      for(let i=0;i<t.length;i++)ctx.lineTo(x(i),z(i))
      ctx.stroke()
      ctx.strokeStyle='#ce581e'
      ctx.beginPath();ctx.moveTo(x(cursor),0);ctx.lineTo(x(cursor),h);ctx.stroke()
      if(!Number.isFinite(y[cursor]))return
      ctx.fillStyle=ctx.strokeStyle
      ctx.beginPath();ctx.arc(x(cursor),z(cursor),6,0,7);ctx.fill()
    }
    slider.oninput=()=>{cursor=+slider.value;paint()}
    canvas.onclick=e=>{
      const t=row.t,target=t[0]+(t.at(-1)-t[0])*e.offsetX/canvas.clientWidth
      cursor=t.reduce((best,v,i)=>Math.abs(v-target)<Math.abs(t[best]-target)?i:best,0)
      slider.value=cursor
      paint()
    }
    function select(i){
      active=i
      actions.forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)))
      const [title,formula,desc,values,url]=parts[i]
      label.textContent=title+' · 端口'
      source.href=url
      grid.replaceChildren()
      cells=[]
      io[i].forEach((keys,index)=>{
        const col=node(grid,'div','ocm-bank')
        node(col,'b','',(index?'输出 →':'→ 输入')+'　'+keys.length)
        for(const key of keys){
          const p=ports.get(key), y=row[key]
          const b=node(col,'button','ocm-port'+(y?' ocm-wire':''))
          node(b,'span','',p.name)
          const out=node(b,'span','')
          const status=y?'查看波形':p.value!=null?'固定参数':'当前记录未提供'
          b.title=[p.name,p.unit,status].filter(Boolean).join(' · ')
          b.dataset.port=key
          b.disabled=!y
          if(!y&&p.value==null)node(b,'small','',p.unit||'状态')
          b.onclick=()=>{
            chosen=key
            paint()
            if(mode==='main'&&signals.some(s=>s.id===key))onSignal(key)
          }
          cells.push([key,b,out])
        }
      })
      body.replaceChildren()
      node(body,'div','ocm-eq',formula)
      node(body,'div','ocm-desc',desc)
      const list=node(body,'dl','ocm-values')
      for(const [k,v] of values){
        const pair=node(list,'div','')
        node(pair,'dt','',k)
        node(pair,'dd','',v)
      }
      const details=node(body,'details','ocm-more')
      node(details,'summary','','共同工况')
      for(const [k,v] of c.params)node(details,'div','',k+'　'+v)
      if(!io[i].flat().includes(chosen)||!row[chosen])
        chosen=[...io[i][1],...io[i][0]].find(key=>row[key])||io[i][0][0]
      paint()
    }
    let records,mode='main'
    const modes=node(info,'select','')
    modes.setAttribute('aria-label','端口时钟')
    modes.hidden=true
    const rawMenu=node(scope,'select','')
    rawMenu.setAttribute('aria-label','全部原始通道')
    rawMenu.hidden=true
    rawMenu.onchange=()=>{if(rawMenu.value){chosen=rawMenu.value;paint()}}
    modes.onchange=()=>load(modes.value)
    function bindRaw(data){
      rawMenu.replaceChildren()
      rawMenu.hidden=!data.raw
      if(!data.raw)return
      rawMenu.add(new Option('全部原始通道 · '+Object.keys(data.raw).length,''))
      const units={s:'s',a:'A',v:'V',rad:'rad',rad_s:'rad/s',wb:'Wb',c:'°C',w:'W',ohm:'Ω',nm:'N·m',t:'T',ticks:'拍'}
      for(const [name,values] of Object.entries(data.raw)){
        const key='raw_'+name
        const unit=name.endsWith('rad_s')?'rad_s':name.split('_').at(-1)
        port(key,name,/^(duty|compare)_/.test(name)?'':units[unit]||'')
        data[key]=values
        rawMenu.add(new Option(name,key))
      }
    }
    async function load(requested='main'){
      modes.disabled=edgeButton.disabled=slider.disabled=true
      try{
        const api=window.OEALCompareData
        if(!stepCase&&!records){
          records=await api.probes(c,id)
          if(!root.isConnected)return
          modes.add(new Option(moving?'控制采样':'场积分','main'))
          if(moving)modes.add(new Option('PWM 半周期','half_t_s'))
          else modes.add(new Option('控制与半拍','t_s'))
          modes.hidden=false
        }
        let data=c.live?window.OEALStep.solve(c,tune,id,true):
          requested!=='main'||moving?await api.channels(records,requested==='main'?'t_s':requested):
          await api.inspect(c,id)
        if(!root.isConnected)return
        if(stepCase&&!c.live){
          const replay=window.OEALStep.solve(c,tune,id,true)
          const match=['t','id_a','iq_a','iq_reference_a'].every(key=>
            data[key].length===replay[key].length&&data[key].every((v,i)=>Math.abs(v-replay[key][i])<(key==='t'?1e-10:2e-6)))
          if(match)data={...replay,...data}
        }
        mode=requested
        edge=mode==='edge_end_s'
        if(!edge&&mode!=='half_t_s'){
          if(c.kind==='locked'&&mode==='main')data.iq_reference_a=data.t.map(t=>t>=.00025-1e-12&&t<.00225-1e-12?c.target:0)
          const sample=i=>mode==='t_s'?i-i%2:i
          data.errd=data.id_a.map((v,i)=>-data.id_a[sample(i)])
          data.errq=data.iq_a.map((v,i)=>data.iq_reference_a[i]-data.iq_a[sample(i)])
          data.limit=data.t.map((_,i)=>(data.bus_v?.[i]??ports.get('bus_v').value)/Math.sqrt(3))
          if(data.u1d&&!stepCase)data.margin=data.limit.map((limit,i)=>limit-Math.max(
            Math.hypot(data.u1d[i],data.u1q[i]),Math.hypot(data.u2d[i],data.u2q[i])))
          if(!stepCase)data.release=data.t.map(t=>+(t>=.00225-1e-12))
          if(recovery&&data.reason)for(const key of ['prevd','prevq']){
            if(data[key])data[key]=data[key].map((v,i)=>data.reason[i-(moving?1:2)]?0:v)
          }
        }
        if(moving&&data.speed_rad_s)data.w=data.speed_rad_s.map(v=>4*v)
        row=data
        bindRaw(data)
        modes.value=edge?'main':mode
        modes.hidden=stepCase||edge
        edgeButton.hidden=!records?.edge_end_s
        edgeButton.textContent=edge?'返回控制采样':'查看开关沿'
        slider.max=row.t.length-1
        cursor=Math.max(0,row.t.findIndex(t=>t>=(c.live?.start??5)*.00005-1e-12))
        slider.value=cursor
        const note={edge_end_s:'开关沿独立时钟',half_t_s:'半周期平均电压与比较值',t_s:'半周期记录 · 误差按每拍起点计算，双指令按发出拍对齐，末拍 u₂ 未执行'}
        hint.textContent=(note[mode]||(c.live?'本地仿真':stepCase?
          (row.u1d?'电流取自归档，内部量由同参数模型复算':'电流取自归档，模型未通过复核'):
          moving?'控制采样 · 误差、余量和电角速度由采样值计算':'场积分 · 给定按脉冲时序还原，切换到控制与半拍查看电压'))+
          '。点击绿色端口看波形，拖动滑块读数。— 表示该时钟无记录。'
        select(edge?3:mode==='half_t_s'?2:active)
      }catch(e){
        hint.textContent='端口读取失败 · '+e.message
        modes.value=mode
      }finally{
        modes.disabled=edgeButton.disabled=false
        slider.disabled=!row.t
      }
    }
    edgeButton.onclick=()=>load(edge?'main':'edge_end_s')
    select(1)
    load(!stepCase&&!moving?'t_s':'main')
  }
  window.OEALCompareModel = {mount}
})()
