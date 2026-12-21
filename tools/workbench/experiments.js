const experiments = D.catalog
const basePath = (e) => '../outputs/workbench-results/' + e.key + '/'
const asset = (e, f) => basePath(e) + f.split('/').map(encodeURIComponent).join('/')
const related = (i) => experiments.filter((e) => e.groups.includes(String(i + 1)))
const moduleLinks = (e) =>
  [...e.groups].map((j) => '<a href="#results/' + j + '">' + modules[j - 1][0] + '</a>').join(' · ')
const isChart = (r) => r[1].filter(quantity).length >= 2
const buttonFor = (e) =>
  '<a class="button result-link" href="#results/' + e.key + '">' + esc(e.title) + ' ↗</a>'
function reportLibrary(id) {
  const e = experiments.find((x) => x.key === id)
  if (e) {
    showResult(e)
    return
  }
  const group = Number(id) || 0,
    groupName = group ? modules[group - 1][0] : '所有环节'
  $('content').innerHTML =
    '<div class="controls"><a class="button" href="#results">全部结果</a>' +
    modules
      .map(
        (m, i) =>
          '<a class="button ' +
          (i + 1 === group ? 'green' : '') +
          '" href="#results/' +
          (i + 1) +
          '">' +
          m[0] +
          ' · ' +
          related(i).length +
          '</a>',
      )
      .join('') +
    '</div><article><div class="row"><h2>' +
    groupName +
    '</h2><small>同一实验可关联多个环节，按来源去重</small></div><div class="controls"><input id="findResult" placeholder="搜索报告、文件或工件编号"><select id="scope"><option>全部来源</option><option>41 份专题报告</option><option>补充实验</option><option>可绘图</option></select><b id="matches"></b></div><div id="resultsTable"></div></article>'
  function update() {
    const list = (group ? related(group - 1) : experiments).filter(
      (e) =>
        [true, e.template, !e.template, e.series.some(isChart)][$('scope').selectedIndex] &&
        [e.title, e.key, e.source.id, ...e.files]
          .join(' ')
          .toLowerCase()
          .includes($('findResult').value.trim().toLowerCase()),
    )
    $('matches').textContent = list.length + ' 项'
    $('resultsTable').innerHTML = table(
      ['类别', '报告与实验', '工程环节', '可绘表 / 文件', '数据来源'],
      list.map((e) => [
        tag(e.template ? '专题报告' : '补充实验', e.template ? '' : 'green'),
        '<a href="#results/' + e.key + '"><b>' + esc(e.title) + ' ↗</b></a><br><small>' + e.key + '</small>',
        moduleLinks(e),
        e.series.filter(isChart).length + ' / ' + e.files.length,
        esc(e.source.branch || '仓库归档') + '<br><small>' + esc(e.source.id || 'evidence') + '</small>',
      ]),
    )
  }
  $('findResult').oninput = $('scope').onchange = update
  update()
}
function showResult(e) {
  const s = e.source
  $('heading').textContent = e.title
  $('subtitle').textContent =
    e.key +
    '　·　' +
    (s.local || s.branch + '　·　工件 ' + s.id + (s.commit ? '　·　' + s.commit.slice(0, 10) : ''))
  const series = e.series.filter(isChart)
  const docs = e.files
    .filter((f) => /\.json$/.test(f))
    .sort((a, b) => Number(!a.endsWith('report.json')) - Number(!b.endsWith('report.json')))
  const report = e.html
    ? '<a class="button" target="_blank" rel="noopener" href="' + asset(e, e.html) + '">打开原报告 ↗</a>'
    : ''
  const gates = {
    cross_compile_passed: '交叉编译',
    p5_gate_passed: 'P5 整体验收',
    processor_validation_passed: '处理器仿真',
  }
  const evidence = e.checks
    .map(
      ([file, ok, field]) =>
        '<a target="_blank" href="' +
        asset(e, file) +
        '">' +
        tag(file + ' · ' + (gates[field] || '') + (ok ? '通过' : '未通过'), ok ? 'green' : 'red') +
        '</a>',
    )
    .join(' ')
  const names = {
    target: '编译目标',
    compiler: '编译器',
    pil_status: 'PIL 运行状态',
    machine: '仿真平台',
    cpu: '处理器',
    vector_count: '向量数 / 1',
    invalid_count: '无效输入数 / 1',
    hardware_measured: '硬件实测',
    pole_pairs: '极对数 p / 1',
    offset_rad: '角度偏移 / rad',
    absolute_offset_rad: '绝对角度偏移 / rad',
    amplitude_wb: '磁链幅值 / Wb',
    reverse_amplitude_wb: '反向磁链幅值 / Wb',
  }
  const summary = Object.entries(e.summary || {})
    .map(
      ([f, r]) =>
        '<h3>' +
        esc(f) +
        '</h3>' +
        table(
          ['指标', '记录值'],
          Object.entries(r).map(([k, v]) => [esc(names[k] || k), esc(v)]),
        ),
    )
    .join('')
  const matrices = Object.entries(e.matrices || {})
    .map(
      ([f, rows]) =>
        '<details><summary>相电感矩阵 L / H · ' +
        esc(f) +
        '</summary>' +
        table(
          ['行 / 列', '1', '2', '3'],
          rows.map((r, i) => [i + 1, ...r.map((v) => v.toExponential(10))]),
        ) +
        '</details>',
    )
    .join('')
  $('content').innerHTML =
    '<div class="row"><div><a href="#results">← 结果库</a>　' +
    moduleLinks(e) +
    '</div><div class="controls">' +
    report +
    (e.key === 'host-pulses' ? '<a href="#signals" class="button">跨宿主差值分析</a>' : '') +
    '</div></div>' +
    '<article><div class="row"><h2>实验记录</h2>' +
    tag(e.template ? '已关联专题报告' : '补充实验') +
    '</div><p>' +
    e.files.length +
    ' 个文件　·　' +
    series.length +
    ' 张可绘数据表　·　' +
    (s.commit
      ? '来源提交 <a href="' + repo + 'commit/' + s.commit + '">' + s.commit.slice(0, 12) + '</a>'
      : '固定归档') +
    '</p>' +
    (s.sha256 ? '<small style="overflow-wrap:anywhere">ZIP SHA-256　' + s.sha256 + '</small>' : '') +
    '<p>' +
    evidence +
    '</p><small>状态仅对应各自的验证文件。UI 检查只验证交互。报告保留发布时的格式和结论，统一图表使用选定工件中的数据。</small>' +
    (e.key === 'p7-dq' ? '<p><a href="#results/p7-dq-report">查看后续仅含坐标记录的工件 →</a></p>' : '') +
    summary +
    matrices +
    '</article>' +
    (series.length
      ? '<article id="explorer"></article>'
      : '<article><h2>结构化记录</h2><p>此来源没有可确认双轴物理量的 CSV。请查阅原报告或记录。</p>' +
        docs
          .slice(0, 8)
          .map((f) => '<p><a target="_blank" href="' + asset(e, f) + '">' + esc(f) + ' ↗</a></p>')
          .join('') +
        '</article>') +
    '<article><details id="filedrawer"><summary>原始文件与附件 · ' +
    e.files.length +
    '</summary><div class="controls"><input id="filename" placeholder="筛选文件名"></div><div id="rawFiles"></div></details></article>'
  const files = () =>
    ($('rawFiles').innerHTML = e.files
      .filter((f) => f.toLowerCase().includes($('filename').value.toLowerCase()))
      .map(
        (f) =>
          '<p style="overflow-wrap:anywhere"><a target="_blank" rel="noopener" href="' +
          asset(e, f) +
          '">' +
          esc(f) +
          ' ↗</a></p>',
      )
      .join(''))
  $('filename').oninput = files
  $('filedrawer').ontoggle = files
  $('content').firstElementChild.insertAdjacentHTML('afterend', Lab.modeLinks(e.key, '<b>关联分析</b>'))
  if (series.length) explore(e, series)
}
const quantities = {
  sample_index: ['记录序号 n', '1'],
  elapsed_ns: ['耗时 Δt', 'ns'],
  duration_ns: ['持续时间 Δt', 'ns'],
  duration_s: ['持续时间 Δt', 's'],
  enabled: ['使能标志', '1'],
  voltage_limited: ['电压限幅标志', '1'],
  radial_layer: ['径向层号', '1'],
  tangential_layer: ['切向层号', '1'],
  slot: ['槽号', '1'],
  turns: ['匝数 N', '1'],
  time_s: ['时间 t', 's'],
  time_ms: ['时间 t', 'ms'],
  time_us: ['时间 t', 'µs'],
  angle_deg: ['角度 θ', '°'],
  relative_deg: ['相对角 Δθ', '°'],
  relative_angle_deg: ['相对角 Δθ', '°'],
  actual_angle_deg: ['实际角 θ', '°'],
  electrical_rad: ['电角度 θₑ', 'rad'],
  theta_rad: ['角度 θ', 'rad'],
  phi_rad: ['角度 φ', 'rad'],
  x_m: ['位置 x', 'm'],
  y_m: ['位置 y', 'm'],
  y_mid_m: ['中点位置 y', 'm'],
  length_m: ['长度 L', 'm'],
  id_a: ['d 轴电流 i_d', 'A'],
  iq_a: ['q 轴电流 i_q', 'A'],
  ia_a: ['A 相电流 i_a', 'A'],
  ib_a: ['B 相电流 i_b', 'A'],
  ic_a: ['C 相电流 i_c', 'A'],
  r_d_a: ['d 轴给定电流 r_d', 'A'],
  r_q_a: ['q 轴给定电流 r_q', 'A'],
  y_d_a: ['d 轴测量电流 y_d', 'A'],
  y_q_a: ['q 轴测量电流 y_q', 'A'],
  w_d_v: ['d 轴注入电压 w_d', 'V'],
  w_q_v: ['q 轴注入电压 w_q', 'V'],
  u_d_v: ['d 轴控制电压 u_d', 'V'],
  u_q_v: ['q 轴控制电压 u_q', 'V'],
  x_d_v: ['d 轴总指令电压 x_d', 'V'],
  x_q_v: ['q 轴总指令电压 x_q', 'V'],
  hold_d_v: ['d 轴保持电压', 'V'],
  hold_q_v: ['q 轴保持电压', 'V'],
  iq_reference_a: ['q 轴参考电流 i_q*', 'A'],
  id_reference_a: ['d 轴参考电流 i_d*', 'A'],
  reference_a: ['参考电流 i*', 'A'],
  flux_d_wb: ['d 轴磁链 ψ_d', 'Wb'],
  flux_q_wb: ['q 轴磁链 ψ_q', 'Wb'],
  rotor_angle_rad: ['机械角 θ_m', 'rad'],
  speed_rad_s: ['机械角速度 ω_m', 'rad/s'],
  bus_v: ['母线电压 U_dc', 'V'],
  gap_radial_t: ['气隙径向磁通密度 B_r', 'T'],
  gap_tangent_t: ['气隙切向磁通密度 B_t', 'T'],
  copper_loss_w: ['铜耗 P_Cu', 'W'],
  vd_v: ['d 轴电压 v_d', 'V'],
  vq_v: ['q 轴电压 v_q', 'V'],
  torque_nm: ['转矩 T', 'N·m'],
  shaft_nm: ['轴转矩 T_shaft', 'N·m'],
  shaft_torque_nm: ['轴转矩 T_shaft', 'N·m'],
  fe_torque_nm: ['有限元转矩 T_FE', 'N·m'],
  reaction_torque_nm: ['反力矩 T_r', 'N·m'],
  cog_torque_nm: ['齿槽转矩 T_cog', 'N·m'],
  motor_speed_rad_s: ['电机角速度 ω_m', 'rad/s'],
  mechanical_speed_rad_s: ['机械角速度 ω_m', 'rad/s'],
  omega_rad_s: ['角速度 ω', 'rad/s'],
  joint_angle_rad: ['关节角 θ_j', 'rad'],
  motor_angle_rad: ['电机角 θ_m', 'rad'],
  b_t: ['磁通密度 B', 'T'],
  h_am: ['磁场强度 H', 'A/m'],
  bx_t: ['磁通密度 B_x', 'T'],
  by_t: ['磁通密度 B_y', 'T'],
  br_t: ['径向磁通密度 B_r', 'T'],
  bt_t: ['切向磁通密度 B_t', 'T'],
  temperature_c: ['温度 T', '°C'],
  winding_c: ['绕组温度 T_w', '°C'],
  case_c: ['壳体温度 T_c', '°C'],
  core_c: ['铁芯温度 T_core', '°C'],
  board_c: ['板温 T_b', '°C'],
  junction_c: ['结温 T_j', '°C'],
  sink_c: ['散热器温度 T_s', '°C'],
  jump_k: ['温度跳变 ΔT', 'K'],
  error_k: ['温差 ΔT', 'K'],
  copper_w: ['铜耗 P_Cu', 'W'],
  device_w: ['器件损耗 P_dev', 'W'],
  copper_j: ['铜耗能量 E_Cu', 'J'],
  balance_j: ['能量残差 ΔE', 'J'],
  actual_r_ohm: ['实际电阻 R', 'Ω'],
  residual_w: ['功率残差 ΔP', 'W'],
  node: ['节点编号', '1'],
  index: ['样本序号', '1'],
  tick: ['离散时钟序号', '1'],
  nodes: ['节点数', '1'],
  elements: ['单元数', '1'],
  duty_a: ['A 相占空比 d_a', '1'],
  duty_b: ['B 相占空比 d_b', '1'],
  duty_c: ['C 相占空比 d_c', '1'],
}
const units = {
  w_per_m2: ['热流密度', 'W/m²'],
  w_m2: ['热流密度', 'W/m²'],
  w_m3: ['体积功率密度', 'W/m³'],
  a_per_m2: ['电流密度', 'A/m²'],
  a_per_m: ['磁场强度', 'A/m'],
  rad_s: ['角速度', 'rad/s'],
  w_k: ['热导', 'W/K'],
  ohm: ['电阻', 'Ω'],
  wb: ['磁链', 'Wb'],
  nm: ['转矩', 'N·m'],
  rad: ['角度', 'rad'],
  deg: ['角度', '°'],
  j: ['能量', 'J'],
  w: ['功率', 'W'],
  v: ['电压', 'V'],
  t: ['磁通密度', 'T'],
  k: ['温差', 'K'],
  m: ['长度', 'm'],
}
function quantity(field) {
  const k = field.toLowerCase()
  if (quantities[k]) return quantities[k]
  if (k.endsWith('_wb_per_m')) return ['磁矢势 ' + field, 'Wb/m']
  if (k.endsWith('_h_per_m')) return ['磁导率 ' + field, 'H/m']
  if (k.endsWith('_w_m')) return ['单位长度热流 ' + field, 'W/m']
  if (k.endsWith('_mean_c')) return ['平均温度 ' + field, '°C']
  if (k === 'peak_k') return ['峰值温度量 ' + field, 'K']
  if (/^emf_[abc]_600rpm$/.test(k)) return ['反电动势 ' + field, 'V']
  for (const [prefix, label] of Object.entries({
    reference_: '参考',
    native_: '原生',
    measured_: '测量',
    actual_: '实际',
    predicted_: '预测',
    c_: 'C 内核',
  })) {
    if (k.startsWith(prefix) && quantities[k.slice(prefix.length)]) {
      const [q, u] = quantities[k.slice(prefix.length)]
      return [label + q, u]
    }
  }
  if (/^(?:.*_)?(?:current|i[abcdq]|ref|limit|error|phase|peak|rms)_a$/.test(k) && !/^current_[abc]$/.test(k))
    return ['电流 ' + field, 'A']
  if (
    /^(?:.*_)?(?:temperature|temp|winding|case|board|core|sink|ambient|junction|exact|predicted|analytic|left|right|peak|min|measurement|initial)_c$/.test(
      k,
    )
  )
    return ['温度 ' + field, '°C']
  for (const [suffix, [q, u]] of Object.entries(units))
    if (k.endsWith('_' + suffix)) return [q + ' ' + field, u]
  return null
}
const fieldLabel = (f) => quantity(f).join(' / ') + ' · ' + f
const opt = (v, t) => '<option value="' + esc(v) + '">' + esc(t) + '</option>'
function csvRow(line) {
  if (!line.includes('"')) return line.split(',')
  const out = []
  let cell = '',
    quoted = false
  for (let i = 0; i < line.length; i++) {
    const c = line[i]
    if (c === '"' && quoted && line[i + 1] === '"') {
      cell += '"'
      i++
    } else if (c === '"') quoted = !quoted
    else if (c === ',' && !quoted) {
      out.push(cell)
      cell = ''
    } else cell += c
  }
  if (quoted) throw Error('CSV 引号未闭合')
  return out.concat(cell)
}
function explore(e, series) {
  const box = $('explorer')
  const nameOf = (f) =>
    e.metrics?.[f] ? (e.metrics[f].passed ? '修复后 · 通过' : '初始方案 · 未通过') + ' · ' + f : f
  const score = ([f, h]) =>
    (h.includes('time_s') ? 20 : 0) +
    (/baseline|nominal|forward|training|timeseries\.csv/.test(f) ? 5 : 0) +
    (h.includes('iq_a') || h.includes('winding_c') ? 3 : 0)
  series.sort((a, b) => score(b) - score(a))
  box.innerHTML =
    '<div class="row"><h2>统一绘图</h2><a id="downloadTable" download>下载原始 CSV ↓</a></div><div class="controls"><label>数据表 <select id="dataset">' +
    series.map(([f], i) => opt(i, f)).join('') +
    '</select></label></div><div id="view"></div>'
  $('view').insertAdjacentHTML('beforebegin', '<div id="labJump"></div>')
  for (const [i, [f]] of series.entries()) $('dataset').options[i].textContent = nameOf(f)
  function load() {
    const [file, head] = series[+$('dataset').value],
      view = $('view')
    $('labJump').innerHTML = ''
    $('downloadTable').href = asset(e, file)
    view.textContent = '正在读取原始数据…'
    const script = document.createElement('script')
    script.src = asset(e, file) + '.js'
    script.onerror = () => {
      if ($('view') === view && series[+$('dataset').value][0] === file)
        view.textContent = '找不到离线数据文件。请按数据说明恢复对应工件。'
      script.remove()
    }
    script.onload = () => {
      script.remove()
      if ($('view') !== view || series[+$('dataset').value][0] !== file) return
      try {
        const rows = script.rows.trimEnd().split(/\r?\n/).slice(1)
        if (!rows.length) throw Error('表内无样本')
        renderData(view, e, file, head, rows)
        const m = e.metrics?.[file]
        if (m)
          view.insertAdjacentHTML(
            'afterbegin',
            table(
              ['稳态误差 / A', '超调 / A', '调节时间 / s', 'd 轴峰值绝对值 / A'],
              [[m.steady_error_a, m.overshoot_a, m.settling_time_s ?? '未达到', m.peak_abs_id_a]],
            ),
          )
      } catch (err) {
        view.textContent = '无法绘图 · ' + err.message
      }
    }
    document.head.append(script)
  }
  $('dataset').onchange = load
  load()
}

