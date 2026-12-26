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
    return [inputs,controller,stages[id],plant]
  }

  function mount(element,{algorithm,condition,signals=condition.signals||[],onSignal}) {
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
    const flow = node(root,'div','ocm-flow')
    const strip = node(flow,'div','ocm-nodes')
    const actions = parts.map(([title,,desc],i)=>{
      const b = node(strip,'button','ocm-box',title)
      b.title = desc
      b.setAttribute('aria-label', title+'，查看模块')
      b.onclick = () => select(i)
      return b
    })
    const feedback = node(flow,'div','ocm-signals')
    const links = []
    for (const signal of signals) {
      const b = node(feedback,'button','ocm-wire',({id_a:'Id',iq_a:'Iq',iq_reference_a:'Iq*'})[signal.id] || signal.label)
      b.title = '查看波形 · '+signal.label+' ('+signal.unit+')'
      b.setAttribute('aria-label',b.title)
      b.onclick = () => {
        links.forEach(x=>x.setAttribute('aria-pressed',String(x===b)))
        onSignal(signal.id)
      }
      links.push(b)
    }
    const body = node(root,'section','ocm-detail')
    body.setAttribute('aria-live','polite')
    const params = Array.isArray(condition.params) ? condition.params : Object.entries(condition.params||{})
    function select(i) {
      actions.forEach((b,j)=>b.setAttribute('aria-pressed', String(i===j)))
      body.replaceChildren()
      const [title,formula,desc,values,url] = parts[i]
      const bar = node(body,'div','ocm-head')
      node(bar,'strong','',title)
      const source = node(bar,'a','',condition.live ? '基准源码' : '实验源码')
      source.href = url
      source.target = '_blank'
      source.rel = 'noopener noreferrer'
      node(body,'div','ocm-eq',formula)
      node(body,'div','ocm-desc',desc)
      const list = node(body,'dl','ocm-values')
      for (const [label,value] of values) {
        const pair = node(list,'div','')
        node(pair,'dt','',label)
        node(pair,'dd','',value)
      }
      if (params.length) {
        const details = node(body,'details','ocm-more')
        node(details,'summary','','共同工况')
        for (const [name,value] of params) node(details,'div','',name+'　'+value)
      }
    }
    select(1)
    node(root,'div','ocm-caption', '点击模块查看方程，点击信号查看波形。'+(condition.live ? '浏览器仿真，源码指向原始基准。' : '只读仿真归档，未记录的内部量无法回放。'))
  }
  window.OEALCompareModel = {mount}
})()
