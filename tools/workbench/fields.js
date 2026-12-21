// Native finite element and reduced-order fields. No triangulation from a picture.
const fieldStore = new Map()
const fields = [
  ...D.science.fields,
  ...publicMotor.fields.map((f) => {
    const p = f.witness.request
    return {
      ...f,
      label:
        (f.kind === 'locked' ? '锁轴' : '带载反转') +
        ' · θₘ=' +
        fmt(p.angle_deg, 7) +
        '° · i_d=' +
        fmt(p.id_a, 5) +
        ' A · i_q=' +
        fmt(p.iq_a, 6) +
        ' A',
    }
  }),
]
const maps = D.science.maps
const signedColors = [
  '#223d95',
  '#387abe',
  '#82bbd3',
  '#dbeef0',
  '#fbfbf5',
  '#fdd8a1',
  '#f49252',
  '#d74430',
  '#891d38',
]
const thermalColors = [
  '#28134c',
  '#492778',
  '#714091',
  '#a53e84',
  '#ce495b',
  '#ec7137',
  '#f7a93d',
  '#f9dc60',
  '#fff3ae',
]
const positiveColors = [
  '#332669',
  '#374e98',
  '#356da6',
  '#248a9b',
  '#1b9d89',
  '#47af70',
  '#8bc553',
  '#d8df52',
  '#ffec81',
]
function rgb(palette, t) {
  const u = clamp(t, 0, 1) * (palette.length - 1),
    k = Math.min(palette.length - 2, Math.floor(u))
  return [1, 3, 5].map((j) =>
    Math.round(
      (1 - u + k) * parseInt(palette[k].slice(j, j + 2), 16) +
        (u - k) * parseInt(palette[k + 1].slice(j, j + 2), 16),
    ),
  )
}
function scaleFor(records, hot = false, diff = false) {
  const min = Math.min(...records.map((f) => f.stats.min)),
    max = Math.max(...records.map((f) => f.stats.max))
  const signed = diff || (min < 0 && max > 0 && !hot)
  const v = Math.max(Math.abs(min), Math.abs(max)),
    lo = signed ? -v : min,
    hi = signed ? v : max
  const palette = signed ? signedColors : hot ? thermalColors : positiveColors
  const colors = Array.from({ length: 768 }, (_, j) => rgb(palette, j / 767))
  const color = (value) =>
    colors[hi === lo ? 384 : clamp(Math.round((767 * (value - lo)) / (hi - lo)), 0, 767)]
  return { lo, hi, color, palette }
}
function scaleBar(id, x, y, h, scale, unit, tickWidth = 86, size = 12.5) {
  const { lo, hi, palette } = scale
  const flat = lo === hi
  let s =
    '<defs><linearGradient id="' +
    id +
    '" x1="0" x2="0" y1="1" y2="0">' +
    palette
      .map((c, i) => '<stop offset="' + i / (palette.length - 1) + '" stop-color="' + c + '"/>')
      .join('') +
    '</linearGradient></defs>'
  s +=
    '<rect x="' +
    x +
    '" y="' +
    y +
    '" width="18" height="' +
    h +
    '" fill="' +
    (flat ? palette[4] : 'url(#' + id + ')') +
    '" stroke="#8499a8" stroke-width=".6"/>'
  const values = flat ? [lo] : Array.from({ length: 7 }, (_, j) => lo + ((hi - lo) * j) / 6)
  const label = tickFormat(values)
  values.forEach((v, i) => {
    const pos = y + h * (flat ? 0.5 : 1 - i / 6)
    s +=
      ln(x + 18, pos, x + 24, pos, '#314a59') +
      txt(x + 29, pos + size * 0.32, label(v), 'start', size, '#374e5e', 400, tickWidth)
  })
  return s + txt(x + 7, y - 16, unit, 'middle', size + 0.5, '#1a4055', 650, 78)
}
function figureCard(i, name, svg) {
  return (
    '<div class="figure"><div class="row"><b>' +
    esc(name) +
    '</b>' +
    buttons('field' + i) +
    '</div><div class="scroll">' +
    svg +
    '</div><div class="readings" id="reading' +
    i +
    '"></div></div>'
  )
}
function recordInfo(rec) {
  if (rec.key === 'spmsm-001') return '#118 · ' + publicMotor.commit.slice(0, 10)
  const source = experiments.find((e) => e.key === rec.key).source
  return '工件 ' + source.id + ' · ' + (source.commit?.slice(0, 10) || source.branch)
}
function mismatch(a, b) {
  if (a.family === 'motor' && a.kind !== b.kind)
    return '两份原生场解的快照时刻与机械角不同，只支持共用色标并排对照。'
  if (
    a.mesh !== b.mesh ||
    a.family !== b.family ||
    a.signal !== b.signal ||
    a.values.length !== b.values.length
  )
    return '差值要求网格、节点顺序及物理量位置完全一致。请切换至并排视图或选择相同网格。'
  if (!(a.time === b.time || Math.abs(a.time - b.time) < 1e-12))
    return '快照时刻不相同，不能直接相减。请改选相同时间或查看并排结果。'
  return ''
}
function compareFields(a, b) {
  const reason = mismatch(a, b)
  M.check(!reason, reason)
  // Subtract the stored rise in K directly to avoid cancellation near ambient.
  const values =
    a.signal === 'statorT' ? a.riseK.map((v, i) => v - b.riseK[i]) : a.values.map((v, i) => v - b.values[i])
  return {
    ...a,
    values,
    stats: M.stats(values),
    unit: a.unit === '°C' ? 'K' : a.unit,
    label: 'A − B',
    name: a.unit === '°C' ? '温差 T_A − T_B' : '差值 A − B · ' + a.name,
    diff: true,
    a,
    b,
  }
}
const embeddedField = (id) => typeof DecompressionStream === 'function' && D.embedded[id]
async function fieldFile(id) {
  if (!fieldStore.has(id)) {
    if (fieldStore.size >= 12) fieldStore.delete(fieldStore.keys().next().value)
    const packed = embeddedField(id)
    const task = packed
      ? Promise.resolve(packed)
      : getScript('../outputs/workbench-analysis/fields/' + id + '.js', 'data')
    const promise = task.then(async (obj) => {
      const result = {}
      for (const [k, base] of Object.entries(obj)) {
        const bytes = Uint8Array.fromBase64
          ? Uint8Array.fromBase64(base)
          : Uint8Array.from(atob(base), (c) => c.charCodeAt(0))
        const buffer = packed
          ? await new Response(
              new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate')),
            ).arrayBuffer()
          : bytes.buffer
        const Type = ['tri', 'edges'].includes(k)
          ? Uint32Array
          : k.endsWith('F32')
            ? Float32Array
            : k.endsWith('I16')
              ? Int16Array
              : Float64Array
        result[k] = new Type(buffer)
      }
      return result
    })
    fieldStore.set(id, promise)
    promise.catch(() => fieldStore.delete(id))
  }
  return fieldStore.get(id)
}
const physical = {
  normB: ['磁通密度模 |B|', 'µT', true, 1e6],
  bx: ['磁通密度 Bₓ', 'µT', true, 1e6],
  by: ['磁通密度 Bᵧ', 'µT', true, 1e6],
  normH: ['磁场强度模 |H|', 'A/m', true, 1],
  hx: ['磁场强度 Hₓ', 'A/m', true, 1],
  hy: ['磁场强度 Hᵧ', 'A/m', true, 1],
  az: ['磁矢势 A_z', 'µWb/m', false, 1e6],
  jz: ['电流密度 J_z', 'A/m²', true, 1],
  rise: ['相对环境温升 ΔT', 'µK', false, 1e6],
  temp: ['温度 T', '°C', false, 1],
  statorT: ['定子温度 T = Tₐ + ΔT', '°C', false, 1],
  exact: ['解析温度 T_ref', '°C', false, 1],
  error: ['温差 T_FE − T_ref', 'K', false, 1],
}
const motorPhysical = {
  normB: ['磁通密度模 |B|', 'T', true, 1],
  bx: ['磁通密度 Bₓ', 'T', true, 1],
  by: ['磁通密度 Bᵧ', 'T', true, 1],
  az: ['磁矢势 A_z', 'mWb/m', false, 1000],
}
// Curl of the piecewise linear planar FEMM vector potential. XY is in m.
function nativeCurl(grid, meta) {
  if (grid.bx) return
  const { xy, tri, az } = grid
  const bx = new Float64Array(meta.cells),
    by = new Float64Array(meta.cells)
  let peak = 0
  for (let i = 0; i < meta.cells; i++) {
    const a = tri[3 * i],
      b = tri[3 * i + 1],
      c = tri[3 * i + 2]
    const ux = xy[b * 2] - xy[a * 2],
      uy = xy[2 * b + 1] - xy[2 * a + 1],
      uz = az[b] - az[a]
    const vx = xy[c * 2] - xy[a * 2],
      vy = xy[2 * c + 1] - xy[2 * a + 1],
      vz = az[c] - az[a]
    const det = ux * vy - uy * vx
    bx[i] = (ux * vz - uz * vx) / det
    by[i] = (uy * vz - uz * vy) / det
    peak = Math.max(peak, Math.hypot(bx[i], by[i]))
  }
  M.check(Math.abs(peak - meta.peak_t) < 1e-10, '单元磁通密度与场解记录不符。')
  grid.bx = bx
  grid.by = by
}
async function fieldData(meta, index, signal, arrows) {
  const motor = meta.family === 'motor'
  const [name, unit, cell, mult] = (motor ? motorPhysical : physical)[signal]
  const grid = await fieldFile(meta.mesh)
  const { xy, tri, edges } = grid
  M.check(xy.length === meta.nodes * 2 && tri.length === meta.cells * 3, '网格尺寸与索引不匹配。')
  if (motor) nativeCurl(grid, meta)
  const n = cell ? meta.cells : meta.nodes
  async function array(k) {
    if (motor) return grid[k]
    M.check(meta.arrays[k], '该记录缺少所选物理量。')
    const frameId = meta.arrays[k] + '/' + index
    if (embeddedField(frameId)) {
      const { values } = await fieldFile(frameId)
      M.check(values.length === n, '内嵌快照与网格不符。')
      return values
    }
    const { values } = await fieldFile(meta.arrays[k])
    M.check(values.length === n * (meta.times.length || 1), '场数据长度与网格不符。')
    return values.subarray(index * n, (index + 1) * n)
  }
  let values, vectors, riseK
  if (signal === 'statorT') {
    riseK = await array('rise')
    values = riseK.map((v) => 25 + v)
  } else if (signal === 'error') {
    const [temp, exact] = await Promise.all([array('temp'), array('exact')])
    values = temp.map((v, i) => v - exact[i])
  } else if (signal === 'normB' || signal === 'normH' || arrows) {
    const v = signal.toLowerCase().includes('b') ? 'b' : 'h'
    vectors = await Promise.all([array(v + 'x'), array(v + 'y')])
    values = signal.startsWith('norm')
      ? vectors[0].map((x, i) => Math.hypot(x, vectors[1][i]))
      : await array(signal)
  } else values = await array(signal)
  if (mult !== 1) values = values.map((v) => v * mult)
  const stats = M.stats(values)
  M.check(stats.n === n, '场中存在无效数值。')
  return {
    ...meta,
    name,
    unit,
    cell,
    xy,
    tri,
    edges,
    values,
    riseK,
    vectors: arrows ? vectors : null,
    stats,
    time: meta.witness?.t_s ?? meta.times[index],
    signal,
  }
}
function coordinate(r, index) {
  if (!r.cell) return [1000 * r.xy[2 * index], 1000 * r.xy[2 * index + 1]]
  let x = 0,
    y = 0
  for (let j = 0; j < 3; j++) {
    const p = 2 * r.tri[3 * index + j]
    x += r.xy[p]
    y += r.xy[p + 1]
  }
  return [(1000 * x) / 3, (1000 * y) / 3]
}
// Rasterize only native triangles. Each node retains its own degree of freedom at a jump.
function raster(record, scale, bounds, meshOverlay) {
  const { xy, tri, values, cell } = record
  const N = 960,
    c = document.createElement('canvas')
  c.width = c.height = N
  const ctx = c.getContext('2d')
  const pixels = ctx.createImageData(N, N),
    rgba = pixels.data
  const owner = new Int32Array(N * N).fill(-1)
  const sampled = new Float64Array(N * N)
  const coords = xy.map(
    (v, i) => (N * (i % 2 ? bounds.maxY - 1000 * v : 1000 * v - bounds.minX)) / bounds.side,
  )
  for (let k = 0; k < tri.length; k += 3) {
    const a = tri[k],
      b = tri[k + 1],
      d = tri[k + 2]
    const x0 = coords[a * 2],
      y0 = coords[a * 2 + 1],
      x1 = coords[b * 2],
      y1 = coords[b * 2 + 1],
      x2 = coords[d * 2],
      y2 = coords[d * 2 + 1]
    const xmin = Math.max(0, Math.floor(Math.min(x0, x1, x2))),
      xmax = Math.min(N, Math.ceil(Math.max(x0, x1, x2)))
    const ymin = Math.max(0, Math.floor(Math.min(y0, y1, y2))),
      ymax = Math.min(N, Math.ceil(Math.max(y0, y1, y2)))
    const det = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    for (let y = ymin; y < ymax; y++) {
      for (let x = xmin; x < xmax; x++) {
        const dx = x + 0.5 - x2,
          dy = y + 0.5 - y2
        const u = ((y1 - y2) * dx + (x2 - x1) * dy) / det
        const v = ((y2 - y0) * dx + (x0 - x2) * dy) / det
        if (u < -1e-9 || v < -1e-9 || u + v > 1 + 1e-9) continue
        const t = y * N + x
        const val = cell ? values[k / 3] : u * values[a] + v * values[b] + (1 - u - v) * values[d]
        owner[t] = k / 3
        sampled[t] = val
        const rgb = scale.color(val)
        rgba[t * 4] = rgb[0]
        rgba[t * 4 + 1] = rgb[1]
        rgba[t * 4 + 2] = rgb[2]
        rgba[t * 4 + 3] = 255
      }
    }
  }
  ctx.putImageData(pixels, 0, 0)
  if (record.edges) {
    ctx.beginPath()
    for (let i = 0; i < record.edges.length; i += 2) {
      const u = 2 * record.edges[i],
        v = 2 * record.edges[i + 1]
      ctx.moveTo(coords[u], coords[u + 1])
      ctx.lineTo(coords[v], coords[v + 1])
    }
    ctx.lineWidth = 1.2
    ctx.strokeStyle = 'rgba(9,31,46,.76)'
    ctx.stroke()
  }
  if (meshOverlay) {
    ctx.beginPath()
    for (let k = 0; k < tri.length; k += 3) {
      for (let j = 0; j < 3; j++) {
        const p = 2 * tri[j + k]
        if (j) ctx.lineTo(coords[p], coords[p + 1])
        else ctx.moveTo(coords[p], coords[p + 1])
      }
      ctx.closePath()
    }
    ctx.lineWidth = 0.72
    ctx.strokeStyle = 'rgba(18,37,51,.46)'
    ctx.stroke()
  }
  return { png: c.toDataURL('image/png'), owner, sampled, N }
}

