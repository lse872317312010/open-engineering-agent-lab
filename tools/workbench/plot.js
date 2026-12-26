// Functions in this file are scoped to Lab by the offline builder.
const M = makeNumerics(fftKernel)
const colors = ['#00796f', '#bf5018', '#5654b9', '#a23267']
const dashes = ['none', '9 4', '3 4', '12 4 2 4']
const letter = (i) => 'ABCD'[i]
const chip = (i) => '<span class="swatch" style="background:' + colors[i] + '">' + letter(i) + '</span>'
const fmt = (v, n = 6) =>
  !Number.isFinite(v)
    ? '—'
    : v === 0
      ? '0'
      : Math.abs(v) < 1e-4 || Math.abs(v) >= 1e6
        ? v.toExponential(n - 1)
        : String(+v.toPrecision(n))
const clamp = (n, l, h) => Math.max(l, Math.min(h, n))
const active = () => document.querySelector('#lab')
const select = (id, label, choices, value, style = '') =>
  '<label class="' +
  style +
  '">' +
  esc(label) +
  '<select id="' +
  id +
  '">' +
  choices
    .map((c) => {
      const [v, t] = Array.isArray(c) ? c : [c, c]
      return (
        '<option value="' +
        esc(v) +
        '"' +
        (String(v) === String(value) ? ' selected' : '') +
        '>' +
        esc(t) +
        '</option>'
      )
    })
    .join('') +
  '</select></label>'
const toggle = (id, label, yes) =>
  '<label><input id="' + id + '" type="checkbox" ' + (yes ? 'checked' : '') + '>' + esc(label) + '</label>'
const metric = (k, v) => '<div><small>' + esc(k) + '</small><b>' + esc(v) + '</b></div>'
const note = (s) => '<p class="lab-note">' + esc(s) + '</p>'
const sourceLink = (key) =>
  key === 'spmsm-001'
    ? '<a href="' +
      repo +
      'tree/' +
      D.motor.commit +
      '" target="_blank" rel="noopener">#118 · 固定源版本 ↗</a>'
    : '<a href="#results/' + key + '">' + esc(experiments.find((e) => e.key === key).title) + ' ↗</a>'
function motorCredits() {
  return (
    '<details><summary>公开电机模型与许可</summary><p>Pyleecan SPMSM_001 · 12 槽 8 极 · 50 mm 叠长。OEAL 归档的 xFEMM 模型与轨迹仅用于仿真，材料参数未经独立实测确认。</p>' +
    '<p>Copyright 2018 EOMYS ENGINEERING, 2019–2020 Pyleecan developers · Apache-2.0 · ' +
    '<a href="https://github.com/Eomys/pyleecan/blob/8654bd49fc005fdb19a38b1e39cd5d06198cdac1/pyleecan/Data/Machine/SPMSM_001.json" target="_blank" rel="noopener">原始几何 ↗</a> · ' +
    sourceLink('spmsm-001') +
    '</p>' +
    '<p>工作台提取原生节点、单元、磁矢势与原始点表，换算图示单位，按三角单元计算 B 分量并绘制工况对比。</p><pre style="white-space:pre-wrap;overflow-wrap:anywhere">' +
    esc(D.motor.license) +
    '</pre></details>'
  )
}
function inputNumber(id, label, val, attr = '') {
  return (
    '<label>' +
    esc(label) +
    '<input type="number" step="any" ' +
    attr +
    ' id="' +
    id +
    '" value="' +
    esc(val ?? '') +
    '" placeholder="自动"></label>'
  )
}
function notifyError(err) {
  const el = $('labOutput')
  if (el) el.innerHTML = '<div class="lab-error" role="alert">' + esc(err.message || err) + '</div>'
}
function svgBox(w, h, title, body, id = 'labPlot', extra = '') {
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" id="' +
    id +
    '" width="' +
    w +
    '" height="' +
    h +
    '" role="img" aria-label="' +
    esc(title) +
    '" tabindex="0" viewBox="0 0 ' +
    w +
    ' ' +
    h +
    '" class="lab-viz ' +
    extra +
    '"><title>' +
    esc(title) +
    '</title><rect width="' +
    w +
    '" height="' +
    h +
    '" fill="#fff"/><g font-family="Segoe UI,Microsoft YaHei,sans-serif" fill="#173549">' +
    body +
    '</g></svg>'
  )
}
function txt(x, y, s, anchor = 'start', size = 14, color = '#173549', weight = 400, width = 0) {
  const estimate = [...String(s)].reduce(
    (total, c) => total + (c.charCodeAt(0) > 255 ? 1.04 : 0.61) * size,
    0,
  )
  const fit = width && estimate > width ? ' textLength="' + width + '" lengthAdjust="spacingAndGlyphs"' : ''
  return (
    '<text x="' +
    x +
    '" y="' +
    y +
    '" text-anchor="' +
    anchor +
    '" fill="' +
    color +
    '" font-size="' +
    size +
    '" font-weight="' +
    weight +
    '"' +
    fit +
    '>' +
    esc(s) +
    '</text>'
  )
}
const ln = (x1, y1, x2, y2, color = '#dce6ed', width = 1, dash = 'none') =>
  '<line x1="' +
  x1 +
  '" y1="' +
  y1 +
  '" x2="' +
  x2 +
  '" y2="' +
  y2 +
  '" stroke="' +
  color +
  '" stroke-width="' +
  width +
  '" stroke-dasharray="' +
  dash +
  '"/>'
