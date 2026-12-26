// A row identifies one native data table and one signal, never a resampled series.
const HU = 'hu-step'
const SFRA = 'sfra-injection'
const temporal = experiments
  .map((e) => ({
    id: e.key,
    title: e.title,
    e,
    files: e.series
      .filter(
        ([, h]) =>
          h.includes('time_s') && !h.includes('node_id') && h.some((f) => f !== 'time_s' && quantity(f)),
      )
      .map(([path, head]) => ({
        path,
        head,
        clock: D.traces.clocks[e.key + '/' + path],
        title: e.metrics?.[path] ? (e.metrics[path].passed ? '修复后 · 通过' : '初始方案 · 未通过') : path,
      })),
  }))
  .filter((e) => e.files.length)
const huLabel = (t) =>
  (t.controller === 'pi' ? '解耦 PI' : 'Hu 双指令') +
  ' · fₑ=' +
  fmt(t.electrical_hz, 6) +
  ' Hz · L/L₀=' +
  t.inductance_scale
function motorLabel(t) {
  const algo =
    {
      hu_dual: 'Hu 双指令',
      hu_tracking: '双字回算',
      hu_return_edge: '撤回沿归零',
      hu_bias_return: '偏置归零',
    }[t.controller] || t.controller
  const condition =
    t.kind === 'locked'
      ? '锁轴 ' + t.angle + '°'
      : ({ forward: '正转', reverse: '反转', midangle: '中间角' }[t.scenario] || t.scenario) +
        ' · 死区 ' +
        t.deadtime_ns +
        ' ns'
  return (
    algo +
    ' · ' +
    condition +
    ' · ' +
    t.target_a +
    ' A · n' +
    t.refinement +
    (t.kind === 'edge' ? ' · 开关沿' : '')
  )
}
for (const [clock, label] of [
  ['edge', '开关沿 · 反转场解'],
  ['motion', '带载 · 控制采样'],
  ['locked', '锁轴 · 场积分'],
]) {
  temporal.unshift({
    id: 'spmsm-' + clock,
    title: 'SPMSM_001 · ' + label,
    files: publicMotor.traces
      .filter((t) => t.kind === clock)
      .map((t) => ({
        path: t.file,
        head: t.head,
        motor: t,
        title: motorLabel(t),
      })),
  })
}
temporal.unshift({
  id: SFRA,
  title: 'SFRA · 2500 Hz 原始相干注入',
  files: ctl.injections.map((t) => ({
    path: t.file,
    head: t.head,
    injection: t,
    title: t.axis + ' 轴' + (t.role === 'reference' ? '给定注入 0.05 A' : '执行端注入 0.05 V'),
  })),
})
temporal.unshift({
  id: HU,
  title: 'PI 与 Hu · 48 V 合成 SPMSM',
  files: ctl.steps.map((t) => ({
    path: t.file,
    head: ['time_s', 'id_a', 'iq_a', 'iq_reference_a'],
    title: huLabel(t),
    step: t,
  })),
})
const timeEntry = (id) => temporal.find((t) => t.id === id)
const traceSource = (e, f) =>
  e.key +
  ' / ' +
  f +
  ' · ' +
  (e.source.id
    ? '工件 ' + e.source.id + ' · ' + (e.source.commit?.slice(0, 9) || e.source.branch)
    : e.source.local)
function hu(k, scale, field = 'iq_a', hz = '1166.667') {
  return [HU, 'step-' + hz + 'hz-' + scale + '-' + k + '.csv', field]
}
const timePresets = {
  step: [
    'PI 与 Hu · 标称电感',
    () => [hu('pi', '1.0'), hu('hu_dual', '1.0'), hu('pi', '1.0', 'iq_reference_a')],
  ],
  tone: [
    'SFRA · 2500 Hz 正转注入',
    () => ['r_q_a', 'y_q_a', 'y_d_a'].map((k) => [SFRA, 'example-reference-axis-1.csv', k]),
  ],
  locked: [
    '公开电机 · 三种锁轴归零策略',
    () =>
      ['hu_dual', 'hu_tracking', 'hu_return_edge'].map((k) => [
        'spmsm-locked',
        'deg52.3_' + k + '_+0.80A_n2.npz',
        'iq_a',
      ]),
  ],
  loaded: [
    '带载反转 · 四种控制策略',
    () =>
      ['hu_dual', 'hu_tracking', 'hu_return_edge', 'hu_bias_return'].map((k) => [
        'spmsm-motion',
        'reverse_+0.80A_' + k + '_n2_500ns.npz',
        'iq_a',
      ]),
  ],
  witness: [
    '原生场解 · 对应的两条轨迹',
    () => publicMotor.fields.map((f, i) => [i ? 'spmsm-edge' : 'spmsm-locked', f.witness.trace, 'iq_a']),
  ],
  cross: [
    'd 轴串扰 · 电感偏差 ±30%',
    () => ['0.7', '1.3'].flatMap((l) => [hu('pi', l, 'id_a'), hu('hu_dual', l, 'id_a')]),
  ],
  speed: [
    '两种电频 · 125 与 1166.67 Hz',
    () =>
      ['125.000', '1166.667'].flatMap((h) => [hu('pi', '1.0', 'iq_a', h), hu('hu_dual', '1.0', 'iq_a', h)]),
  ],
}
for (const [key, [label, records]] of Object.entries(D.traces.presets)) {
  timePresets[key] = [label, () => records.map((row) => row.slice())]
}
let selections = [],
  pinned = [],
  fileCounter = 0,
  activePreset = 'step'
const cache = new Map()
const defaultY = (fields, y) =>
  [y, 'iq_a', 'winding_c', 'torque_nm', 'id_a', 'joint_angle_rad', 'temperature_c', 'reference_a'].find((k) =>
    fields.includes(k),
  ) || fields[0]