function fieldFigure(r, i, scale, meshOverlay) {
  const x0 = 78,
    y0 = 133,
    S = 465
  const stator = r.family === 'stator'
  const low = stator || r.family === 'motor' ? -50 : 0
  const bounds = { minX: low, maxY: low + 100, side: 100 }
  const { N, owner, sampled, png } = raster(r, scale, bounds, meshOverlay)
  const X = (x) => x0 + (S * (x - low)) / 100,
    Y = (y) => y0 + S * (1 - (y - low) / 100)
  const kind = r.cell ? '单元常值' : '节点线性插值'
  const when = r.time == null ? '稳态' : 't = ' + fmt(r.time, 8) + ' s'
  const details = r.diff ? r.a.label + ' − ' + r.b.label : r.label
  const title = r.name + ' / ' + r.unit
  const model =
    r.family === 'motor'
      ? 'SPMSM_001 · xFEMM · 12 槽 8 极'
      : r.family === 'magnetic'
        ? '矩形单匝回流导体'
        : stator
          ? '二维定子 · 24 个绕组分区 · Tₐ = 25 °C'
          : '二维热传导基准'
  let body = txt(20, 28, title, 'start', 18, '#18384c', 650, 510) + txt(682, 28, when, 'end', 14)
  body += txt(20, 55, details, 'start', 14, '#324d61', 500, 650)
  body += txt(
    20,
    79,
    model + '　·　' + kind + '　·　' + r.nodes + ' 节点 / ' + r.cells + ' 单元',
    'start',
    13,
    '#506c80',
    400,
    655,
  )
  body += txt(20, 109, '纵向位置 y / mm', 'start', 14, '#1c4258', 600)
  body += '<rect x="' + x0 + '" y="' + y0 + '" width="' + S + '" height="' + S + '" fill="#f2f5f6"/>'
  body += '<image x="' + x0 + '" y="' + y0 + '" width="' + S + '" height="' + S + '" href="' + png + '"/>'
  body +=
    '<rect x="' + x0 + '" y="' + y0 + '" width="' + S + '" height="' + S + '" fill="none" stroke="#7690a2"/>'
  if (r.vectors && !r.diff) {
    for (let sy = 40; sy < N; sy += 80)
      for (let sx = 40; sx < N; sx += 80) {
        const idx = owner[sy * N + sx]
        if (idx < 0) continue
        const vx = r.vectors[0][idx],
          vy = r.vectors[1][idx]
        if (Math.hypot(vx, vy) < 1e-18) continue
        body +=
          '<path d="M-10 0 H10 L4 -4 M10 0 L4 4" transform="translate(' +
          (x0 + (S * sx) / N) +
          ' ' +
          (y0 + (S * sy) / N) +
          ') rotate(' +
          (-Math.atan2(vy, vx) * 180) / Math.PI +
          ')" stroke="#102f41" stroke-width="1.7" fill="none" style="filter:drop-shadow(0px 0px 1px white)"/>'
      }
    body += txt(
      540,
      109,
      '箭头为归一化 ' + (r.signal.toLowerCase().includes('b') ? 'B' : 'H') + ' 方向',
      'end',
      13,
    )
  }
  for (let j = 0; j <= 10; j++) {
    const k = low + 10 * j,
      x = X(k),
      y = Y(k)
    body += ln(x, y0 + S, x, y0 + S + 6, '#577585') + txt(x, y0 + S + 22, k, 'middle', 12)
    body += ln(x0 - 6, y, x0, y, '#577585') + txt(x0 - 12, y + 4, k, 'end', 12)
  }
  body += txt(x0 + S / 2, 647, '横向位置 x / mm', 'middle', 14, '#1c4258', 600)
  body += scaleBar('bar' + i, 579, y0, S, scale, r.unit)
  body += txt(
    20,
    676,
    'OEAL · ' + recordInfo(r) + '　·　' + (r.diff ? '差值 A − B' : r.path),
    'start',
    12,
    '#516a7e',
    400,
    660,
  )
  if (r.diff) body += txt(20, 696, r.a.path + ' − ' + r.b.path, 'start', 11, '#516a7e', 400, 660)
  body += '<g class="interactive" id="point' + i + '"></g>'
  const svg = svgBox(705, 710, title + ' · ' + details, body, 'field' + i)
  const card = figureCard(i, (r.diff ? 'A − B' : letter(i)) + '　' + when, svg)
  function bind(link) {
    const plot = $('field' + i),
      reading = $('reading' + i),
      point = $('point' + i)
    const fixed = (x, y, v, kind) => {
      point.innerHTML = dot(X(x), Y(y), 4.5, '#102c40')
      reading.textContent =
        kind +
        '　x = ' +
        fmt(x) +
        ' mm　y = ' +
        fmt(y) +
        ' mm\n' +
        r.name +
        ' = ' +
        fmt(v, r.signal === 'statorT' ? 12 : 9) +
        ' ' +
        r.unit
    }
    const preset = () => fixed(...coordinate(r, r.stats.index), r.values[r.stats.index], '绝对峰值')
    preset()
    // Both panels use the same physical limits, raster size and pixel centers.
    link.push((sx, sy) => {
      if (sx == null) {
        preset()
        return
      }
      const t = sy * N + sx
      if (sx < 0 || sy < 0 || sx >= N || sy >= N || owner[t] < 0) {
        reading.textContent = '当前指针位于网格外，无物理值。'
        point.innerHTML = ''
        return
      }
      fixed(
        low + (100 * (sx + 0.5)) / N,
        low + 100 * (1 - (sy + 0.5) / N),
        sampled[t],
        kind + ' · 单元 ' + owner[t],
      )
    })
    plot.onpointerleave = () => link.forEach((fn) => fn())
    plot.onpointermove = (ev) => {
      const pt = localPoint(plot, ev)
      link.forEach((fn) => fn(Math.floor((N * (pt.x - x0)) / S), Math.floor((N * (pt.y - y0)) / S)))
    }
    bindExport(
      'field' + i,
      'oeal-' + r.key + '-' + r.signal + '-' + (r.diff ? 'diff' : letter(i)) + '-' + (r.time ?? 'steady'),
      function* () {
        yield [
          '工况',
          '来源',
          '快照时间 / s',
          r.cell ? '单元序号 / 1' : '节点序号 / 1',
          r.cell ? '质心 x / mm' : '位置 x / mm',
          r.cell ? '质心 y / mm' : '位置 y / mm',
          title,
          ...(r.diff ? ['A / ' + r.a.unit, 'B / ' + r.b.unit] : []),
        ]
        for (let j = 0; j < r.values.length; j++)
          yield [
            details,
            r.diff ? r.a.path + ' - ' + r.b.path : r.path,
            r.time,
            j,
            ...coordinate(r, j),
            r.values[j],
            ...(r.diff ? [r.a.values[j], r.b.values[j]] : []),
          ]
      },
      {
        title,
        model,
        details,
        time_s: r.time,
        witness: r.witness,
        sources: (r.diff ? [r.a, r.b] : [r]).map((f) => [recordInfo(f), f.path, f.geometry]),
        colorLimits: [scale.lo, scale.hi],
      },
    )
  }
  return { card, bind }
}
function drawFields(input, mode, meshOverlay) {
  const reason = input.length > 1 ? mismatch(...input) : ''
  const delta = input.length > 1 && (!reason || mode === 'diff') ? compareFields(...input) : null
  const records = mode === 'diff' ? [delta] : input
  const first = records[0],
    unit = first.unit
  const motor = first.family === 'motor'
  const scale = scaleFor(
    records,
    !motor && first.family !== 'magnetic' && first.signal !== 'error',
    mode === 'diff' || first.signal === 'error',
  )
  const figures = records.map((r, i) => fieldFigure(r, i, scale, meshOverlay))
  const precision = first.signal === 'statorT' ? 12 : 9
  const stats = records.map((r, i) => [
    esc(r.diff ? 'A − B' : letter(i) + ' · ' + r.label),
    r.values.length,
    fmt(r.stats.min, precision),
    fmt(r.stats.max, precision),
    fmt(r.stats.peak, precision),
    ...coordinate(r, r.stats.index).map((v) => fmt(v, 7)),
    r.cell ? '单元质心' : '节点',
  ])
  const cols = [
    '工况',
    'N / 1',
    '最小 / ' + unit,
    '最大 / ' + unit,
    '绝对峰值 / ' + unit,
    '峰值 x / mm',
    '峰值 y / mm',
    '位置含义',
  ]
  const message = motor
    ? '原生 xFEMM 平面场解。由 A_z 的单元线性梯度计算 Bₓ = ∂A_z/∂y、Bᵧ = −∂A_z/∂x。黑线为模型分区边界，保留气隙未剖分区域。'
    : first.family === 'stator'
      ? '定子几何以外及中心孔均留空。温升相对于 25 °C 环境，热参数与边界采用模型假设。'
      : first.family === 'plate'
        ? '保留原始网格及接触界面处的重复节点，按所在三角形读取。'
        : '合成静磁模型 · 横向界面 x = 40 mm。B、H、J_z 按三角形取常值，A_z 由节点线性插值。'
  const witness = motor
    ? '<h3>场解对应的运行点</h3>' +
      table(
        [
          '曲线',
          '取样时刻 / s',
          '机械角 θ_m / °',
          'i_d / A',
          'i_q / A',
          '原生转矩 / N·m',
          '查表转矩 / N·m',
          '转矩差 / N·m',
        ],
        input.map((r, i) => {
          const w = r.witness
          return [
            chip(i),
            ...[
              w.t_s,
              w.request.angle_deg,
              w.request.id_a,
              w.request.iq_a,
              w.native_torque_nm,
              w.table_torque_nm,
              w.torque_difference_nm,
            ].map((v) => fmt(v, 10)),
          ]
        }),
      ) +
      motorCredits()
    : ''
  $('labOutput').innerHTML =
    '<div class="' +
    (records.length === 1 ? 'single-field' : 'field-pair') +
    '">' +
    figures.map((t) => t.card).join('') +
    '</div>' +
    '<article><h2>原始场统计</h2><p>' +
    esc(message) +
    '</p>' +
    table(cols, stats) +
    (delta
      ? '<p id="fieldDelta" class="lab-note">A − B　·　最大绝对差 ' +
        fmt(delta.stats.peak, 9) +
        ' ' +
        delta.unit +
        '　·　差值 RMS ' +
        fmt(delta.stats.rms, 9) +
        ' ' +
        delta.unit +
        '　·　按原始' +
        (delta.cell ? '单元' : '节点') +
        '等权统计</p>'
      : reason
        ? note(reason)
        : '') +
    '<p class="muted">坐标等比例。' +
    (mode === 'pair' ? '两图共用色标，移动指针可同时读取相同位置。' : '') +
    '灰色背景表示网格外。图中探针读取像素中心，统计与导出取全部原始节点或单元。SVG 内嵌 960 × 960 场图，文字与坐标为矢量。</p>' +
    witness +
    '<details><summary>网格与快照来源</summary>' +
    input
      .map(
        (r, i) =>
          '<p class="source-line">' +
          chip(i) +
          '　' +
          sourceLink(r.key) +
          ' · ' +
          esc(recordInfo(r)) +
          '<br>' +
          esc(r.path) +
          (r.geometry ? '<br>网格 · ' + esc(r.geometry) : '') +
          (r.witness
            ? '<br>' +
              esc(r.witness.trace) +
              ' · 样本序号 ' +
              r.witness.substep +
              '<br>SHA-256 · ' +
              r.witness.solution_sha256
            : '') +
          '<br>' +
          esc(r.label) +
          '　' +
          esc(r.mesh) +
          '</p>',
      )
      .join('') +
    '</details></article>'
  const link = []
  figures.forEach((f) => f.bind(link))
  if (mode === 'pair')
    bindPairExport(
      first.name + ' / ' + unit + ' · 工况对比',
      'oeal-' + first.family + '-' + first.signal + '-comparison',
    )
}