const escapeCSV = (s) => '"' + String(s).replaceAll('"', '""') + '"'
function downloadText(name, text, type) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type }))
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 5000)
}
function axisTicks(min, max, n) {
  if (min === max) {
    const pad = Math.abs(min) * 0.05 || 1
    min -= pad
    max += pad
  }
  const raw = (max - min) / n,
    p = 10 ** Math.floor(Math.log10(raw)),
    step = ([1, 2, 2.5, 5, 10].find((v) => v * p >= raw) || 10) * p
  const lo = Math.floor(min / step) * step,
    hi = Math.ceil(max / step) * step
  const values = Array.from({ length: Math.round((hi - lo) / step) + 1 }, (_, i) =>
    Math.abs(lo + i * step) < step * 1e-8 ? 0 : lo + i * step,
  )
  const offset = Math.abs(lo) > step * 1e5 ? lo : 0
  const fmt = (v) => {
    const x = v - offset
    return !x
      ? '0'
      : Math.abs(x) < 0.001 || Math.abs(x) >= 1e5
        ? x.toExponential(3)
        : String(+x.toPrecision(7))
  }
  return { lo, hi, values, fmt, offset }
}
function renderData(view, e, file, head, rows) {
  const fields = head.filter(quantity),
    limit = 20000
  const selection = (id, label) => '<label>' + label + ' <select id="' + id + '"></select></label>'
  const preferred = (list, options) => list.find((s) => options.includes(s)) || options[0]
  const x = preferred(
    [
      'time_s',
      'time_ms',
      'time_us',
      'relative_deg',
      'relative_angle_deg',
      'angle_deg',
      'x_m',
      'y_m',
      'phi_rad',
      'h_am',
      'id_A',
      'index',
    ],
    fields,
  )
  const selector = (opts) => opts.map((f) => opt(f, fieldLabel(f))).join('')
  view.innerHTML =
    '<div class="controls">' +
    selection('axisX', '横轴') +
    selection('axisY', '纵轴') +
    selection('axisZ', '同单位对照') +
    '</div><div class="controls"><label>起始行 <input type="number" min="1" max="' +
    rows.length +
    '" value="1" id="startRow" style="width:110px"></label><button id="prevRows">上一段</button><button id="nextRows">下一段</button><small>' +
    rows.length.toLocaleString() +
    ' 行 · 每段最多 20,000 行 · 逐行显示</small></div><div id="figure"></div>'
  $('axisX').innerHTML = selector(fields)
  $('axisX').value = x
  function setY() {
    const options = fields.filter((f) => f !== $('axisX').value)
    $('axisY').innerHTML = selector(options)
    $('axisY').value = preferred(
      [
        'iq_a',
        'winding_c',
        'temperature_c',
        'torque_nm',
        'fe_torque_nm',
        'lambda_d_wb',
        'actual_d_wb',
        'lambda_a_wb',
        'psi_d_Wb',
        'joint_angle_rad',
        'b_t',
        'bx_t',
        'br_t',
        'jump_k',
        'left_flux_right_w_per_m2',
      ],
      options,
    )
    setZ()
  }
  function setZ() {
    const y = $('axisY').value
    const same = fields.filter((f) => f !== y && f !== $('axisX').value && quantity(f)[1] === quantity(y)[1])
    $('axisZ').innerHTML = opt('', '无') + selector(same)
    const ref = [
      'reference_' + y,
      y.replace('actual_', 'predicted_'),
      y === 'iq_a' ? 'iq_reference_a' : '',
      y === 'temperature_c' ? 'exact_c' : '',
    ].find((f) => same.includes(f))
    if (ref) $('axisZ').value = ref
    draw()
  }
  function draw() {
    const start = Math.min(rows.length, Math.max(1, Math.floor(+$('startRow').value) || 1)) - 1
    $('startRow').value = start + 1
    $('prevRows').disabled = start === 0
    $('nextRows').disabled = start + limit >= rows.length
    const keys = [$('axisX').value, $('axisY').value, $('axisZ').value].filter(Boolean)
    Lab.experimentActions(e, file, keys[1])
    const indices = keys.map((f) => head.indexOf(f)),
      section = rows.slice(start, start + limit)
    const data = []
    for (let i = 0; i < section.length; i++) {
      const row = csvRow(section[i])
      const nums = indices.map((j) => (row[j]?.trim() ? Number(row[j]) : NaN))
      if (row.length === head.length && nums.every(Number.isFinite)) data.push([...nums, start + i + 1])
    }
    const fig = $('figure')
    if (!data.length) {
      fig.textContent = '当前列与行段无有效数值，请更换列或下载原表。'
      return
    }
    const stats = indices.map((_, j) => {
      const vs = data.map((r) => r[j])
      return [Math.min(...vs), Math.max(...vs)]
    })
    const ax = axisTicks(...stats[0], 7),
      ay = axisTicks(
        Math.min(...stats.slice(1).map((v) => v[0])),
        Math.max(...stats.slice(1).map((v) => v[1])),
        6,
      )
    const X = (v) => 153 + ((v - ax.lo) / (ax.hi - ax.lo)) * 930,
      Y = (v) => 473 - ((v - ay.lo) / (ay.hi - ay.lo)) * 320
    const point = (u, v) => u.toFixed(3) + ' ' + v.toFixed(3)
    const colors = ['#007a73', '#b74b1e']
    const text = (u, v, t, anchor = 'middle', size = 14) =>
      '<text x="' +
      u +
      '" y="' +
      v +
      '" text-anchor="' +
      anchor +
      '" font-size="' +
      size +
      '">' +
      esc(t) +
      '</text>'
    const line = (x, y, x2, y2, color = '#d4e1e7') =>
      '<path d="M' + point(x, y) + ' L' + point(x2, y2) + '" stroke="' + color + '" fill="none"/>'
    const axisName = (key, axis) =>
      quantity(key).join(' / ') + (axis.offset ? ' （刻度基准 ' + axis.offset + '，读数需加基准）' : '')
    const curve =
      data.length > 1 &&
      data.every((r, i) => !i || r[0] > data[i - 1][0]) &&
      [
        'time_s',
        'time_ms',
        'time_us',
        'tick',
        'relative_deg',
        'relative_angle_deg',
        'angle_deg',
        'h_am',
      ].includes(keys[0])
    const label = e.title + ' · ' + file
    let svg =
      '<rect width="1140" height="592" fill="white"/><g font-family="Segoe UI,Microsoft YaHei,sans-serif" fill="#153345">' +
      text(26, 29, e.title, 'start', 18) +
      text(26, 53, file, 'start', 13)
    keys.slice(1).forEach((k, i) => {
      svg +=
        '<path d="M30 ' +
        (78 + i * 24) +
        'h42" stroke="' +
        colors[i] +
        '" stroke-width="3" stroke-dasharray="' +
        (i ? '7 4' : 'none') +
        '"/>' +
        text(86, 83 + i * 24, fieldLabel(k), 'start')
    })
    svg +=
      text(1100, 82, curve ? '逐点连线' : '原始散点', 'end') +
      text(
        1100,
        106,
        'N = ' + data.length + ' · 第 ' + (start + 1) + '–' + (start + section.length) + ' 行',
        'end',
      )
    svg += text(
      22,
      137,
      '纵轴　' +
        (keys.length > 2
          ? quantity(keys[1])[0] +
            '、' +
            quantity(keys[2])[0] +
            ' / ' +
            quantity(keys[1])[1] +
            (ay.offset ? '　刻度基准 ' + ay.offset : '')
          : axisName(keys[1], ay)),
      'start',
      15,
    )
    for (const t of ax.values)
      svg += line(X(t), 153, X(t), 473, t ? '#d4e1e7' : '#8199a8') + text(X(t), 497, ax.fmt(t))
    for (const t of ay.values)
      svg += line(153, Y(t), 1083, Y(t), t ? '#d4e1e7' : '#8199a8') + text(142, Y(t) + 5, ay.fmt(t), 'end')
    svg +=
      line(153, 153, 153, 473, '#436175') +
      line(153, 473, 1083, 473, '#436175') +
      text(618, 530, '横轴　' + axisName(keys[0], ax) + ' · ' + keys[0], 'middle', 16)
    svg += text(
      26,
      567,
      'OEAL  ·  ' +
        e.key +
        '  ·  ' +
        (e.source.id ? '工件 ' + e.source.id + '  SHA-256 ' + e.source.sha256.slice(0, 14) : e.source.local) +
        '  ·  无效行 ' +
        (section.length - data.length),
      'start',
      13,
    )
    keys.slice(1).forEach((k, j) => {
      const d = data
        .map(
          (r, i) =>
            (curve && i && data[i - 1].at(-1) + 1 === r.at(-1) ? 'L' : 'M') +
            point(X(r[0]), Y(r[j + 1])) +
            (curve ? '' : 'h0.01'),
        )
        .join('')
      svg +=
        '<path fill="none" stroke="' +
        colors[j] +
        '" stroke-width="' +
        (curve ? 2.2 : 4) +
        '" stroke-linecap="round" stroke-dasharray="' +
        (curve && j ? '7 4' : 'none') +
        '" d="' +
        d +
        '"/>'
    })
    svg += '</g>'
    fig.innerHTML =
      '<div class="scroll"><svg id="expPlot" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="' +
      esc(label + ' ' + keys.map(fieldLabel).join(' ')) +
      '" width="1140" height="592" viewBox="0 0 1140 592" tabindex="0">' +
      svg +
      '<g id="pick"></g></svg></div><div id="values"></div><div class="controls"><button id="savePlot">导出矢量图 SVG</button><button id="saveRows">导出当前段 CSV</button><small>指针定位最近样点，← → 逐行查看。无效行 ' +
      (section.length - data.length) +
      '，不补零。</small></div>' +
      table(
        ['物理量 / 单位 · 字段', '最小值', '最大值'],
        keys.map((k, i) => [esc(fieldLabel(k)), ...stats[i].map((v) => v.toPrecision(9))]),
      )
    const plot = $('expPlot')
    let cursor = 0
    function read(i) {
      cursor = Math.max(0, Math.min(data.length - 1, i))
      const row = data[cursor]
      $('pick').innerHTML =
        line(X(row[0]), 153, X(row[0]), 473, '#365166') +
        keys
          .slice(1)
          .map(
            (_, j) =>
              '<circle cx="' +
              X(row[0]) +
              '" cy="' +
              Y(row[j + 1]) +
              '" r="5" stroke="white" fill="' +
              colors[j] +
              '"/>',
          )
          .join('')
      $('values').textContent =
        '第 ' +
        row.at(-1) +
        ' 行　' +
        keys.map((k, i) => quantity(k)[0] + ' = ' + row[i].toPrecision(9) + ' ' + quantity(k)[1]).join('　')
    }
    read(0)
    plot.onpointermove = (ev) => {
      const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(plot.getScreenCTM().inverse())
      let best = Infinity,
        pos = 0
      data.forEach((r, i) => {
        const d =
          (p.x - X(r[0])) ** 2 +
          (curve ? 0 : Math.min(...keys.slice(1).map((_, j) => (p.y - Y(r[j + 1])) ** 2)))
        if (d < best) {
          best = d
          pos = i
        }
      })
      read(pos)
    }
    plot.onkeydown = (ev) => {
      if (['ArrowLeft', 'ArrowRight'].includes(ev.key)) {
        ev.preventDefault()
        read(cursor + (ev.key === 'ArrowLeft' ? -1 : 1))
      }
    }
    const name = [e.key, file.replaceAll('/', '-'), ...keys, start + 1].join('-')
    $('savePlot').onclick = () => {
      const copy = plot.cloneNode(true)
      copy.querySelector('#pick').remove()
      downloadText(name + '.svg', new XMLSerializer().serializeToString(copy), 'image/svg+xml')
    }
    $('saveRows').onclick = () =>
      downloadText(
        name + '.csv',
        '\uFEFF' +
          [
            ['source_row / 1', ...keys.map(fieldLabel)].map(escapeCSV).join(','),
            ...data.map((r) => [r.at(-1), ...r.slice(0, -1)].join(',')),
          ].join('\r\n'),
        'text/csv;charset=utf-8',
      )
  }
  $('axisX').onchange = setY
  $('axisY').onchange = setZ
  $('axisZ').onchange = $('startRow').onchange = draw
  $('prevRows').onclick = () => {
    $('startRow').value = +$('startRow').value - limit
    draw()
  }
  $('nextRows').onclick = () => {
    $('startRow').value = +$('startRow').value + limit
    draw()
  }
  setY()
}