const yKeys = (f) => f.head.filter((h) => h !== 'time_s' && quantity(h))
function experimentActions(e, file, field) {
  const target = $('labJump')
  if (!target) return
  const f = timeEntry(e.key)?.files.find((t) => t.path === file)
  if (!f) {
    target.innerHTML = ''
    return
  }
  const row = [e.key, file, defaultY(yKeys(f), field)]
  const included = pinned.some((p) => p.join() === row.join())
  target.innerHTML =
    '<button id="pinTime">' +
    (included ? '移出对比栏' : '加入对比栏') +
    ' · ' +
    pinned.length +
    '/4</button><button id="openTime">叠加对比 ↗</button><button id="openFFT">FFT 频谱 ↗</button><span id="pinInfo" class="muted"></span>'
  $('pinTime').onclick = () => {
    if (included) pinned = pinned.filter((p) => p.join() !== row.join())
    else if (pinned.length < 4) pinned.push(row)
    else {
      $('pinInfo').textContent = '已选 4 条，请先移出一条。'
      return
    }
    experimentActions(e, file, field)
  }
  function jump(mode) {
    selections = pinned.map((p) => p.slice())
    if (!included) {
      if (selections.length === 4) {
        $('pinInfo').textContent = '对比栏已满，请先移出一条。'
        return
      }
      selections.push(row)
    }
    activePreset = 'custom'
    Object.assign(timePrefs, { from: '', to: '', normalize: false, fmin: '', fmax: '' })
    location.hash = '#analysis/' + mode
  }
  $('openTime').onclick = () => jump('overlay')
  $('openFFT').onclick = () => jump('fft')
}
function readColumns(content, f) {
  const lines = content.trimEnd().split(/\r?\n/),
    head = csvRow(lines.shift().replace(/^# /, ''))
  M.check(head.join(',') === f.head.join(','), '数据列与目录不一致。请检查 ' + f.path)
  const columns = new Map()
  return (key) => {
    if (!columns.has(key)) {
      const j = head.indexOf(key)
      M.check(j >= 0, '所选列不存在。')
      const col = new Float64Array(lines.length)
      for (let i = 0; i < lines.length; i++) {
        const row = csvRow(lines[i])
        M.check(row.length === head.length, '第 ' + (i + 1) + ' 条记录列数不完整。')
        col[i] = row[j].trim() ? Number(row[j]) : NaN
      }
      columns.set(key, col)
    }
    return columns.get(key)
  }
}
async function readSignal([id, path, field]) {
  const group = timeEntry(id),
    f = group?.files.find((d) => d.path === path)
  M.check(f && yKeys(f).includes(field), '缺少数据或字段 ' + path + ' / ' + field)
  let t, y, source
  if (f.step) {
    t = f.step.samples[0]
    y = f.step.samples[f.head.indexOf(field)]
    source = '#102 · ' + ctl.commits.hu + ' / ' + path + ' · 模型仿真'
  } else if (f.injection) {
    t = f.injection.samples[0]
    y = f.injection.samples[f.head.indexOf(field)]
    source =
      '#112 · ' + ctl.commits.sfra + ' / ' + path + ' · 2500 Hz · +7000 r/min · β=1 · 延迟 1 拍 · 模型仿真'
  } else if (f.motor) {
    const { values } = await fieldFile(f.motor.data)
    const n = f.motor.n,
      j = f.head.indexOf(field)
    M.check(values.length === n * f.head.length, '轨迹长度与通道不符。')
    t = values.subarray(0, n)
    y = values.subarray(j * n, (j + 1) * n)
    source = '#118 · ' + publicMotor.commit + ' / ' + path + ' · ' + group.title + ' · 模型仿真'
  } else if (f.clock?.field === field && embeddedField(f.clock.data)) {
    const { values } = await fieldFile(f.clock.data)
    M.check(values.length === f.clock.n * 2, '归档曲线与时间轴长度不一致。')
    t = values.subarray(0, f.clock.n)
    y = values.subarray(f.clock.n)
    source = traceSource(group.e, path)
  } else {
    if (f.imported) {
      source = '本地 CSV · ' + f.title
    } else source = traceSource(group.e, path)
    const key = id + '/' + path
    if (!cache.has(key)) {
      if (cache.size >= 5) cache.delete(cache.keys().next().value)
      const pending = f.imported
        ? Promise.resolve(f.imported)
        : getScript(asset(group.e, path) + '.js', 'rows').then((s) => readColumns(s, f))
      cache.set(key, pending)
      pending.catch(() => cache.delete(key))
    }
    const get = await cache.get(key)
    t = get('time_s')
    y = get(field)
  }
  const label = (group.e ? group.id + ' · ' : '') + f.title + ' · ' + quantity(field).join(' / ')
  return {
    t,
    y,
    source,
    field,
    label,
    e: group.e,
    unit: quantity(field)[1],
    step: f.step,
    injection: f.injection,
    motor: f.motor,
  }
}

function fileTitle(t) {
  if (!t.clock) return t.title
  return (
    t.title +
    ' · ' +
    t.clock.n +
    ' 点 · ' +
    { uniform: '等间隔', variable: '变步长', duplicate: '时间戳重复' }[t.clock.kind]
  )
}
const timePrefs = {
  from: '',
  to: '',
  normalize: false,
  window: 'hann',
  ac: true,
  scale: 'linear',
  fmax: '',
  fmin: '',
  delta: false,
}
function suggestedRow(group, field) {
  const possibilities = group.files.filter((f) => yKeys(f).includes(field))
  const files = possibilities.length ? possibilities : group.files
  const f =
    files.find((t) =>
      /^(nominal|forward|p1\/nominal|p6\/baseline|feedback\/control|control-forward|shared\/fmpy)\.csv$/.test(
        t.path,
      ),
    ) || files[0]
  return [group.id, f.path, defaultY(yKeys(f), field)]
}
function mountScenarioHelp(select) {
  const notes = {
    step: ['比较标称电感下两种控制器的阶跃响应。','48 V 合成 SPMSM，电频 1166.67 Hz，Iq 从 0 升至 0.25 A，Id 给定为 0。','A 解耦 PI　B Hu 双指令　C 目标 Iq','对照 C，看上升时间、超调和稳定后的偏差。'],
    tone: ['检查正转时电流环对高频小信号的响应。','在 q 轴给定端注入 2500 Hz、幅值 0.05 A 的正弦信号。','A 注入信号　B q 轴响应　C d 轴响应','比较 A、B 的幅值与相位，再看 C 的串扰。单个频点不能确定完整带宽。'],
    locked: ['锁住转子，观察指令撤回后的残余电流。','SPMSM_001，机械角 52.3°，Iq 目标 +0.80 A，积分细化等级 n2。','A Hu 双指令　B 双字回算　C 撤回沿归零','放大撤回沿，比较反向峰值和回到零附近所需的时间。'],
    loaded: ['电机初始反转，带载施加正向电流指令。','SPMSM_001，52.3°，−9 rad/s，负载 −0.030 N·m，绕组 65 °C，死区 500 ns，Iq 目标 +0.80 A，n2。','A Hu 双指令　B 双字回算　C 撤回沿归零　D 偏置归零','比较 Iq 跟踪与撤回残差。初始反转不代表转速一定过零。'],
    witness: ['把磁场求解时刻与对应的电流轨迹关联起来。','SPMSM_001 的两次场解，分别来自锁轴积分与带载反转的开关沿。','A 锁轴 Iq　B 反转开关沿 Iq','按原始时刻定位场解。两组机械条件不同，不能据此评判控制器优劣。'],
    cross: ['检查电感估计不准时的 d 轴串扰。','48 V，电频 1166.67 Hz，Iq 从 0 升至 0.25 A，Id 给定为 0。只改变实际电感。','A / B 为 0.7 L₀，C / D 为 1.3 L₀。每组依次为 PI、Hu。','看 Id 偏离零点的峰值和恢复时间，先在同一电感下比较。'],
    speed: ['观察电频升高对两种控制器的影响。','48 V，标称电感，Iq 从 0 升至 0.25 A。频率为电频率。','A / B 为 125 Hz，C / D 为 1166.67 Hz。每组依次为 PI、Hu。','比较 A 与 C、B 与 D，分别观察同一算法在两种电频下的响应。'],
    tune: ['检查电流环重新整定后是否达到 B1 验收要求。','48 V，20 kHz 控制，5 μs 积分步长，1 ms 时给定 5 A 的 Iq 阶跃。','A 初始 50 s⁻¹，未通过　B 修复 2000 s⁻¹，通过','比较尾段误差、超调与调节时间。这里的 s⁻¹ 是设计参数。'],
    host: ['验证同一关节 FMU 在两个仿真宿主中的时序。','q 轴 +1 V 脉冲从 50 到 250 μs，通信步长 5 μs，仿真 1.5 ms。','A / B 为正常输入，C / D 整体晚 50 μs。每组依次为 FMPy、Simulink。','同组 Iq 应重合。放大到 100 μs，正常组约 61.9 mA，延迟组约 0。'],
    delay: ['分别检查执行延迟和电机参数失配。','48 V，20 kHz，Iq 阶跃 5 A。标称 Rs 0.30 Ω，Ld、Lq 均为 0.80 mH。','A 标称　B 晚一拍（50 μs）　C 仅 Rs、Lq 增加 20%','分别用 B、C 对照 A，比较上升沿、超调和跟踪误差。'],
    thermal: ['比较两种环境温度下的绕组温度。','六节点热网络，分段给定热源。绕组依次为 40、10、60、0 W，持续 10、20、10、20 分钟。','A 环境 −10 °C　B 环境 25 °C','比较峰值和冷却过程。评估温升时先扣除各自的环境温度。'],
    drive: ['检查温度反馈改变定子电阻后对 Iq 的影响。','48 V，电流环 20 kHz，热模型 400 Hz，时长 0.25 s。Iq 依次为 0、0.25、0.15 A。','A 电阻随温度变化　B 电阻固定，热模型仍运行','两条曲线很接近，打开相对 A 的差值查看微小变化。'],
    ripple: ['比较外部强制恒速下的正反转电磁转矩。','48 V，Id 给定 0。1 ms 时 Iq 从 0 升到 +0.5 A，30 ms 时切换到 −0.5 A，60 ms 结束。','A +300 rpm　B −300 rpm','看转矩切换和波动。每条曲线转速恒定，变化的是电流指令。'],
    rom: ['验证降阶热模型能否复现全阶热反馈下的 Iq。','正转，环境与绕组初温 25 °C，初始电阻 0.30 Ω，仿真 50 ms。两组都更新绕组电阻。','A 全阶有限元热模型（FE）　B 降阶热模型（ROM）','查看 B−A。这里比较闭环电流，不能直接推出温度场误差。'],
    custom: ['当前曲线由你选择。','展开下方的实验选择区，逐条核对工况、信号和单位。','A 为时域差值基准，其余曲线按选择顺序排列。','同单位不保证工况相同。首样点归零只平移时间轴。'],
  }
  const [goal, condition, lines, focus] = notes[select.value] || notes.custom
  const label = select.closest('label')
  const group = document.createElement('div')
  group.className = 'oeal-scenario'
  label.before(group)
  group.append(label)
  const button = document.createElement('button')
  button.type = 'button'
  button.className = 'oeal-info'
  button.setAttribute('aria-label', '查看实验工况')
  button.setAttribute('aria-expanded', 'false')
  button.setAttribute('aria-controls', 'oeal-note')
  button.setAttribute('aria-describedby', 'oeal-note')
  button.innerHTML = '<svg width="19" height="19" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="10" cy="10" r="8"/><path stroke-linecap="round" d="M10 9v5M10 6v.3"/></svg>'
  const card = document.createElement('aside')
  card.id = 'oeal-note'
  card.hidden = true
  card.setAttribute('role', 'tooltip')
  card.innerHTML = '<strong></strong><p></p><dl></dl><small></small>'
  card.querySelector('strong').textContent = select.selectedOptions[0].textContent
  card.querySelector('p').textContent = goal
  for (const [key, text] of [['工况', condition], ['曲线', lines], ['观察', focus]]) {
    const dt = document.createElement('dt'), dd = document.createElement('dd')
    dt.textContent = key
    dd.textContent = text
    card.querySelector('dl').append(dt, dd)
  }
  group.append(button, card)
  let pinned = false, timer, events
  function position() {
    if (!button.isConnected) return hide()
    const box = button.getBoundingClientRect()
    const above = box.top - 16, below = innerHeight - box.bottom - 16
    card.style.maxHeight = Math.max(80, Math.max(above, below)) + 'px'
    const top = below >= card.offsetHeight || below >= above ? box.bottom + 6 : box.top - card.offsetHeight - 6
    card.style.top = Math.max(8, Math.min(top, innerHeight - card.offsetHeight - 8)) + 'px'
    card.style.left = Math.max(10, Math.min(box.left + box.width / 2 - card.offsetWidth / 2, innerWidth - card.offsetWidth - 10)) + 'px'
  }
  function hide() {
    clearTimeout(timer)
    events?.abort()
    events = null
    card.hidden = true
    pinned = false
    button.setAttribute('aria-expanded', 'false')
    button.removeAttribute('data-pinned')
  }
  function show() {
    clearTimeout(timer)
    if (!button.isConnected) return
    card.querySelector('small').textContent = pinned ? '已固定 · 再点图标或按 Esc 关闭' : '点击图标固定说明'
    button.toggleAttribute('data-pinned', pinned)
    card.hidden = false
    button.setAttribute('aria-expanded', 'true')
    position()
    if (events) return
    events = new AbortController()
    const opts = {signal: events.signal, capture: true}
    window.addEventListener('resize', position, opts)
    window.addEventListener('scroll', position, opts)
    window.addEventListener('hashchange', hide, opts)
    document.addEventListener('keydown', e => { if (e.key === 'Escape') hide() }, opts)
    document.addEventListener('pointerdown', e => {
      if (!button.contains(e.target) && !card.contains(e.target)) hide()
    }, opts)
    select.addEventListener('change', hide, opts)
  }
  function leave() {
    clearTimeout(timer)
    if (!pinned) timer = setTimeout(hide, 140)
  }
  button.onpointerenter = e => {
    clearTimeout(timer)
    if (e.pointerType === 'mouse' && !pinned) timer = setTimeout(show, 200)
  }
  button.onpointerleave = leave
  card.onpointerenter = () => clearTimeout(timer)
  card.onpointerleave = leave
  button.onfocus = () => { if (button.matches(':focus-visible')) show() }
  button.onblur = () => { if (!pinned) hide() }
  button.onclick = () => {
    if (pinned) return hide()
    pinned = true
    show()
  }
}

function timeView(mode, target) {
  const fft = mode === 'fft'
  const p = timePrefs
  function resetTime() {
    p.from = p.to = p.fmax = p.fmin = ''
    p.normalize = false
  }
  function choose(key) {
    activePreset = key
    selections = timePresets[key][1]()
    resetTime()
  }
  const linked = replay.overlayRows(target)
  if (linked) {
    activePreset = 'custom'
    selections = linked
    resetTime()
  } else if (target === 'tone') {
    choose('tone')
    Object.assign(p, { window: 'hann', ac: true, scale: 'linear' })
  } else if (Object.hasOwn(timePresets, target)) {
    choose(target)
  } else if (target && timeEntry(target)) {
    const row = suggestedRow(timeEntry(target))
    selections = [row]
    activePreset = 'custom'
    resetTime()
  } else if (!selections.length) choose(fft ? 'tone' : 'step')
  function setup() {
    const ids = temporal.map((e) => [e.id, e.title])
    const choices = Object.entries(timePresets).map(([k, [title]]) => [k, title])
    if (activePreset === 'custom') choices.unshift(['custom', '自选曲线'])
    const lane = (row, i) => {
      const [id, path, field] = row,
        group = timeEntry(id),
        f = group.files.find((t) => t.path === path)
      return (
        '<div class="lane">' +
        chip(i) +
        select('group' + i, '实验 / 算法', ids, id) +
        select(
          'file' + i,
          '工况 / 数据表',
          group.files.map((t) => [t.path, fileTitle(t)]),
          path,
        ) +
        select(
          'metric' + i,
          '观测量',
          yKeys(f).map((k) => [k, fieldLabel(k)]),
          field,
        ) +
        '<button aria-label="移除 ' +
        letter(i) +
        '" id="del' +
        i +
        '" ' +
        (selections.length === 1 ? 'disabled' : '') +
        '>×</button></div>'
      )
    }
    $('labOptions').innerHTML =
      '<div class="row"><h2>' +
      (fft ? 'FFT 单边幅值谱' : '多实验时域对比') +
      '</h2><div class="controls tight">' +
      select('scenario', '组合', choices, activePreset) +
      '<a class="button" href="#analysis/' +
      (fft ? 'overlay' : 'fft') +
      '">' +
      (fft ? '查看相同时段波形' : '对当前选段做 FFT') +
      ' →</a>' +
      replay.fromRows(selections) +
      (activePreset === 'tone'
        ? '<a class="button" href="#analysis/bode/tone">核对 Bode · T_qq ↗</a>'
        : '') +
      '</div></div>' +
      '<details id="editLanes" ' +
      (activePreset === 'custom' ? 'open' : '') +
      '><summary>选择实验、工况及信号　·　当前 ' +
      selections.length +
      ' 条曲线</summary><div class="source">' +
      selections.map(lane).join('') +
      '</div>' +
      '<div class="controls"><button id="plus" ' +
      (selections.length >= 4 ? 'disabled' : '') +
      '>＋ 添加曲线</button>' +
      '<button id="shelf" ' +
      (!pinned.length ? 'disabled' : '') +
      '>使用对比栏 (' +
      pinned.length +
      ')</button>' +
      '<button id="clearPins" ' +
      (!pinned.length ? 'disabled' : '') +
      '>清空对比栏</button>' +
      '<small>可在实验结果页选择信号后加入对比栏。最多 4 条，纵轴单位必须一致。</small></div></details>' +
      '<div class="controls">' +
      inputNumber('tStart', '起点 / s', p.from) +
      inputNumber('tEnd', '终点 / s', p.to) +
      toggle('align', '各自首样点归零', p.normalize) +
      (!fft && selections.length > 1 ? toggle('showDelta', '显示相对 A 的差值', p.delta) : '') +
      '<button id="resetRange">恢复全程</button></div>' +
      (fft
        ? '<div class="controls">' +
          select(
            'windowName',
            '窗函数',
            [
              ['hann', 'Hann · 周期'],
              ['blackman', 'Blackman · 周期'],
              ['rect', '矩形'],
            ],
            p.window,
          ) +
          select(
            'ampScale',
            '幅值',
            [
              ['linear', '单边峰值'],
              ['db', 'dB 相对 1 单位'],
            ],
            p.scale,
          ) +
          toggle('removeMean', '加窗前去均值', p.ac) +
          inputNumber('fStart', '下限 / Hz', p.fmin, 'min="0"') +
          inputNumber('fEnd', '上限 / Hz', p.fmax, 'min="0"') +
          '</div>'
        : '') +
      '<details><summary>导入本地算法轨迹 CSV</summary><p class="muted">UTF-8 逗号分隔，第一行为列名，时间用 time_s，信号示例为 iq_a、id_a、torque_nm、winding_c。文件名用作工况标签，单文件上限 32 MiB。仅在当前页面内存中使用。</p><input type="file" accept=".csv" id="addCSV"></details>'
    function changed() {
      activePreset = 'custom'
      setup()
    }
    mountScenarioHelp($('scenario'))
    $('scenario').onchange = (ev) => {
      if (ev.target.value !== 'custom') {
        choose(ev.target.value)
        setup()
      }
    }
    selections.forEach((row, i) => {
      $('group' + i).onchange = (ev) => {
        selections[i] = suggestedRow(timeEntry(ev.target.value), row[2])
        resetTime()
        changed()
      }
      $('file' + i).onchange = (ev) => {
        row[1] = ev.target.value
        row[2] = defaultY(yKeys(timeEntry(row[0]).files.find((f) => f.path === row[1])), row[2])
        changed()
      }
      $('metric' + i).onchange = (ev) => {
        row[2] = ev.target.value
        changed()
      }
      $('del' + i).onclick = () => {
        selections.splice(i, 1)
        changed()
      }
    })
    $('plus').onclick = () => {
      const [id, path, field] = selections.at(-1)
      const files = timeEntry(id).files.filter((f) => yKeys(f).includes(field))
      const next = files.find((f) => !selections.some(([k, p, y]) => k === id && p === f.path && y === field))
      selections.push([id, next?.path || path, field])
      changed()
    }
    $('shelf').onclick = () => {
      selections = pinned.map((row) => row.slice())
      resetTime()
      changed()
    }
    $('clearPins').onclick = () => {
      pinned = []
      setup()
    }
    $('resetRange').onclick = () => {
      resetTime()
      setup()
    }
    $('addCSV').onchange = async (ev) => {
      const file = ev.target.files[0]
      if (!file) return
      try {
        M.check(file.size <= 32 * 1024 ** 2, '文件超过 32 MiB。')
        const text = await file.text()
        const head = csvRow(text.split(/\r?\n/, 1)[0].replace(/^# /, ''))
        M.check(
          head.includes('time_s') &&
            new Set(head).size === head.length &&
            head.every((k) => /^[A-Za-z_][A-Za-z_0-9]*$/.test(k) && !(k in Object.prototype)),
          '请提供唯一的英文字段名、time_s 及带单位的信号列。',
        )
        const f = { path: file.name, title: file.name, head }
        M.check(yKeys(f).length, '没有可识别单位的信号列。')
        f.imported = readColumns(text, f)
        const group = { id: 'user-' + ++fileCounter, title: '本地 · ' + file.name, files: [f] }
        if (!ev.target.isConnected) return
        temporal.push(group)
        const item = suggestedRow(group, selections[0][2])
        selections = selections.length === 4 || activePreset !== 'custom' ? [item] : [...selections, item]
        resetTime()
        changed()
      } catch (err) {
        if (active()) notifyError(err)
      }
    }
    function render() {
      p.from = $('tStart').value
      p.to = $('tEnd').value
      p.normalize = $('align').checked
      if ($('showDelta')) p.delta = $('showDelta').checked
      if (fft) {
        p.fmin = $('fStart').value
        p.fmax = $('fEnd').value
        p.window = $('windowName').value
        p.ac = $('removeMean').checked
        p.scale = $('ampScale').value
      }
      const selected = selections.map((r) => r.slice())
      redraw(async (live) => {
        M.check(p.from === '' || p.to === '' || +p.to > +p.from, '终点必须晚于起点。')
        M.check(
          selected.every((r) => quantity(r[2])[1] === quantity(selected[0][2])[1]),
          '纵轴物理单位不一致。请调整观测量或移除不兼容的曲线。',
        )
        const lines = await Promise.all(selected.map(readSignal))
        if (!live()) return
        lines.forEach((l, i) => {
          let start = 0,
            end = l.t.length
          const offset = p.normalize ? l.t[0] : 0
          M.check(
            l.t.every((v, j) => Number.isFinite(v) && (!j || v >= l.t[j - 1])),
            letter(i) + ' 的时间列存在非有限值或倒序。',
          )
          if (p.from !== '') while (start < end && l.t[start] - offset < +p.from - 1e-14) start++
          if (p.to !== '') while (end > start && l.t[end - 1] - offset > +p.to + 1e-14) end--
          M.check(end - start >= 2 && l.t[end - 1] > l.t[start], letter(i) + ' 在所选时间范围内样点不足。')
          l.original = l.t.slice(start, end)
          l.t = l.original.map((t) => t - offset)
          l.y = l.y.slice(start, end)
          l.offset = offset
          M.check(l.y.every(Number.isFinite), letter(i) + ' 存在空白或非有限样点，请更换时间范围。')
        })
        if (fft && clockNotice(lines, render)) return
        if (fft) fftPlot(lines, p)
        else overlayPlot(lines, p)
      })
    }
    for (const id of [
      'tStart',
      'tEnd',
      'align',
      'fStart',
      'fEnd',
      'windowName',
      'ampScale',
      'removeMean',
      'showDelta',
    ])
      if ($(id)) $(id).onchange = render
    render()
  }
  setup()
}
function clockNotice(lines, render) {
  const errors = []
  for (const [i, l] of lines.entries()) {
    let reason = ''
    const duplicate = l.t.findIndex((v, k) => k > 0 && v === l.t[k - 1])
    if (duplicate !== -1) reason = '时间戳重复，首次出现于 ' + fmt(l.t[duplicate], 10) + ' s'
    else if (l.t.length < 8 || l.t.length > 262144)
      reason = '当前 ' + l.t.length + ' 点，FFT 需要 8 至 262144 个样本'
    else {
      const { dt, jitter } = M.clock(l.t)
      if (jitter > 1e-6) {
        const j = l.t.findIndex((t, k) => k && Math.abs(t - l.t[k - 1] - dt) > 1e-6 * dt)
        reason =
          '时间步长相对平均值的最大偏差为 ' +
          fmt(jitter * 100, 5) +
          '%，超过 10⁻⁶ 的相对容差。首个超差区间为 ' +
          fmt(l.t[j - 1], 10) +
          ' – ' +
          fmt(l.t[j], 10) +
          ' s'
      }
    }
    if (reason) errors.push({ i, reason, interval: M.fftInterval(l.t) })
  }
  if (!errors.length) return false
  $('labOutput').innerHTML =
    '<article><h2>当前选段无法直接做 FFT</h2>' +
    errors
      .map(
        ({ i, reason, interval }) =>
          '<div class="lab-error" role="alert">' +
          chip(i) +
          ' ' +
          esc(lines[i].label) +
          '　' +
          esc(reason) +
          (interval
            ? '<p><button id="fitRange' +
              i +
              '">采用 ' +
              letter(i) +
              ' 的等间隔段　' +
              fmt(interval.from, 10) +
              ' – ' +
              fmt(interval.to, 10) +
              ' s · ' +
              interval.n +
              ' 点</button></p>'
            : '') +
          '</div>',
      )
      .join('') +
    '<p>选择建议区间会同步调整所有曲线的时间范围并重新检查采样时钟，不会重采样。也可手动调整起止时间或<a href="#analysis/overlay">查看当前时域记录</a>。</p></article>'
  for (const { i, interval } of errors)
    if (interval)
      $('fitRange' + i).onclick = () => {
        $('tStart').value = interval.from
        $('tEnd').value = interval.to
        $('fStart').value = $('fEnd').value = ''
        render()
      }
  return true
}
function sourceStamp(lines) {
  return [
    ...new Set(
      lines.map((l) =>
        l.step
          ? '#102 · ' + ctl.commits.hu.slice(0, 9)
          : l.injection
            ? '#112 · ' +
              ctl.commits.sfra.slice(0, 9) +
              ' · 2500 Hz · 7000 r/min · L=0.8 mH · β=1 · 延迟 1 拍'
            : l.motor
              ? '#118 · ' +
                publicMotor.commit.slice(0, 10) +
                ' · Pyleecan SPMSM_001 · ' +
                { edge: '开关沿', motion: '控制采样', locked: '锁轴场积分' }[l.motor.kind]
              : l.e
                ? l.e.key + ' / ' + (l.e.source.id || '仓库归档')
                : '本地 CSV',
      ),
    ),
  ].join('　·　')
}
function overlayPlot(lines, p) {
  const unit = lines[0].unit
  const end = Math.max(...lines.map((l) => Math.max(Math.abs(l.t[0]), Math.abs(l.t.at(-1)))))
  const mult = end < 0.003 ? 1e6 : end < 1 ? 1e3 : 1
  const xUnit = mult === 1 ? 's' : mult === 1e3 ? 'ms' : 'µs'
  lines.forEach((l) => {
    l.x = l.t.map((t) => t * mult)
    l.stats = M.stats(l.y)
    l.hold = !!(l.step || l.motor) && l.field === 'iq_reference_a'
  })
  const snapshots = []
  lines.forEach((l, i) => {
    if (!l.motor || l.motor.kind === 'motion') return
    const w = publicMotor.fields.find((f) => f.witness.trace === l.motor.file)?.witness
    if (!w) return
    const k = M.nearest(l.original, w.t_s)
    if (Math.abs(l.original[k] - w.t_s) > 1e-13) return
    l.witnessIndex = k
    l.label += ' · 场解 ' + fmt(l.x[k], 7) + ' ' + xUnit
    snapshots.push([
      chip(i),
      fmt(w.t_s, 11),
      fmt(w.request.angle_deg, 10),
      fmt(w.request.id_a, 10),
      fmt(w.request.iq_a, 10),
      fmt(w.native_torque_nm, 10),
    ])
  })
  const hu = lines.every((l) => l.step)
  const matched = []
  const stats = lines.map((l, i) => {
    const s = l.stats,
      d = i && M.delta(l, lines[0])
    if (d) matched.push(letter(i) + ' − A')
    l.difference = d ? d.values : null
    return [
      chip(i) + ' ' + esc(l.label),
      s.n,
      fmt(s.min, 8),
      fmt(s.max, 8),
      fmt(s.rms, 8),
      i ? (d ? fmt(d.peak, 8) : '采样网格不同') : '基准',
      i && d ? fmt(d.rms, 8) : '—',
    ]
  })
  const differenceUnit = unit === '°C' ? 'K' : unit
  const compare = table(
    [
      '曲线 / 观测量',
      'N / 1',
      '最小 / ' + unit,
      '最大 / ' + unit,
      'RMS / ' + unit,
      '相对 A 最大绝对差 / ' + differenceUnit,
      '相对 A 差值 RMS / ' + differenceUnit,
    ],
    stats,
  )
  const alg = hu
    ? '<details open><summary>控制器配对基准 · 完整阶跃轨迹</summary>' +
      table(
        [
          '曲线',
          '电频 / Hz',
          'L / L₀ · 1',
          '标称 q 轴带宽 / Hz',
          'd 轴绝对峰值 / A',
          '前 20 拍 q 轴 IAE / (A·s)',
          '限幅次数 / 1',
        ],
        lines.flatMap((l, i) =>
          l.hold
            ? []
            : [
                [
                  chip(i),
                  fmt(l.step.electrical_hz),
                  l.step.inductance_scale,
                  fmt(l.step.nominal_q_bandwidth_hz, 8),
                  fmt(l.step.peak_d_a, 8),
                  fmt(l.step.q_iae_20_samples_a_s, 8),
                  l.step.limited_events,
                ],
              ],
        ),
      ) +
      '<p class="muted">带宽只在标称模型上配平，电感失配时不重调。IAE 取阶跃后第 1–20 拍。固定速度、小信号仿真，未覆盖饱和与板端时延。</p></details>'
    : ''
  const motor = lines.some((l) => l.motor)
    ? '<h3>公开电机 · 完整脉冲记录</h3>' +
      table(
        ['曲线', '来源', '采样时钟', '细化级 / 1', '给定 / A', '脉冲与归零联合判定'],
        lines.flatMap((l, i) =>
          !l.motor
            ? []
            : [
                [
                  chip(i),
                  'SPMSM_001',
                  { edge: '开关沿时刻', motion: '控制采样', locked: '场积分端点' }[l.motor.kind],
                  l.motor.refinement,
                  l.motor.target_a,
                  l.motor.joint_pass ? '通过' : '未通过',
                ],
              ],
        ),
      ) +
      '<p class="muted">n1、n2 表示积分细化级。判定沿用各归档的完整实验条件。场解取样点和电流坐标见<a href="#analysis/magnetic">二维磁场</a>，整数机械角可在<a href="#analysis/map/motor">三维磁图</a>中对照。</p>'
    : ''
  const snapshotTable = snapshots.length
    ? '<h3>图中标记的 xFEMM 场解时刻</h3>' +
      table(['曲线', '原始时刻 t / s', '机械角 θ_m / °', 'i_d / A', 'i_q / A', '原生转矩 / N·m'], snapshots)
    : ''
  const partial = p.delta && matched.length < lines.length - 1
  const notice = partial
    ? note('采样时刻或样本数与 A 不匹配的曲线不计算差值，可检查起止时间和相对时间设置。')
    : ''
  figureArea(
    '选段统计',
    lines,
    notice + compare + snapshotTable + alg + motor,
    '统一单位仅是叠加前提。两条曲线的采样时刻逐点相同时才计算差值，不插值或补零。RMS 按原始采样点等权计算。',
  )
  const names = [...new Set(lines.map((l) => quantity(l.field)[0]))].join('、')
  const panels = [{ key: 'y', title: names + ' / ' + unit, short: 'y', unit }]
  if (p.delta && matched.length) {
    for (const l of lines) if (!l.difference) l.difference = Array(l.x.length).fill(null)
    panels.push({
      key: 'difference',
      title: '相对 A 的差值 Δy / ' + differenceUnit + '　·　' + matched.join('，'),
      short: '差值',
      unit: differenceUnit,
      guide: 0,
      caption: '相同采样时刻',
    })
  }
  linePlot({
    title: '时域响应 · 多实验对比',
    badge: lines.length + ' 条曲线　/　逐点显示',
    lines,
    xLabel: p.normalize ? '相对时间 Δt' : '时间 t',
    xUnit,
    subtitle: hu
      ? '48 V 合成 SPMSM　·　q 轴阶跃 0 → 0.25 A　·　控制周期 50 µs　·　标称电感 0.8 mH'
      : '时间范围与坐标基于各自记录　·　曲线按样点顺序连接　·　' +
        (p.normalize ? '各自起点归零' : '保留原始时间戳'),
    panels,
    footer: lines
      .map(
        (l, i) =>
          letter(i) +
          '  ' +
          l.field +
          (l.hold ? ' 零阶保持' : '') +
          '  N=' +
          l.x.length +
          (p.normalize ? '  t₀=' + fmt(l.offset) + ' s' : ''),
      )
      .join('　·　'),
    stamp: sourceStamp(lines),
    filename: 'oeal-overlay-' + lines[0].field,
    cursor: lines[0].witnessIndex,
    csv: function* () {
      yield [
        '曲线',
        '实验 / 工况',
        '字段',
        '原始时间 t / s',
        '显示时间 / ' + xUnit,
        '幅值 / ' + unit,
        '来源',
        '相对 A 差值 / ' + (unit === '°C' ? 'K' : unit),
        '原生场解取样 / 1',
      ]
      for (const [i, l] of lines.entries())
        for (let k = 0; k < l.x.length; k++)
          yield [
            letter(i),
            l.label,
            l.field,
            l.original[k],
            l.x[k],
            l.y[k],
            l.source,
            l.difference?.[k],
            +(k === l.witnessIndex),
          ]
    },
  })
}

function fftPlot(lines, p) {
  const unit = lines[0].unit,
    db = p.scale === 'db'
  const win = { rect: '矩形', hann: '周期 Hann', blackman: '周期 Blackman' }[p.window]
  const vertical = db ? 'dB re 1 ' + unit : unit
  M.check(
    (p.fmin === '' || +p.fmin >= 0) && (p.fmax === '' || +p.fmax > +p.fmin),
    '频率范围须非负且上限大于下限。',
  )
  for (const [i, l] of lines.entries()) {
    const result = M.spectrum(l.t, l.y, p.window, p.ac)
    const start = p.fmin === '' ? 0 : Math.max(0, Math.ceil(+p.fmin / result.df - 1e-10))
    const end = p.fmax === '' ? result.x.length : Math.floor(+p.fmax / result.df + 1e-10) + 1
    l.x = result.x.slice(start, end)
    l.amp = result.amp.slice(start, end)
    M.check(l.x.length >= 2, letter(i) + ' 的频率范围内不足两个频点。请扩大显示范围，或延长时段后再分析。')
    l.y = l.amp.map((a) => (db ? (a > 0 ? 20 * Math.log10(a) : null) : a))
    l.mark = M.stats(l.amp).index
    l.spec = result
  }
  const info = table(
    [
      '曲线 / 观测量',
      '起止时间 / s',
      'N / 1',
      '采样率 / Hz',
      'Δf / Hz',
      'Nyquist / Hz',
      '最大谱线 / Hz',
      '峰值 / ' + unit,
      '窗相干增益 / 1',
    ],
    lines.map((l, i) => [
      chip(i) + ' ' + esc(l.label),
      fmt(l.t[0]) + ' – ' + fmt(l.t.at(-1)),
      l.spec.n,
      fmt(l.spec.fs, 9),
      fmt(l.spec.df, 8),
      fmt(l.spec.fs / 2, 9),
      l.amp[l.mark] > 0 ? fmt(l.x[l.mark], 9) : '无',
      fmt(l.amp[l.mark], 9),
      fmt(l.spec.cg),
    ]),
  )
  const tallest = lines.map((l, i) => {
    const peaks = l.x
      .map((f, k) => k)
      .filter(
        (k) =>
          l.amp[k] > 0 &&
          (!k || l.amp[k] > l.amp[k - 1]) &&
          (k === l.x.length - 1 || l.amp[k] >= l.amp[k + 1]),
      )
    return [
      chip(i),
      ...Array.from({ length: 5 }, (_, j) => {
        if (!j) peaks.sort((a, b) => l.amp[b] - l.amp[a])
        const k = peaks[j]
        return k === undefined ? '—' : fmt(l.x[k], 7) + ' / ' + fmt(l.amp[k], 7)
      }),
    ]
  })
  let validation = ''
  if (
    activePreset === 'tone' &&
    lines[0].spec.n === 1600 &&
    lines[0].x[0] <= 2500 &&
    lines[0].x.at(-1) >= 2500
  ) {
    const ratio = lines[1].spec.amp[200] / lines[0].spec.amp[200]
    const [re, im] = ctl.sfra.spinning.forward.tones[2500].runs['1.0:0.05'].matrices_re_im.tracking[1][1]
    validation =
      '<p class="lab-note" id="toneCheck">2500 Hz　·　|Y_q| / |R_q| = ' +
      fmt(ratio, 10) +
      '　·　' +
      fmt(20 * Math.log10(ratio), 9) +
      ' dB　·　与 SFRA 复数投影的幅值差 / 1　' +
      fmt(Math.abs(ratio - Math.hypot(re, im)), 4) +
      '　<a href="#analysis/bode/tone">查看 T_qq ↗</a></p>'
  }
  figureArea(
    '采样条件与显示频带内的最大谱线',
    lines,
    validation +
      info +
      '<details><summary>各曲线局部峰值 · 频率 (Hz) / 单边峰值 (' +
      esc(unit) +
      ')</summary>' +
      table(['曲线', '1', '2', '3', '4', '5'], tallest) +
      '</details>' +
      note(
        '选段可能包含启动或阶跃瞬态，最大谱线不一定是基频。直流与偶数点 Nyquist 分量不加倍。不同采样率的曲线按各自频点绘制。',
      ),
    '先选择时间区间，再按设置去除算术平均、加窗并做原长 FFT。单边峰值以窗权之和归一。频带只裁剪显示和导出。零幅值的对数没有定义，留空处理。',
  )
  const label = [...new Set(lines.map((l) => quantity(l.field)[0]))].join('、')
  const settings = win + '窗 · ' + (p.ac ? '去均值' : '保留均值') + ' · 频点间距 Δf = fₛ / N'
  linePlot({
    title: 'FFT · 单边幅值谱',
    badge: '峰值幅度　/　原长变换',
    lines,
    subtitle: settings,
    xLabel: '频率 f',
    xUnit: 'Hz',
    panels: [
      { key: 'y', title: label + ' 单边幅值 / ' + vertical, short: '幅值', unit: vertical, zero: !db },
    ],
    footer: lines
      .map(
        (l, i) =>
          letter(i) + '  N=' + l.spec.n + '  fₛ=' + fmt(l.spec.fs) + ' Hz  Δf=' + fmt(l.spec.df) + ' Hz',
      )
      .join('　·　'),
    cursor: lines[0].mark,
    stamp: sourceStamp(lines),
    filename: 'oeal-fft-' + lines[0].field,
    csv: function* () {
      yield [
        '曲线',
        '实验 / 工况',
        '字段',
        '起点 / s',
        '终点 / s',
        '采样率 / Hz',
        'N / 1',
        'Δf / Hz',
        '窗函数',
        '去均值 / 1',
        '窗相干增益 / 1',
        '频率 / Hz',
        '单边峰值 / ' + unit,
        '幅值 / dB re 1 ' + unit,
        '来源',
      ]
      for (const [i, l] of lines.entries())
        for (let k = 0; k < l.x.length; k++)
          yield [
            letter(i),
            l.label,
            l.field,
            l.t[0] + l.offset,
            l.t.at(-1) + l.offset,
            l.spec.fs,
            l.spec.n,
            l.spec.df,
            win,
            +p.ac,
            l.spec.cg,
            l.x[k],
            l.amp[k],
            l.amp[k] ? 20 * Math.log10(l.amp[k]) : null,
            l.source,
          ]
    },
  })
}