const dot = (x, y, r, c, stroke = 'white') =>
  '<circle cx="' +
  x +
  '" cy="' +
  y +
  '" r="' +
  r +
  '" fill="' +
  c +
  '" stroke="' +
  stroke +
  '" stroke-width="1.2"/>'
const localPoint = (svg, ev) =>
  new DOMPoint(ev.clientX, ev.clientY).matrixTransform(svg.getScreenCTM().inverse())
const buttons = (id) =>
  '<div class="exports"><button id="svg-' +
  id +
  '">SVG</button><button id="png-' +
  id +
  '">PNG</button><button id="csv-' +
  id +
  '">CSV</button></div>'
function bindExport(id, filename, rows, extraMeta = {}, snapshot = () => $(id).cloneNode(true)) {
  if ($(id)) $(id).exportData = { rows, extraMeta, snapshot }
  const name = (format) => (typeof filename === 'function' ? filename(format) : filename) + '.' + format
  const serialize = () => {
    const copy = snapshot()
    copy.querySelectorAll('.interactive').forEach((n) => n.remove())
    const meta = document.createElementNS('http://www.w3.org/2000/svg', 'metadata')
    meta.textContent = JSON.stringify(extraMeta)
    copy.prepend(meta)
    return new XMLSerializer().serializeToString(copy)
  }
  $('svg-' + id).onclick = () => downloadText(name('svg'), serialize(), 'image/svg+xml;charset=utf-8')
  $('png-' + id).onclick = async () => {
    const destination = name('png')
    const picture = new Image()
    const url = URL.createObjectURL(new Blob([serialize()], { type: 'image/svg+xml;charset=utf-8' }))
    try {
      picture.src = url
      await picture.decode()
      const canvas = document.createElement('canvas')
      canvas.width = picture.naturalWidth * 2
      canvas.height = picture.naturalHeight * 2
      canvas.getContext('2d').drawImage(picture, 0, 0, canvas.width, canvas.height)
      canvas.toBlob((blob) => {
        if (!blob) return notifyError(Error('PNG 编码失败，请使用 SVG。'))
        downloadText(destination, blob, 'image/png')
      }, 'image/png')
    } catch (err) {
      notifyError(err)
    } finally {
      URL.revokeObjectURL(url)
    }
  }
  $('csv-' + id).onclick = () => downloadRows(name('csv'), rows())
}
function downloadRows(filename, rows) {
  const records = []
  for (const row of rows) {
    records.push(row.map((v) => (typeof v === 'number' ? v : escapeCSV(csvLabel(v)))).join(','))
  }
  downloadText(filename, '\uFEFF' + records.join('\r\n'), 'text/csv;charset=utf-8')
}
function csvLabel(value) {
  const s = String(value ?? '')
  return /^\s*[=+@-]/.test(s) ? "'" + s : s
}
function bindPairExport(name, filename) {
  const panels = [$('field0'), $('field1')]
  if (panels.some((p) => !p)) return
  const meta = { title: name, panels: panels.map((p) => p.exportData.extraMeta) }
  const width = +panels[0].getAttribute('width'),
    height = +panels[0].getAttribute('height')
  const w = width * 2 + 24,
    h = height + 64
  const pair = document.querySelector('#labOutput .field-pair')
  pair.insertAdjacentHTML(
    'beforebegin',
    '<div class="row pair-export"><b>A / B · 统一色标</b>' + buttons('fieldPair') + '</div>',
  )
  function snapshot() {
    const box = document.createElement('div')
    const header =
      txt(20, 26, name, 'start', 19, '#173d53', 650, w - 300) +
      txt(w - 20, 25, 'OEAL　·　A / B 统一色标', 'end', 15, '#17556a', 500) +
      txt(20, 52, 'A', 'start', 18, colors[0], 700) +
      txt(width + 44, 52, 'B', 'start', 18, colors[1], 700) +
      ln(width + 12, 36, width + 12, h - 12)
    box.innerHTML = svgBox(w, h, name, header, 'fieldPair')
    const parent = box.firstElementChild
    panels.forEach((panel, i) => {
      const copy = panel.cloneNode(true)
      copy.setAttribute('x', i * (width + 24))
      copy.setAttribute('y', 60)
      parent.append(copy)
    })
    return parent
  }
  function* csv() {
    for (const [i, p] of panels.entries()) {
      let header = true
      for (const row of p.exportData.rows()) {
        if (header) {
          if (!i) yield ['面板', ...row]
          header = false
        } else yield [letter(i), ...row]
      }
    }
  }
  bindExport('fieldPair', filename, csv, meta, snapshot)
}
function logTicks(lo, hi) {
  let values = []
  for (let i = Math.floor(Math.log10(lo)); i <= Math.ceil(Math.log10(hi)); i++)
    for (const v of [1, 2, 5])
      if (v * 10 ** i >= lo * (1 - 1e-12) && v * 10 ** i <= hi * (1 + 1e-12)) values.push(v * 10 ** i)
  if (values.length < 2) values = [lo, hi]
  if (values.length > 13)
    values = values.filter((v) => Math.abs(Math.log10(v) - Math.round(Math.log10(v))) < 1e-8)
  return values
}
function ticks(lo, hi, n) {
  if (lo === hi) {
    const pad = Math.abs(lo) * 0.05 || 1
    lo -= pad
    hi += pad
  }
  const raw = (hi - lo) / n,
    power = 10 ** Math.floor(Math.log10(raw))
  const step = ([1, 2, 2.5, 5, 10].find((x) => x * power >= raw) || 10) * power
  const values = []
  for (let i = 0; i <= n + 1; i++) {
    const value = (Math.ceil(lo / step - 1e-10) + i) * step
    if (value > hi + step * 1e-9) break
    values.push(Math.abs(value) < step * 1e-9 ? 0 : value)
  }
  return values
}
function tickFormat(values) {
  for (let n = 5; n <= 15; n++) {
    const set = new Set(values.map((v) => fmt(v, n)))
    if (set.size === values.length) return (value) => fmt(value, n)
  }
  return String
}
function marker(i, x, y, size = 4) {
  const fill = colors[i]
  if (i === 0) return dot(x, y, size, fill)
  if (i === 1)
    return (
      '<rect x="' +
      (x - size) +
      '" y="' +
      (y - size) +
      '" width="' +
      2 * size +
      '" height="' +
      2 * size +
      '" stroke="white" fill="' +
      fill +
      '"/>'
    )
  const s = size + 1
  return (
    '<path d="M' +
    x +
    ' ' +
    (y - s) +
    ' L' +
    (x + s) +
    ' ' +
    (y + (i === 2 ? s : 0)) +
    (i === 3 ? ' L' + x + ' ' + (y + s) : '') +
    ' L' +
    (x - s) +
    ' ' +
    (y + (i === 2 ? s : 0)) +
    ' Z" fill="' +
    fill +
    '" stroke="white"/>'
  )
}
// All line views share their tick layout, readout and export logic. No resampling.
function legendLayout(lines) {
  const measure = document.createElement('canvas').getContext('2d')
  measure.font = '600 14px "Segoe UI","Microsoft YaHei",sans-serif'
  let top = 77
  const entries = []
  for (let i = 0; i < lines.length; i += 2) {
    let height = 1
    for (let j = i; j < Math.min(i + 2, lines.length); j++) {
      const words = (letter(j) + '　' + lines[j].label).split(/(?<=[/ ·_])/u)
      const parts = ['']
      for (const word of words) {
        if (measure.measureText(parts.at(-1) + word).width > 486 && parts.at(-1)) parts.push('')
        for (const ch of word) {
          if (measure.measureText(parts.at(-1) + ch).width > 486) parts.push('')
          parts[parts.length - 1] += ch
        }
      }
      entries.push({ x: 26 + (j % 2) * 555, y: top, parts })
      height = Math.max(height, parts.length)
    }
    top += 27 + (height - 1) * 21
  }
  return { entries, end: top - 7 }
}
function linePlot(cfg) {
  const { title, subtitle, lines, panels, xLabel, xUnit, log, footer } = cfg
  const w = 1160,
    left = 133,
    right = 1112,
    area = right - left
  const { entries, end: legendEnd } = legendLayout(lines)
  const chartH = panels.length === 1 ? 340 : 211
  const tops = panels.map((_, i) => legendEnd + 42 + i * (chartH + 65))
  const bottom = tops.at(-1) + chartH,
    h = bottom + 115
  const lo = Math.min(...lines.map((l) => l.x[0])),
    hi = Math.max(...lines.map((l) => l.x.at(-1)))
  M.check(Number.isFinite(lo) && hi > lo && (!log || lo > 0), '横轴至少需要两个不同的有效值。')
  const fx = (v) => (log ? Math.log10(v) : v),
    span = fx(hi) - fx(lo)
  const X = (v) => left + (area * (fx(v) - fx(lo))) / span
  const invX = (x) => (log ? 10 ** (fx(lo) + (span * (x - left)) / area) : lo + (span * (x - left)) / area)
  const xt = cfg.ticks || (log ? logTicks(lo, hi) : ticks(lo, hi, 8)),
    xf = tickFormat(xt)
  let body =
    txt(26, 30, title, 'start', 20, '#112e3e', 650, 850) +
    txt(right, 29, cfg.badge, 'end', 13, '#006c63', 600, 230)
  body += txt(26, 54, subtitle, 'start', 14, '#516a7d', 400, 1090)
  entries.forEach(({ x: u, y: v, parts }, i) => {
    body += ln(u, v, u + 42, v, colors[i], 2.8, dashes[i]) + marker(i, u + 21, v, 4.5)
    parts.forEach((part, j) => {
      body += txt(u + 52, v + 5 + 21 * j, part, 'start', 14, colors[i], 600, 495)
    })
  })
  const yFunctions = []
  panels.forEach((panel, j) => {
    const top = tops[j],
      end = top + chartH
    const column = (l) => l[panel.key]
    const ss = lines.map((l) => M.stats(column(l)))
    const min = Math.min(...ss.map((s) => s.min)),
      max = Math.max(...ss.map((s) => s.max))
    const any = Number.isFinite(min) && Number.isFinite(max)
    const gap = (max - min) * 0.085 || Math.abs(max) * 0.05 || 1
    const lower = any ? (panel.zero ? Math.min(0, min) : min - gap) : 0
    const upper = any ? max + gap : 1
    const Y = (v) => end - ((v - lower) * chartH) / (upper - lower)
    yFunctions.push(Y)
    const yt = ticks(lower, upper, 6),
      yf = tickFormat(yt)
    body += txt(26, top - 13, panel.title, 'start', 15, '#1d4053', 600, 860)
    if (panel.caption) body += txt(right, top - 13, panel.caption, 'end', 13, '#61798b', 400, 220)
    if (!any) {
      body += txt((left + right) / 2, top + chartH / 2, '零响应，幅值对数及相位无定义', 'middle', 16)
    }
    if (log && hi / lo >= 10) {
      for (let exp = Math.floor(Math.log10(lo)); exp < Math.ceil(Math.log10(hi)); exp++) {
        for (let j = 2; j < 10; j++) {
          const v = j * 10 ** exp
          if (v > lo && v < hi) body += ln(X(v), top, X(v), end, '#ecf1f4', 0.9)
        }
      }
    }
    for (const v of xt) {
      const x = X(v)
      body += ln(x, top, x, end)
      if (j === panels.length - 1) body += txt(x, end + 24, xf(v), 'middle', 13, '#455f70', 400, 87)
    }
    if (any)
      for (const v of yt) {
        const y = Y(v)
        body +=
          ln(left, y, right, y, v === 0 ? '#819aa9' : '#dde7ec') +
          txt(left - 12, y + 5, yf(v), 'end', 13, '#455f70', 400, 105)
      }
    body += ln(left, top, left, end, '#587283', 1.2) + ln(left, end, right, end, '#587283', 1.2)
    if (any && Number.isFinite(panel.guide) && panel.guide > lower && panel.guide < upper) {
      const gy = Y(panel.guide)
      body += ln(left, gy, right, gy, '#667a89', 1.3, '5 4')
    }
    lines.forEach((l, i) => {
      const values = column(l)
      let path = '',
        move = true,
        points = ''
      for (let t = 0; t < l.x.length; t++) {
        const val = values[t]
        if (!Number.isFinite(val)) {
          move = true
          continue
        }
        const x = X(l.x[t]).toFixed(3),
          y = Y(val).toFixed(3)
        if (panel.wrap && t && Math.abs(val - values[t - 1]) > 180) move = true
        path += !move && l.hold ? 'H' + x + 'V' + y : (move ? 'M' : 'L') + x + ' ' + y
        move = false
        if (l.x.length <= 32 || l.showPoints || t === l.mark)
          points += marker(i, +x, +y, l.showPoints ? 3 : 4.5)
      }
      body +=
        '<path fill="none" stroke="' +
        colors[i] +
        '" stroke-width="' +
        (i ? 2.1 : 2.6) +
        '" stroke-dasharray="' +
        dashes[i] +
        '" stroke-linejoin="round" d="' +
        path +
        '"/>' +
        points
      if (j === 0 && Number.isInteger(l.witnessIndex)) {
        const k = l.witnessIndex,
          x = X(l.x[k]),
          y = Y(l.y[k])
        body +=
          '<g class="field-witness">' +
          ln(x, top, x, end, colors[i], 1.25, '3 4') +
          marker(i, x, y, 6) +
          '</g>'
      }
      if (
        j === 0 &&
        l.guide &&
        l.guide.x >= lo &&
        l.guide.x <= hi &&
        l.guide.y >= lower &&
        l.guide.y <= upper
      ) {
        const x = X(l.guide.x),
          y = Y(l.guide.y)
        body += ln(x, y, x, end, colors[i], 1.2, '4 4') + marker(i, x, y, 6)
      }
    })
  })
  body += txt(
    (left + right) / 2,
    bottom + 51,
    xLabel + ' / ' + xUnit + (log ? '　·　对数刻度' : ''),
    'middle',
    16,
    '#213e51',
    600,
  )
  body += txt(26, bottom + 80, footer, 'start', 13, '#526d7e', 400, 1100)
  body += txt(26, bottom + 101, 'OEAL　·　' + cfg.stamp, 'start', 12, '#526d7e', 400, 1100)
  body += '<g id="labCursor" class="interactive"></g>'
  const el = $('lineFigure')
  el.innerHTML =
    '<div class="row"><small>移动指针查看最近采样点，单击固定或释放，← → 沿 A 逐点查看。</small>' +
    buttons('labPlot') +
    '</div><div class="scroll">' +
    svgBox(w, h, title, body) +
    '</div><div class="readings" id="lineReadout" aria-live="off"></div>'
  const plot = $('labPlot')
  let idx = 0,
    locked = false
  function read(x) {
    const cursor = clamp(x, lo, hi)
    idx = M.nearest(lines[0].x, cursor)
    let shapes = tops.map((t) => ln(X(cursor), t, X(cursor), t + chartH, '#334f64', 1, '3 4')).join('')
    const readout = lines.map((l, i) => {
      if (cursor < l.x[0] || cursor > l.x.at(-1)) return letter(i) + '　超出该曲线范围'
      const k = M.nearest(l.x, cursor)
      const labels = panels.map((p, j) => {
        const y = l[p.key][k]
        if (p.key === 'difference' && !Number.isFinite(y)) return i ? '差值未配对' : '差值基准'
        if (Number.isFinite(y)) shapes += marker(i, X(l.x[k]), yFunctions[j](y), 5)
        const label = p.short === 'y' && l.field ? quantity(l.field)[0] : p.short
        return label + ' ' + (Number.isFinite(y) ? fmt(y, 9) + ' ' + p.unit : '未定义')
      })
      return letter(i) + '　' + fmt(l.x[k], 9) + ' ' + xUnit + '　' + labels.join('　')
    })
    $('labCursor').innerHTML = shapes
    $('lineReadout').textContent = (locked ? '已固定　' : '') + readout.join('\n')
  }
  read(lines[0].x[cfg.cursor ?? Math.floor(lines[0].x.length * 0.4)] ?? lo)
  plot.onpointermove = (ev) => {
    if (!locked) read(invX(localPoint(plot, ev).x))
  }
  plot.onclick = (ev) => {
    locked = !locked
    read(invX(localPoint(plot, ev).x))
  }
  plot.onkeydown = (ev) => {
    if (['ArrowLeft', 'ArrowRight'].includes(ev.key)) {
      ev.preventDefault()
      read(lines[0].x[clamp(idx + (ev.key === 'ArrowLeft' ? -1 : 1), 0, lines[0].x.length - 1)])
    }
  }
  bindExport('labPlot', cfg.filename, cfg.csv, {
    title,
    subtitle,
    footer,
    source: lines.map((l) => l.source),
    stamp: cfg.stamp,
  })
}
function provenance(lines, description) {
  return (
    '<details><summary>数据来源与计算条件</summary><p>' +
    esc(description) +
    '</p>' +
    lines
      .map(
        (l, i) =>
          '<div class="source-line">' +
          chip(i) +
          '　' +
          esc(l.label) +
          '　' +
          esc(l.source) +
          (l.e ? '　' + sourceLink(l.e.key) : '') +
          '</div>',
      )
      .join('') +
    '</details>'
  )
}
function figureArea(heading, lines, body, description) {
  if (lines.some((l) => l.motor)) body += motorCredits()
  $('labOutput').innerHTML =
    '<div id="lineFigure" class="figure"></div><article><h2>' +
    esc(heading) +
    '</h2>' +
    body +
    provenance(lines, description) +
    '</article>'
}
