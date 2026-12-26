const mapAxes = {
  d: ['d 轴磁链 ψ_d', 'Wb'],
  q: ['q 轴磁链 ψ_q', 'Wb'],
  flux: ['磁链模 |ψ|', 'Wb'],
  torque: ['有限元转矩 T', 'N·m'],
  dq: ['dq 转矩 T_dq', 'N·m'],
  zero: ['零序磁链 ψ₀', 'Wb'],
  radial: ['气隙径向磁通密度 B_r', 'T'],
  tangent: ['气隙切向磁通密度 B_t', 'T'],
}
function motorGrid(angle) {
  const samples = publicMotor.map.samples.filter((r) => r[0] === angle).map((r) => r.slice(1))
  M.check(samples.length === 9, '机械角不在原始采样表中。')
  return {
    key: 'spmsm-001',
    label: 'θₘ = ' + angle + '°',
    path: 'plant.json.gz · θₘ=' + angle + '°',
    angle,
    columns: publicMotor.map.columns.slice(1),
    samples,
    split: samples.map(() => '原生场点'),
  }
}
function mapRecord(rec, what) {
  const [name, unit] = mapAxes[what]
  const indexes =
    rec.key === 'spmsm-001'
      ? { d: 2, q: 3, zero: 4, torque: 5, radial: 6, tangent: 7 }
      : { d: 2, q: 3, torque: 4, dq: 5 }
  const values = rec.samples.map((v) => (what === 'flux' ? Math.hypot(v[2], v[3]) : v[indexes[what]]))
  M.check(values.every(Number.isFinite), '网格内存在缺失或非有限输入。')
  return { ...rec, name, unit, values, stats: M.stats(values), what }
}
function mapDelta(a, b) {
  const lookup = new Map(b.samples.map(([x, y], i) => [x + ',' + y, b.values[i]]))
  const other = a.samples.map(([x, y]) => lookup.get(x + ',' + y))
  M.check(
    a.key === b.key && a.samples.length === b.samples.length && other.every(Number.isFinite),
    '磁图差值要求同一物理模型、相同的 d/q 电流坐标。',
  )
  const values = a.values.map((v, j) => v - other[j])
  return {
    ...a,
    name: 'Δ · ' + a.name,
    label: a.label + ' − ' + b.label,
    diff: true,
    a,
    b,
    other,
    values,
    stats: M.stats(values),
  }
}
function mapGrid(r) {
  const order = (a, b) => a - b
  const xs = [...new Set(r.samples.map((s) => s[0]))].sort(order)
  const ys = [...new Set(r.samples.map((s) => s[1]))].sort(order)
  const pairs = new Map(r.samples.map(([x, y], i) => [x + ',' + y, i]))
  const faces = []
  for (let i = 0; i < xs.length - 1; i++)
    for (let j = 0; j < ys.length - 1; j++) {
      const ids = [
        [i, j],
        [i + 1, j],
        [i + 1, j + 1],
        [i, j + 1],
      ].map(([a, b]) => pairs.get(xs[a] + ',' + ys[b]))
      if (ids.every(Number.isInteger)) faces.push(ids)
    }
  return { xs, ys, faces }
}
function mapPanel(r, i, state, scale) {
  const { xs, ys, faces } = mapGrid(r),
    unit = r.unit
  const source = r.diff ? r.a.path + ' − ' + r.b.path : r.path
  const id = 'field' + i
  const title = r.name + ' / ' + unit
  const X = 398,
    Y = 472,
    S = 175,
    Z = 230
  const low = xs[0],
    high = xs.at(-1),
    y0 = ys[0],
    y1 = ys.at(-1)
  const xNorm = (v) => (2 * (v - low)) / (high - low) - 1
  const yNorm = (v) => (2 * (v - y0)) / (y1 - y0) - 1
  const zNorm = (v) => (scale.hi === scale.lo ? 0.5 : (v - scale.lo) / (scale.hi - scale.lo))
  const base =
    txt(20, 31, title, 'start', 20, '#173d53', 650, 520) +
    txt(906, 31, r.label, 'end', 15, '#17556a', 600, 350) +
    txt(
      20,
      59,
      'X · d 轴电流 i_d / A　　Y · q 轴电流 i_q / A　　Z · ' +
        title +
        '　　N = ' +
        r.values.length +
        '　·　' +
        xs.length +
        ' × ' +
        ys.length,
      'start',
      15,
      '#435f72',
      500,
      880,
    ) +
    txt(
      20,
      84,
      '色标 · ' +
        title +
        '　·　' +
        (state.surface ? '网格面按四角均值着色，圆点表示原始采样值' : '散点按原始采样值着色') +
        '　·　坐标轴独立缩放',
      'start',
      13,
      '#566d7b',
      400,
      880,
    ) +
    scaleBar('magMap' + i, 787, 176, 440, scale, unit) +
    txt(21, 796, 'OEAL　·　' + recordInfo(r) + '　·　' + source, 'start', 12, '#506c80', 400, 880) +
    txt(
      21,
      819,
      r.key === 'spmsm-001'
        ? 'SPMSM_001 · xFEMM · θₘ 为机械角 · 原始采样网格'
        : r.key === 'p7-femm-nonlinear'
          ? 'FEMM · 固定角度 0°，仅限训练点网格'
          : 'Baldor · 外部来源 · dq 峰值约定 · 源数据未提供温度',
      'start',
      13,
      '#506c80',
    ) +
    '<g id="mapBody' +
    i +
    '"></g><g class="interactive" id="mapCursor' +
    i +
    '"></g>'
  const card = figureCard(
    i,
    (r.diff ? 'A − B' : letter(i)) + '　' + r.label,
    svgBox(930, 836, title + ' · ' + r.label, base, id, 'orbit'),
  )
  let points = [],
    selected = r.stats.index,
    view
  function probe(j) {
    selected = clamp(j, 0, r.samples.length - 1)
    const [a, b] = r.samples[selected],
      p = points[selected]
    $('mapCursor' + i).innerHTML =
      '<circle cx="' +
      p.x +
      '" cy="' +
      p.y +
      '" r="6" fill="none" stroke="#fff" stroke-width="4"/><circle cx="' +
      p.x +
      '" cy="' +
      p.y +
      '" r="6" fill="none" stroke="#102e43" stroke-width="2"/>'
    const part =
      { train: '训练', training: '训练', holdout: '留出', validation: '验证' }[r.split[selected]] ||
      r.split[selected]
    $('reading' + i).textContent =
      'i_d = ' +
      fmt(a) +
      ' A　i_q = ' +
      fmt(b) +
      ' A　·　' +
      part +
      '\n' +
      r.name +
      ' = ' +
      fmt(r.values[selected], 10) +
      ' ' +
      unit
  }
  function draw() {
    const az = (state.az * Math.PI) / 180,
      el = (state.el * Math.PI) / 180
    const c = Math.cos(az),
      s = Math.sin(az),
      se = Math.sin(el),
      ce = Math.cos(el)
    function project(x, y, z) {
      const v = s * x + c * y
      return {
        x: X + S * (c * x - s * y),
        y: Y + S * se * v - Z * ce * z,
        depth: v * S * ce + Z * se * z,
        order: v,
      }
    }
    const edge = (a, b, color, width = 1, dash = 'none') => ln(a.x, a.y, b.x, b.y, color, width, dash)
    const sx = s >= 0 ? 1 : -1,
      sy = c >= 0 ? 1 : -1
    const minX = Math.min(...[-1, 1].flatMap((x) => [-1, 1].map((y) => project(x, y, 0).x)))
    const u = project(-sy, sx, 0)
    const axisX = minX - 28
    let axes = ''
    const grid = '#cbd9e2'
    const reserved = []
    // At a shallow elevation both front edges converge at a single corner.
    // Position labels in screen space, keeping their tick leaders tied to the axes.
    function place(pt, nx, ny, label, axisName = false) {
      const hw = axisName ? 34 : Math.max(10, 5 * label.length + 3)
      const offsets = axisName ? [58, 75, 95] : [20, 33, 46, 60, 76]
      for (const d of offsets)
        for (const shift of [0, 12, -12, 24, -24, 40, -40]) {
          const px = pt.x + nx * d + ny * shift,
            py = pt.y + ny * d - nx * shift
          if (px - hw < 8 || px + hw > 769 || py < 134 || py > 762) continue
          if (reserved.some(([x, y, w]) => Math.abs(px - x) < w + hw + 3 && Math.abs(py - y) < 23)) continue
          reserved.push([px, py, hw])
          const leader =
            !axisName && (shift !== 0 || d > 20)
              ? ln(pt.x + nx * 6, pt.y + ny * 6, px - (px - pt.x) * 0.4, py - (py - pt.y) * 0.4, '#7891a3')
              : ''
          return (
            leader + txt(px, py + 4, label, 'middle', axisName ? 15 : 14, '#174059', axisName ? 650 : 400)
          )
        }
      return ''
    }
    for (let k = 0; k <= 4; k++) {
      const t = k / 2 - 1
      axes +=
        edge(project(t, -1, 0), project(t, 1, 0), grid) + edge(project(-1, t, 0), project(1, t, 0), grid)
    }
    // The two position axes follow the front edges, with ticks offset outwards.
    function drawAxis(which) {
      const xAxis = which === 'x'
      const at = (t) => (xAxis ? project(t, sy, 0) : project(sx, t, 0))
      const p = at(-1),
        q = at(1)
      const len = Math.hypot(q.x - p.x, q.y - p.y),
        mid = at(0)
      let nx = (q.y - p.y) / len,
        ny = (p.x - q.x) / len
      if (nx * (mid.x - X) + ny * (mid.y - Y) < 0) {
        nx = -nx
        ny = -ny
      }
      const count = len < 150 ? 2 : 4
      let body = edge(p, q, '#294f69', 1.6)
      for (let k = 0; k <= count; k++) {
        const t = k / count,
          pt = at(2 * t - 1)
        const v = xAxis ? low + (high - low) * t : y0 + (y1 - y0) * t
        body += ln(pt.x, pt.y, pt.x + nx * 6, pt.y + ny * 6, '#294f69')
        body += place(pt, nx, ny, fmt(v, 4))
      }
      const label = xAxis ? 'i_d / A' : 'i_q / A'
      body += place(mid, nx, ny, label, true)
      return body
    }
    const zValues =
      scale.hi === scale.lo
        ? [scale.lo]
        : Array.from({ length: 5 }, (_, k) => scale.lo + ((scale.hi - scale.lo) * k) / 4)
    const zFmt = tickFormat(zValues)
    for (const z of zValues) {
      const h = zNorm(z),
        v = u.y - Z * ce * h
      reserved.push([axisX - 54, v, 52])
      axes +=
        edge(project(-sx, -sy, h), project(sx, -sy, h), grid, 0.9, '4 4') +
        edge(project(-sx, -sy, h), project(-sx, sy, h), grid, 0.9, '4 4')
      axes += ln(axisX, v, minX, v, grid) + txt(axisX - 7, v + 4, zFmt(z), 'end', 13, '#355469', 400, 94)
    }
    axes += ln(axisX, u.y, axisX, u.y - Z * ce, '#294f69', 1.5)
    axes += txt(axisX, u.y - Z * ce - 14, 'Z / ' + unit, 'middle', 14, '#174059', 650)
    points = r.samples.map(([x, y], j) => project(xNorm(x), yNorm(y), zNorm(r.values[j])))
    let body = ''
    if (state.surface) {
      const ordered = faces
        .map((ids) => ({ ids, order: ids.reduce((sum, k) => sum + points[k].order, 0) }))
        .sort((a, b) => a.order - b.order)
      for (const { ids } of ordered) {
        const value = ids.reduce((sum, k) => sum + r.values[k], 0) / 4
        const path = ids.map((k) => points[k].x.toFixed(2) + ',' + points[k].y.toFixed(2)).join(' ')
        body +=
          '<polygon points="' +
          path +
          '" fill="rgb(' +
          scale.color(value) +
          ')" stroke="#213b54" stroke-opacity=".42" stroke-width=".8"/>'
      }
    }
    // Explicit sample layer remains visible for picking, including back-facing nodes.
    const order = points.map((_, j) => j).sort((a, b) => points[a].depth - points[b].depth)
    for (const j of order) {
      const pt = points[j],
        highlight = state.split && r.split[j] === 'holdout'
      body += dot(
        pt.x,
        pt.y,
        highlight ? 4.3 : r.samples.length < 50 ? 5 : 2.5,
        'rgb(' + scale.color(r.values[j]) + ')',
        highlight ? '#151f27' : '#ffffff',
      )
    }
    body += drawAxis('x') + drawAxis('y')
    body += txt(
      20,
      108,
      '方位 ' +
        state.az +
        '°　·　仰角 ' +
        state.el +
        '°　·　全部采样点前置显示' +
        (state.split && r.key === 'p8-interactive-map-report' ? '　·　黑圈为留出点' : ''),
      'start',
      13,
      '#526a7e',
    )
    $('mapBody' + i).innerHTML = axes + body
    probe(selected)
  }
  function bind(redrawAll, linkSample) {
    view = $(id)
    draw()
    let drag = null
    view.onpointerdown = (ev) => {
      drag = { x: ev.clientX, y: ev.clientY, az: state.az, el: state.el }
      view.setPointerCapture(ev.pointerId)
    }
    view.onlostpointercapture = view.onpointercancel = () => {
      drag = null
    }
    view.onpointermove = (ev) => {
      if (drag) {
        state.az = ((Math.round(drag.az + (ev.clientX - drag.x) * 0.45) % 360) + 360) % 360
        state.el = clamp(Math.round(drag.el - (ev.clientY - drag.y) * 0.35), 16, 65)
        redrawAll()
      } else {
        const pt = localPoint(view, ev)
        let closest = 0,
          d = Infinity
        points.forEach((p, j) => {
          const dist = (p.x - pt.x) ** 2 + (p.y - pt.y) ** 2
          if (dist < d) {
            d = dist
            closest = j
          }
        })
        linkSample(...r.samples[closest].slice(0, 2))
      }
    }
    view.onkeydown = (ev) => {
      if (['ArrowRight', 'ArrowLeft'].includes(ev.key)) {
        ev.preventDefault()
        const j = clamp(selected + (ev.key === 'ArrowLeft' ? -1 : 1), 0, r.samples.length - 1)
        linkSample(...r.samples[j].slice(0, 2))
      }
    }
    bindExport(
      id,
      'oeal-flux-map-' + r.what + '-' + (r.diff ? 'difference' : letter(i)),
      function* () {
        yield [
          '工况',
          '数据表',
          'd 轴电流 i_d / A',
          'q 轴电流 i_q / A',
          title,
          '分组',
          ...(r.diff ? ['A / ' + unit, 'B / ' + unit] : []),
        ]
        for (const [j, [x, y]] of r.samples.entries())
          yield [
            r.label,
            source,
            x,
            y,
            r.values[j],
            r.split[j],
            ...(r.diff ? [r.a.values[j], r.other[j]] : []),
          ]
      },
      { title, source, artifact: recordInfo(r), scale: [scale.lo, scale.hi] },
    )
  }
  return { card, bind, draw, probe }
}