function fieldView(mode, target) {
  const magnetic = mode === 'magnetic'
  const data = fields.filter((f) => magnetic === ['magnetic', 'motor'].includes(f.family))
  const initial = magnetic
    ? data.find((f) =>
        target === 'p7-magnetic' ? f.path === 'contrast/n32/field.npz' : f.family === 'motor',
      )
    : data.find((f) => f.model === 'FE' && f.case === 'forward-base' && f.h === 20)
  const first =
    data.find((f) => !magnetic && f.key === target && f.key !== 'p7-simulation-evidence') || initial
  const state = {
    a: first,
    b: null,
    view: 'pair',
    quantity:
      first.family === 'motor' ? 'normB' : magnetic ? 'by' : first.family === 'stator' ? 'rise' : 'temp',
    arrows: magnetic && first.family !== 'motor',
    mesh: false,
    index: Math.max(0, first.times.length - 1),
  }
  function suggest() {
    const a = state.a
    const candidates = data.filter((f) => f.family === a.family && f !== a)
    if (magnetic)
      state.b =
        candidates.find((f) => f.mesh === a.mesh && f.path.startsWith('air/')) ||
        candidates.find((f) => f.mesh === a.mesh)
    else if (a.model)
      state.b = candidates.find((f) => f.path === a.path && f.model === (a.model === 'FE' ? 'ROM 33' : 'FE'))
    else
      state.b =
        candidates.find((f) => f.key === a.key && f.mesh === a.mesh && f.times.length === a.times.length) ||
        candidates.find((f) => f.key === a.key && f.times.length === a.times.length)
    state.b = state.b || candidates[0]
  }
  suggest()
  function setup() {
    const { a, b } = state,
      dual = state.view !== 'single'
    const motor = a.family === 'motor'
    const group = (f) =>
      f.family === 'motor'
        ? 'SPMSM_001 · 原生 xFEMM'
        : f.family === 'stator'
          ? f.model
            ? '定子 · FE 与 ROM'
            : '定子 · 原始热场'
          : f.key
    const groups = [...new Set(data.map(group))]
    const choices = (list) => list.map((f) => [data.indexOf(f), f.label])
    const quantities = motor
      ? Object.keys(motorPhysical)
      : magnetic
        ? ['normB', 'bx', 'by', 'normH', 'hx', 'hy', 'az', 'jz']
        : a.family === 'stator'
          ? ['rise', 'statorT']
          : ['temp']
    if (a.arrays.exact && (!dual || b.arrays.exact)) quantities.push('exact', 'error')
    if (!quantities.includes(state.quantity)) state.quantity = quantities[0]
    const options = quantities.map((k) => [k, (motor ? motorPhysical : physical)[k].slice(0, 2).join(' / ')])
    const time = a.times.length > 0
    const vector = magnetic && !['az', 'jz'].includes(state.quantity) && state.view !== 'diff'
    const lanes = (dual ? [a, b] : [a])
      .map((v, i) => {
        const all = i ? data.filter((f) => f.family === a.family) : data
        return (
          '<div>' +
          select(
            'family' + i,
            '数据源 ' + letter(i),
            groups
              .filter((g) => all.some((f) => group(f) === g))
              .map((g) => [g, g.startsWith('p7-') ? experiments.find((e) => e.key === g).title : g]),
            group(v),
            'stack',
          ) +
          select(
            'fieldCase' + i,
            '工况 / 网格 / 算法',
            choices(all.filter((f) => group(f) === group(v))),
            data.indexOf(v),
            'stack',
          ) +
          '</div>'
        )
      })
      .join('')
    $('labOptions').innerHTML =
      '<div class="row"><h2>' +
      (magnetic ? '二维磁场 · 原始有限元网格' : '温度云图 · 全阶与降阶对比') +
      '</h2><div class="controls">' +
      (motor || a.family === 'stator' ? '<a href="#analysis/replay">带载联动回放 ↗</a>' : '') +
      select(
        'view',
        '显示',
        [
          ['pair', 'A / B 共用色标'],
          ['diff', '差值 A − B'],
          ['single', '单工况 A'],
        ],
        state.view,
      ) +
      select('physical', '色标物理量', options, state.quantity) +
      '</div></div><div class="flex-split source">' +
      lanes +
      '</div>' +
      '<div class="controls">' +
      (time
        ? '<label>快照 A<input type="range" id="frame" min="0" max="' +
          (a.times.length - 1) +
          '" value="' +
          state.index +
          '"></label><span id="frameLabel"></span>'
        : '') +
      toggle('mesh', '显示三角网格', state.mesh) +
      (vector ? toggle('arrows', '方向箭头', state.arrows) : '') +
      (dual ? '<button id="swap">交换 A / B</button>' : '') +
      '</div>' +
      '<p class="muted">' +
      (motor
        ? '原生场解分别对应锁轴和带载反转轨迹的取样点。<a href="#analysis/overlay/witness">查看取样轨迹 ↗</a>　<a href="#analysis/map/motor">按机械角查看磁图 ↗</a>'
        : magnetic
          ? 'T 换算为 µT，位置从 m 换算为 mm。方向箭头采用归一化矢量。'
          : '快照使用归档原始时刻。并排时 B 取最接近 A 的时刻并单独标注。') +
      ' 仅完全匹配的网格与时刻允许相减。</p>'
    function update() {
      const isPair = state.view !== 'single'
      const aTime = a.times[state.index]
      const second = b.times.length ? (aTime == null ? b.times.length - 1 : M.nearest(b.times, aTime)) : 0
      if (time)
        $('frameLabel').textContent = state.index + 1 + ' / ' + a.times.length + ' · ' + fmt(aTime, 9) + ' s'
      const useVectors = vector && state.arrows
      redraw(async (live) => {
        const records = await Promise.all(
          (isPair ? [a, b] : [a]).map((m, i) =>
            fieldData(m, i ? second : state.index, state.quantity, useVectors),
          ),
        )
        if (live()) drawFields(records, state.view, state.mesh)
      })
    }
    function assign(i, f) {
      if (!i) {
        state.a = f
        state.index = Math.max(0, f.times.length - 1)
        if (f.family !== state.b.family || group(a) !== group(f)) suggest()
      } else state.b = f
      setup()
    }
    for (const i of dual ? [0, 1] : [0]) {
      $('family' + i).onchange = (ev) =>
        assign(
          i,
          data.find((f) => group(f) === ev.target.value),
        )
      $('fieldCase' + i).onchange = (ev) => assign(i, data[+ev.target.value])
    }
    $('view').onchange = (ev) => {
      state.view = ev.target.value
      setup()
    }
    $('physical').onchange = (ev) => {
      state.quantity = ev.target.value
      setup()
    }
    $('mesh').onchange = (ev) => {
      state.mesh = ev.target.checked
      update()
    }
    if (vector)
      $('arrows').onchange = (ev) => {
        state.arrows = ev.target.checked
        update()
      }
    if (time) {
      let pending
      $('frame').oninput = (ev) => {
        state.index = +ev.target.value
        cancelAnimationFrame(pending)
        pending = requestAnimationFrame(() => {
          if (ev.target.isConnected) update()
        })
      }
    }
    if (dual)
      $('swap').onclick = () => {
        const t = a.times[state.index]
        state.a = b
        state.b = a
        state.index = b.times.length ? (t == null ? b.times.length - 1 : M.nearest(b.times, t)) : 0
        setup()
      }
    update()
  }
  setup()
}