function mapView(target) {
  const s = {
    choice: target === 'motor' ? 'motorPair' : target === 'p7-femm-nonlinear' ? 'pair' : 'baldor',
    what: 'q',
    az: 145,
    el: 38,
    surface: true,
    split: true,
    angles: [0, 45],
  }
  function setup() {
    const isBaldor = s.choice === 'baldor'
    const motor = s.choice.startsWith('motor')
    const keys = motor
      ? ['d', 'q', 'flux', 'zero', 'torque', 'radial', 'tangent']
      : isBaldor
        ? ['d', 'q', 'flux']
        : ['d', 'q', 'flux', 'torque', 'dq']
    if (!keys.includes(s.what)) s.what = 'q'
    $('labOptions').innerHTML =
      '<div class="row"><h2>三维磁图 · d/q 电流平面</h2>' +
      select(
        'mapMode',
        '数据集',
        [
          ['baldor', 'P8 · Baldor 外部点表'],
          ['motor', 'SPMSM_001 · 选定机械角'],
          ['motorPair', 'SPMSM_001 · 两个角度对比'],
          ['motorDiff', 'SPMSM_001 · 角度差值 A − B'],
          ['grid0', 'P7 · FEMM grid0'],
          ['grid1', 'P7 · FEMM grid1'],
          ['pair', 'FEMM 网格对比 · 统一色标'],
          ['diff', 'FEMM 差值 · grid0 − grid1'],
        ],
        s.choice,
      ) +
      '</div>' +
      (motor
        ? '<div class="controls source">' +
          s.angles
            .slice(0, s.choice === 'motor' ? 1 : 2)
            .map((a, i) =>
              select(
                'mapAngle' + i,
                letter(i) + ' · 机械角 θ_m / °',
                Array.from({ length: 91 }, (_, k) => k),
                a,
              ),
            )
            .join('') +
          '<small>0–90°，步长 1° · 每角度 9 个原始电流点 · 共 819 点</small><a href="#analysis/magnetic">查看原生场解 ↗</a><a href="#analysis/replay">跟踪运行点 ↗</a></div>'
        : '') +
      '<div class="controls">' +
      select(
        'mapQuantity',
        '垂直轴及色标',
        keys.map((k) => [k, mapAxes[k].join(' / ')]),
        s.what,
      ) +
      toggle('surface', '显示网格面', s.surface) +
      (isBaldor ? toggle('split', '强调留出点', s.split) : '') +
      '<button id="resetView">重置视角</button></div>' +
      '<div class="controls"><label>方位角<input type="range" id="azimuth" min="0" max="359" value="' +
      s.az +
      '"><span id="azText">' +
      s.az +
      '°</span></label>' +
      '<label>仰角<input type="range" id="elevation" min="16" max="65" value="' +
      s.el +
      '"><span id="elText">' +
      s.el +
      '°</span></label><small>拖动旋转，指针查看最近的投影样点。← → 按原表顺序逐点检查。</small></div>'
    $('mapMode').onchange = (ev) => {
      s.choice = ev.target.value
      setup()
    }
    $('mapQuantity').onchange = (ev) => {
      s.what = ev.target.value
      setup()
    }
    for (const i of [0, 1])
      if ($('mapAngle' + i))
        $('mapAngle' + i).onchange = (ev) => {
          s.angles[i] = +ev.target.value
          setup()
        }
    function render() {
      const sources = motor
        ? s.angles.slice(0, s.choice === 'motor' ? 1 : 2).map(motorGrid)
        : isBaldor
          ? [maps[0]]
          : s.choice === 'grid0'
            ? [maps[1]]
            : s.choice === 'grid1'
              ? [maps[2]]
              : maps.slice(1)
      const all = sources.map((m) => mapRecord(m, s.what))
      const diff = s.choice === 'diff' || s.choice === 'motorDiff'
      const records = diff ? [mapDelta(...all)] : all
      const scale = scaleFor(records, false, diff)
      const panels = records.map((r, i) => mapPanel(r, i, s, scale))
      const rows = records.map((r) => [
        esc(r.label),
        r.samples.length,
        fmt(r.stats.min, 9),
        fmt(r.stats.max, 9),
        fmt(r.stats.peak, 9),
        ...r.samples[r.stats.index].slice(0, 2),
      ])
      const unit = records[0].unit
      const { xs, ys } = mapGrid(records[0])
      $('labOutput').innerHTML =
        '<div class="' +
        (records.length === 2 ? 'field-pair' : 'single-field') +
        '">' +
        panels.map((p) => p.card).join('') +
        '</div>' +
        '<article><h2>磁图统计与定电流截面</h2>' +
        table(
          [
            '来源',
            'N / 1',
            '最小值 / ' + unit,
            '最大值 / ' + unit,
            '绝对峰值 / ' + unit,
            '峰值 i_d / A',
            '峰值 i_q / A',
          ],
          rows,
        ) +
        '<p class="muted">仅展示归档网格范围。面片用于连接四个相邻样本，不向域外补点。极值与截面均直接取自原始样本。' +
        (motor
          ? 'SPMSM_001 极对数 p = 4。差值按相同 i_d、i_q 坐标配对。两个端点 0°、90° 保留独立求解值。'
          : isBaldor
            ? '电机极对数 p = 2，源记录未提供温度。'
            : '仅比较相同角度和电流坐标下的两个 FEMM 训练网格。') +
        '</p>' +
        '<div class="controls">' +
        select(
          'sliceAxis',
          '截面方向',
          [
            ['d', '固定 d 轴电流'],
            ['q', '固定 q 轴电流'],
            ...(motor ? [['angle', '固定 d/q 电流 · 扫机械角']] : []),
          ],
          'd',
        ) +
        '<div id="fixedCurrent"></div><button id="sliceProbe">截取当前探针位置</button></div>' +
        '<div id="lineFigure" class="figure"></div><details><summary>查看截面原始数值</summary><div id="sliceTable"></div></details>' +
        '<details><summary>来源与字段</summary>' +
        all
          .map(
            (r) =>
              '<p class="source-line">' +
              sourceLink(r.key) +
              '　' +
              esc(recordInfo(r)) +
              '　' +
              esc(r.path) +
              '<br>' +
              esc(r.columns.join(' · ')) +
              '</p>',
          )
          .join('') +
        '</details>' +
        (motor ? motorCredits() : '') +
        '</article>'
      let selected = records[0].samples[records[0].stats.index].slice(0, 2)
      const sampleMaps = records.map((r) => new Map(r.samples.map(([x, y], i) => [x + ',' + y, i])))
      const linkSample = (x, y) => {
        selected = [x, y]
        panels.forEach((panel, i) => panel.probe(sampleMaps[i].get(x + ',' + y)))
      }
      function angularSlice() {
        const d = +$('sliceD').value,
          q = +$('sliceQ').value
        const angles = Array.from({ length: 91 }, (_, k) => k)
        const values = angles.map((a) => {
          const rec = mapRecord(motorGrid(a), s.what)
          return rec.values[rec.samples.findIndex(([x, y]) => x === d && y === q)]
        })
        const [name, unit] = mapAxes[s.what]
        const title = name + ' / ' + unit,
          label = 'i_d = ' + d + ' A · i_q = ' + q + ' A'
        const source = recordInfo(records[0]) + ' / plant.json.gz'
        linePlot({
          title: ' SPMSM_001 · 机械角扫描',
          badge: '原始点表　/　91 点',
          subtitle: '固定 ' + label + '　·　xFEMM · 12 槽 8 极 · 未插值',
          lines: [{ label, source, x: angles, y: values, showPoints: true }],
          cursor: s.angles[0],
          xLabel: '机械角 θ_m',
          xUnit: '°',
          panels: [{ key: 'y', title, unit, short: name }],
          footer: '0° 与 90° 分别求解　·　显示所选物理量的原始值，独立于上方 A / B 差值',
          stamp: source,
          filename: 'oeal-spmsm-angle-' + s.what + '-' + d + '-' + q,
          csv: function* () {
            yield ['机械角 θ_m / °', 'd 轴电流 i_d / A', 'q 轴电流 i_q / A', title, '来源']
            for (const j of angles) yield [j, d, q, values[j], source]
          },
        })
        $('sliceTable').innerHTML = table(
          ['机械角 θ_m / °', title],
          angles.map((j) => [j, fmt(values[j], 10)]),
        )
      }
      const displaySlice = () => {
        const fixed = +$('slice').value,
          axis = $('sliceAxis').value
        const along = axis === 'd' ? 'q' : 'd',
          x = axis === 'd' ? ys : xs
        const label = along + ' 轴电流 i_' + along
        const lines = records.map((r, i) => ({
          label: r.label,
          source: recordInfo(r) + ' / ' + (r.diff ? r.a.path + ' − ' + r.b.path : r.path),
          x,
          y: x.map((v) => r.values[sampleMaps[i].get((axis === 'd' ? [fixed, v] : [v, fixed]).join(','))]),
        }))
        const name = records[0].name,
          condition = 'i_' + axis + ' = ' + fixed + ' A'
        linePlot({
          lines,
          title: '磁图截面 · ' + name,
          badge: condition,
          subtitle:
            (motor ? 'SPMSM_001 · θₘ 为机械角' : isBaldor ? 'Baldor · dq 峰值约定' : 'FEMM · 固定角度 0°') +
            '　·　固定 ' +
            condition +
            '　·　沿 ' +
            along +
            ' 轴取原始网格点',
          xLabel: label,
          xUnit: 'A',
          panels: [{ key: 'y', title: name + ' / ' + unit, unit, short: name }],
          footer: '标记为原始样本，连线仅辅助阅读　·　每条截面 ' + x.length + ' 点',
          stamp: recordInfo(records[0]),
          filename: 'oeal-slice-' + s.choice + '-' + s.what + '-i' + axis + '-' + fixed + 'A',
          csv: function* () {
            yield ['工况', 'd 轴电流 i_d / A', 'q 轴电流 i_q / A', name + ' / ' + unit, '来源']
            for (const l of lines)
              for (let j = 0; j < x.length; j++)
                yield [l.label, ...(axis === 'd' ? [fixed, x[j]] : [x[j], fixed]), l.y[j], l.source]
          },
        })
        const rows = x.map((v, j) => [v, ...lines.map((l) => fmt(l.y[j], 10))])
        $('sliceTable').innerHTML = table(
          [label + ' / A', ...records.map((r) => r.label + ' · ' + r.name + ' / ' + unit)],
          rows,
        )
      }
      function setupSlice() {
        const axis = $('sliceAxis').value
        if (axis === 'angle') {
          $('fixedCurrent').innerHTML =
            '<div class="controls">' +
            select('sliceD', 'i_d / A', xs, selected[0]) +
            select('sliceQ', 'i_q / A', ys, selected[1]) +
            '</div>'
          $('sliceD').onchange = $('sliceQ').onchange = angularSlice
          angularSlice()
          return
        }
        $('fixedCurrent').innerHTML = select('slice', 'i_' + axis + ' / A', axis === 'd' ? xs : ys, 0)
        $('slice').onchange = displaySlice
        displaySlice()
      }
      $('sliceAxis').onchange = setupSlice
      $('sliceProbe').onclick = () => {
        if ($('sliceAxis').value === 'angle') {
          setupSlice()
          return
        }
        $('slice').value = selected[$('sliceAxis').value === 'd' ? 0 : 1]
        displaySlice()
      }
      setupSlice()
      let pending
      const update = () => {
        cancelAnimationFrame(pending)
        pending = requestAnimationFrame(() => {
          if (!$('mapBody0') || !viewRoot.isConnected) return
          $('azimuth').value = s.az
          $('elevation').value = s.el
          $('azText').textContent = s.az + '°'
          $('elText').textContent = s.el + '°'
          panels.forEach((panel) => panel.draw())
        })
      }
      const viewRoot = $('mapBody0')
      panels.forEach((panel) => panel.bind(update, linkSample))
      if (panels.length === 2)
        bindPairExport(
          records[0].name + ' / ' + unit + ' · 磁图对比',
          'oeal-' + s.choice + '-' + s.what + '-comparison',
        )
      linkSample(...selected)
      $('azimuth').oninput = (ev) => {
        s.az = +ev.target.value
        update()
      }
      $('elevation').oninput = (ev) => {
        s.el = +ev.target.value
        update()
      }
      $('resetView').onclick = () => {
        s.az = 145
        s.el = 38
        update()
      }
      $('surface').onchange = (ev) => {
        s.surface = ev.target.checked
        update()
      }
      if (isBaldor)
        $('split').onchange = (ev) => {
          s.split = ev.target.checked
          update()
        }
    }
    redraw((live) => {
      if (live()) render()
    })
  }
  setup()
}
