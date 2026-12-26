// Reuse the containing element and P1 shape functions as the clock moves.
// The sliding band is a gap in the native mesh. Do not paint across it.
function raster(mesh, size, linear) {
  const { xy, tri } = mesh
  const owner = new Int32Array(size * size).fill(-1)
  const w1 = linear && new Float32Array(owner.length),
    w2 = linear && new Float32Array(owner.length)
  const pixels = xy.map((x, i) => size * (0.5 + (i % 2 ? -10 : 10) * x) - 0.5)
  for (let i = 0; i < tri.length; i += 3) {
    const a = tri[i] * 2,
      b = tri[i + 1] * 2,
      c = tri[i + 2] * 2
    const x0 = pixels[a],
      y0 = pixels[a + 1],
      x1 = pixels[b],
      y1 = pixels[b + 1],
      x2 = pixels[c],
      y2 = pixels[c + 1]
    const left = Math.max(0, Math.ceil(Math.min(x0, x1, x2))),
      right = Math.min(size - 1, Math.floor(Math.max(x0, x1, x2)))
    const top = Math.max(0, Math.ceil(Math.min(y0, y1, y2))),
      bottom = Math.min(size - 1, Math.floor(Math.max(y0, y1, y2)))
    const u = x1 - x0,
      v = y1 - y0,
      h = x2 - x0,
      k = y2 - y0,
      inv = 1 / (u * k - v * h)
    for (let y = top; y <= bottom; y++)
      for (let x = left; x <= right; x++) {
        const p = ((x - x0) * k - (y - y0) * h) * inv,
          q = ((y - y0) * u - (x - x0) * v) * inv
        if (p < -1e-7 || q < -1e-7 || p + q > 1.0000001) continue
        const j = y * size + x
        owner[j] = i / 3
        if (linear) {
          w1[j] = p
          w2[j] = q
        }
      }
  }
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const context = canvas.getContext('2d'),
    bitmap = context.createImageData(size, size)
  const words = new Uint32Array(bitmap.data.buffer)
  const outline = [new Path2D(), new Path2D()]
  if (!linear) {
    for (let i = 0; i < mesh.edges.length; i += 2) {
      const a = 2 * mesh.edges[i],
        b = 2 * mesh.edges[i + 1]
      const path = outline[Number(rotorAt(xy[a], xy[a + 1]))]
      path.moveTo(pixels[a] + 0.5, pixels[a + 1] + 0.5)
      path.lineTo(pixels[b] + 0.5, pixels[b + 1] + 0.5)
    }
  }
  function render(target, values, scale, phi) {
    const { lut, lo, hi } = scale,
      coeff = (lut.length - 1) / (hi - lo)
    for (let j = 0; j < owner.length; j++) {
      const i = owner[j]
      if (i < 0) continue
      let value
      if (linear) {
        const f = 3 * i,
          a = values[tri[f]]
        value = a + (values[tri[f + 1]] - a) * w1[j] + (values[tri[f + 2]] - a) * w2[j]
      } else value = values[i]
      words[j] = lut[clamp(Math.round((value - lo) * coeff), 0, lut.length - 1)]
    }
    context.putImageData(bitmap, 0, 0)
    if (target.width !== size || target.height !== size) target.width = target.height = size
    const ctx = target.getContext('2d')
    ctx.clearRect(0, 0, size, size)
    if (linear) {
      ctx.drawImage(canvas, 0, 0)
      return
    }
    ctx.drawImage(canvas, 0, 0)
    ctx.strokeStyle = 'rgba(255,255,255,.54)'
    ctx.lineWidth = size / 480
    ctx.stroke(outline[0])
    ctx.save()
    ctx.translate(size / 2, size / 2)
    ctx.beginPath()
    ctx.arc(0, 0, size * 0.2735, 0, 2 * Math.PI)
    ctx.clip()
    ctx.clearRect(-size / 2, -size / 2, size, size)
    ctx.rotate(-phi)
    ctx.drawImage(canvas, -size / 2, -size / 2)
    ctx.translate(-size / 2, -size / 2)
    ctx.stroke(outline[1])
    ctx.restore()
  }
  return { render, owner, size }
}
// Locate in the native triangle mesh, not in the lower-resolution view.
// Coordinates submitted by the user are always in the stationary frame.
function probeTools(pair, frames, redraw) {
  const lookups = new Map()
  function find(geometry) {
    if (!lookups.has(geometry)) lookups.set(geometry, locator(geometry))
    return lookups.get(geometry)
  }
  const bar = $('rProbe')
  function prepare() {
    const at = state.probe
    // The next render restores both full frame buffers before any display.
    for (const [i, r] of pair.runs.entries()) {
      for (const key of Object.keys(pointSignal)) delete r.y[key]
      if (at?.pinned) Object.assign(r.y, probeHistory(r, pair, at, find, pair.buffers[i]))
    }
    const menu = $('rSignal')
    const options = Object.keys(signal).filter(
      (key) => !Object.hasOwn(pointSignal, key) || pair.runs.every((r) => r.y[key]?.every(Number.isFinite)),
    )
    menu.replaceChildren(...options.map((key) => new Option(caption(key), key)))
    if (!options.includes(state.wave)) state.wave = 'iq'
    menu.value = state.wave
  }
  function refresh() {
    prepare()
    draw()
    redraw()
  }
  function draw() {
    const at = state.probe
    const marks = $('rWork').querySelectorAll('.r-cross')
    for (const mark of marks) {
      mark.hidden = !at
      if (at) {
        mark.style.left = ((fieldLeft + side * (0.5 + at.x / 0.1)) / width) * 100 + '%'
        mark.style.top = ((fieldTop + side * (0.5 - at.y / 0.1)) / height) * 100 + '%'
      }
    }
    bar.classList.toggle('r-pinned', !!at?.pinned)
    if (!at) {
      bar.innerHTML =
        '<span>移动探针读取场值，单击锁定位置并查看该点波形</span><span>孔内指针为机械角 θₘ · 图中空白区域无场解</span>'
      return
    }
    const { x, y } = at
    // Keep the unlock button mounted while the displayed values advance.
    if (bar.children.length !== 4 || !!bar.querySelector('button') !== at.pinned) {
      bar.innerHTML =
        '<span></span><span></span><span></span><span>' +
        (at.pinned
          ? '<button type="button" id="rPointB">磁场曲线</button> <button type="button" id="rPointT">温度曲线</button> <button type="button" id="rUnlock">解除锁定</button>'
          : '单击锁定') +
        '</span>'
      for (let i = 0; i < 2; i++) bar.children[i + 1].style.color = colors[i]
      if (at.pinned) {
        for (const [id, key] of [
          ['rPointB', 'probeMag'],
          ['rPointT', 'probeRise'],
        ]) {
          const button = $(id)
          button.disabled = !$('rSignal').querySelector('option[value="' + key + '"]')
          button.title = button.disabled ? '该坐标缺少完整的双组场值' : '在时域波形中比较探针位置的当前物理量'
        }
      }
    }
    bar.children[0].textContent = 'x = ' + (x * 1000).toFixed(2) + ' mm　y = ' + (y * 1000).toFixed(2) + ' mm'
    for (const [i, { f, values }] of frames.entries()) {
      const j = magneticCell(find, f.geometry, x, y, f.c, f.s),
        temp = find(pair.mesh)(x, y, values)
      const B = j === null ? '无解' : fmt(f[state.mag][j], 6) + ' T'
      const t =
        temp === null ? '无解' : state.temp === 'absolute' ? temp.toFixed(8) + ' °C' : fmt(temp, 6) + ' µK'
      bar.children[i + 1].textContent =
        letter(i) +
        '　' +
        { mag: '|B|', bx: 'Bₓ', by: 'Bᵧ' }[state.mag] +
        ' = ' +
        B +
        '　' +
        (state.temp === 'absolute' ? 'T' : 'ΔT_Cu') +
        ' = ' +
        t
    }
  }
  function release() {
    state.probe = null
    refresh()
  }
  bar.onclick = (ev) => {
    const id = ev.target.closest('button')?.id
    if (!id) return
    if (id === 'rUnlock') return release()
    const keys = { mag: 'probeMag', bx: 'probeBx', by: 'probeBy', rise: 'probeRise', absolute: 'probeTemp' }
    const menu = $('rSignal')
    menu.value = keys[id === 'rPointB' ? state.mag : state.temp]
    menu.dispatchEvent(new Event('change'))
    if (!$('rWork').classList.contains('r-fit')) $('rWork').scrollIntoView({ block: 'start' })
  }
  for (const el of $('rWork').querySelectorAll('.r-mag svg.lab-viz,.r-temp svg.lab-viz')) {
    const track = (ev, pinned) => {
      const { x, y } = localPoint(el, ev)
      const a = (x - fieldLeft) / side,
        b = (y - fieldTop) / side
      state.probe =
        a >= 0 && a <= 1 && b >= 0 && b <= 1 ? { x: (a - 0.5) * 0.1, y: (0.5 - b) * 0.1, pinned } : null
      if (!pinned) draw()
    }
    el.onpointermove = (ev) => {
      if (!state.probe?.pinned && ev.pointerType !== 'touch') track(ev, false)
    }
    el.onpointerleave = () => {
      if (!state.probe?.pinned) {
        state.probe = null
        draw()
      }
    }
    el.onclick = (ev) => {
      if (state.probe?.pinned) return release()
      track(ev, true)
      refresh()
    }
  }
  prepare()
  return draw
}
function bearing(theta, i) {
  const cx = fieldLeft + side / 2,
    cy = fieldTop + side / 2
  return (
    '<g transform="translate(' +
    cx +
    ' ' +
    cy +
    ')"><circle r="24" fill="#fff" stroke="#8ca5ab" stroke-width=".9" />' +
    ln(-21, 0, 21, 0, '#8096a2', 1, '3 3') +
    ln(0, -21, 0, 21, '#a8b9c2', 1, '3 3') +
    '<path transform="rotate(' +
    -theta +
    ')" d="M-15 -1.5 H11 V-5 L22 0 L11 5 V1.5 H-15Z" fill="' +
    colors[i] +
    '"/>' +
    dot(0, 0, 3.8, colors[i]) +
    '</g>'
  )
}
function lutScale(lo, hi, palette, unit) {
  M.check(hi > lo && Number.isFinite(hi - lo), '无效色标范围')
  const rgba = new Uint8Array(1024 * 4)
  for (let i = 0; i < 1024; i++) rgba.set([...rgb(palette, i / 1023), 255], i * 4)
  return { lo, hi, palette, unit, lut: new Uint32Array(rgba.buffer) }
}
const fieldLeft = 66,
  fieldTop = 21,
  side = 238
const width = 414,
  height = 316
function spatialAxes(scale, id, compact = false) {
  const x = fieldLeft,
    y = fieldTop,
    bottom = y + side
  const font = compact ? 19 : 14
  let s =
    '<rect x="' +
    x +
    '" y="' +
    y +
    '" width="' +
    side +
    '" height="' +
    side +
    '" fill="#f7fafc" stroke="#92a7b4"/>'
  for (const v of [-50, -25, 0, 25, 50]) {
    const X = x + ((v + 50) * side) / 100,
      Y = bottom - ((v + 50) * side) / 100
    s += ln(X, bottom, X, bottom + 4, '#476072') + txt(X, bottom + 20, v, 'middle', font)
    s += ln(x - 5, Y, x, Y, '#476072') + txt(x - (compact ? 22 : 14), Y + 5, v, 'end', font)
    if (v > -50 && v < 50)
      s += ln(x, Y, x + side, Y, '#dbe6ec', 1, '3 3') + ln(X, y, X, bottom, '#dbe6ec', 1, '3 3')
  }
  s += txt(x + side / 2, 309, '位置 x / mm', 'middle', font + 1, '#244354', 600)
  s +=
    '<g transform="translate(' +
    (compact ? -7 : 19) +
    ' 145) rotate(-90)">' +
    txt(0, 0, '位置 y / mm', 'middle', font + 1, '#244354', 600) +
    '</g>'
  return s + scaleBar('rs' + id, 320, 43, 219, scale, scale.unit, compact ? 109 : 60, compact ? 18 : 12.5)
}
function rangeOf(values, count = 4) {
  let low = Infinity,
    high = -Infinity
  for (const ys of values)
    for (const y of ys)
      if (Number.isFinite(y)) {
        low = Math.min(low, y)
        high = Math.max(high, y)
      }
  M.check(Number.isFinite(high - low), '没有可显示的数据')
  if (high === low) {
    const d = Math.abs(low) * 0.05 || 1
    low -= d
    high += d
  }
  const rough = (high - low) / count
  const decade = 10 ** Math.floor(Math.log10(rough))
  const step = [1, 2, 2.5, 5, 10].map((x) => x * decade).find((x) => x >= rough) || 10 * decade
  const first = Math.floor(low / step),
    end = Math.ceil(high / step)
  const ticks = Array.from({ length: end - first + 1 }, (_, i) => (first + i) * step)
  return { lo: ticks[0], hi: ticks.at(-1), ticks }
}
const axisColor = '#344f63'
function wavePlot(runs, key, w = 1270, h = 195) {
  const narrow = w < 695
  const waveLeft = narrow ? 85 : 110,
    waveRight = w - 24,
    waveBottom = h - 51
  const ref = key === 'iq',
    traces = runs.map((r) => r.y[key])
  if (ref) traces.push(...runs.map((r) => r.y.ref))
  const [, first, end, marksMs] = limits()
  const { lo, hi, ticks } = rangeOf(
    traces.map((a) => a.subarray(first, end + 1)),
    h < 170 ? 3 : 4,
  )
  const x = (k) => waveLeft + ((k - first) / (end - first)) * (waveRight - waveLeft),
    y = (v) => waveBottom - ((v - lo) / (hi - lo)) * (waveBottom - 21)
  const label = tickFormat(ticks)
  const textSize = narrow || h < 175 ? 12 : 14
  const on = Math.max(first, 5),
    off = Math.min(end, 45)
  let s =
    '<rect x="' +
    x(on) +
    '" y="21" width="' +
    Math.max(0, x(off) - x(on)) +
    '" height="' +
    (waveBottom - 21) +
    '" fill="#fff4df"/>'
  for (const v of ticks) {
    s +=
      ln(waveLeft, y(v), waveRight, y(v), v === 0 ? '#8ba2b1' : '#d7e4ea') +
      txt(waveLeft - 8, y(v) + 4, label(v), 'end', textSize, axisColor, 450, waveLeft - 35)
  }
  const ticksMs = narrow ? marksMs.filter((v, i) => i % 2 === 0 || i === marksMs.length - 1) : marksMs
  for (const ms of ticksMs) {
    const u = x(ms / timeMs(1))
    s +=
      ln(u, 21, u, waveBottom + 4) +
      txt(u, waveBottom + 20, ms, ms === ticksMs[0] ? 'start' : 'middle', textSize, axisColor, 450)
  }
  s +=
    ln(waveLeft, 21, waveLeft, waveBottom, axisColor) +
    ln(waveLeft, waveBottom, waveRight, waveBottom, axisColor)
  s +=
    '<g transform="translate(19 ' +
    (21 + waveBottom) / 2 +
    ') rotate(-90)">' +
    txt(0, 0, caption(key), 'middle', textSize + 1, axisColor, 600, waveBottom + 10) +
    '</g>'
  s += txt((waveLeft + waveRight) / 2, h - 6, '时间 t / ms', 'middle', textSize + 1, axisColor, 600)
  for (const [idx, name] of [
    [5, '给定 · 0.25 ms'],
    [45, '释放 · 2.25 ms'],
  ]) {
    if (idx < first || idx > end) continue
    s += ln(x(idx), 21, x(idx), waveBottom, '#b2833c', 1.1, '3 4')
    if (!narrow)
      s += txt(
        idx === end ? x(idx) - 2 : x(idx) + 3,
        13,
        name,
        idx === end ? 'end' : 'start',
        12,
        '#94601e',
        600,
        x(45) - x(5) - 8,
      )
  }
  if (narrow)
    s += txt(waveLeft, 13, '给定脉冲 · 0.25 – 2.25 ms', 'start', 12, '#94601e', 600, waveRight - waveLeft)
  function curve(data, color, dash, thick, steps = false) {
    let path = ''
    for (let i = first; i <= end; i++)
      if (Number.isFinite(data[i])) {
        path +=
          (!path ? 'M' : steps ? 'H' : 'L') +
          x(i).toFixed(3) +
          (steps && path ? 'V' : ' ') +
          y(data[i]).toFixed(4)
      }
    return (
      '<path d="' +
      path +
      '" stroke="' +
      color +
      '" stroke-width="' +
      thick +
      '" fill="none" stroke-dasharray="' +
      dash +
      '" stroke-linejoin="round"/>'
    )
  }
  if (ref) {
    const same = runs[0].t.target_a === runs[1].t.target_a
    s += curve(runs[0].y.ref, same ? '#697f90' : colors[0], '3 4', 1.8, true)
    if (!same) s += curve(runs[1].y.ref, colors[1], '3 4', 1.8, true)
  }
  runs.forEach((r, i) => {
    s += curve(r.y[key], colors[i], dashes[i], i ? 2.1 : 2.6, key === 'ref')
  })
  function marks(k) {
    return (
      ln(0, 21, 0, waveBottom, '#183749', 1.5) +
      runs
        .map((r, i) => {
          const v = r.y[key][k]
          return Number.isFinite(v) ? dot(0, y(v), i ? 4 : 7, colors[i]) : ''
        })
        .join('')
    )
  }
  return {
    plot: (k) => s + '<g id="rCursor" transform="translate(' + x(k) + ' 0)">' + marks(k) + '</g>',
    tick: (px) => first + ((px - waveLeft) / (waveRight - waveLeft)) * (end - first),
    update: (k) => {
      $('rCursor').setAttribute('transform', 'translate(' + x(k) + ' 0)')
      $('rCursor').innerHTML = marks(k)
    },
  }
}

// A common orthographic projection for both runs. Surface colours show the
// same ordinate as the vertical axis. Rings identify the nine slice nodes.
function surface(runs, state, compact = false) {
  const key = state.map,
    signalIndex = mapSignals[key]
  const raw = runs.map((r) =>
    r.grids.flatMap((g) => Array.from({ length: 9 }, (_, i) => g[i * 6 + signalIndex])),
  )
  const limits = rangeOf(raw, 4)
  const bipolar = raw.some((a) => a.some((v) => v < 0)) && raw.some((a) => a.some((v) => v > 0))
  const bound = Math.max(Math.abs(limits.lo), Math.abs(limits.hi))
  const lo = bipolar ? -bound : limits.lo,
    hi = bipolar ? bound : limits.hi
  const palette = bipolar ? signedColors : positiveColors
  const font = compact ? 19 : 13
  const shades = Array.from({ length: 256 }, (_, i) => 'rgb(' + rgb(palette, i / 255).join(',') + ')')
  return (r, k, lane) => {
    const az = (state.az * Math.PI) / 180,
      elev = (state.elev * Math.PI) / 180
    const c = Math.cos(az),
      s = Math.sin(az),
      v = Math.sin(elev)
    // Fit all eight corners above the baseline reserved for ticks/axis labels.
    const span = c + s,
      zHeight = 202 - 200 * v
    const steps = compact ? (zHeight < 110 ? 2 : 4) : zHeight < 78 ? 2 : 4
    const ticks = Array.from({ length: steps + 1 }, (_, i) => lo + ((hi - lo) * i) / steps)
    const label = tickFormat(ticks)
    const scale = 143 / span,
      cx = 228,
      cy = 245 - 100 * v
    const p = (d, q, z) => [
      cx + scale * ((c * d) / 0.6 - (s * q) / 1.5),
      cy + ((100 * v) / span) * ((s * d) / 0.6 + (c * q) / 1.5) - ((z - lo) / (hi - lo)) * zHeight,
    ]
    const line = (a, b, ...rest) => ln(...a, ...b, ...rest)
    const coord = (point) => point.map((x) => x.toFixed(2)).join(',')
    const floor = (d, q) => p(d, q, lo)
    const grid = r.grids[k]
    const Z = (d, q) => sample(grid, d, q, signalIndex)
    let g =
      txt(compact ? -34 : 12, 23, caption(key), 'start', font + 2, axisColor, 650, compact ? 278 : 226) +
      txt(compact ? 448 : 400, 23, 'θₘ = ' + r.y.theta[k].toFixed(3) + '°', 'end', font + 1, axisColor, 600)
    const corner = floor(-0.6, 1.5)
    for (const z of ticks) {
      const a = p(-0.6, 1.5, z),
        b = p(-0.6, -1.5, z),
        end = p(0.6, -1.5, z)
      g +=
        line(a, b) +
        line(b, end) +
        txt(a[0] - 16, a[1] + 4, label(z), 'end', font, axisColor, 450, compact ? 106 : 63)
    }
    g += line(corner, p(-0.6, 1.5, hi), axisColor, 1.2)
    const gradient = 'rAxisMap' + lane
    g +=
      '<defs><linearGradient id="' +
      gradient +
      '" x1="0" y1="1" x2="0" y2="0">' +
      palette
        .map((col, i) => '<stop offset="' + i / (palette.length - 1) + '" stop-color="' + col + '"/>')
        .join('') +
      '</linearGradient></defs><rect x="' +
      (corner[0] - 10) +
      '" y="' +
      (corner[1] - zHeight) +
      '" width="7" height="' +
      zHeight +
      '" fill="url(#' +
      gradient +
      ')" stroke="#476072" stroke-width=".45"/>'
    for (const d of mapNodes) g += line(floor(d, -1.5), floor(d, 1.5))
    for (const q of qNodes) g += line(floor(-0.6, q), floor(0.6, q))
    const front = floor(0.6, 1.5)
    g += line(front, corner, axisColor, 1.3) + line(front, floor(0.6, -1.5), axisColor, 1.3)
    const cells = 10
    const rows = Array.from({ length: cells + 1 }, (_, i) =>
      Array.from({ length: cells + 1 }, (_, j) => {
        const d = 1.2 * (i / cells - 0.5),
          q = 3 * (j / cells - 0.5),
          z = Z(d, q)
        return { point: p(d, q, z), z }
      }),
    )
    for (let i = 0; i < cells; i++)
      for (let j = 0; j < cells; j++) {
        const group = [rows[i][j], rows[i][j + 1], rows[i + 1][j + 1], rows[i + 1][j]]
        const z = group.reduce((t, a) => t + a.z, 0) / 4
        g +=
          '<polygon points="' +
          group.map((a) => coord(a.point)).join(' ') +
          '" fill="' +
          shades[clamp(Math.round((255 * (z - lo)) / (hi - lo)), 0, 255)] +
          '" stroke="#1b545f" stroke-width=".52"/>'
      }
    for (const d of mapNodes) for (const q of qNodes) g += dot(...p(d, q, Z(d, q)), 3.4, '#133b51')
    const d = r.y.id[k],
      q = r.y.iq[k],
      z = r.y[key][k],
      now = p(d, q, z)
    const trail = []
    for (let j = Math.max(0, k - 16); j <= k; j++) {
      const a = r.y.id[j],
        b = r.y.iq[j]
      trail.push(coord(p(a, b, Z(a, b))))
    }
    g += line(now, floor(d, q), '#2b3746', 1.2, '4 3')
    if (trail.length > 1)
      g +=
        '<polyline points="' +
        trail.join(' ') +
        '" stroke="white" stroke-width="3.6" stroke-linejoin="round" fill="none"/><polyline points="' +
        trail.join(' ') +
        '" stroke="' +
        colors[lane] +
        '" stroke-width="2" fill="none"/>'
    g += dot(...now, 7.5, colors[lane], '#163745') + dot(...now, 4, colors[lane])
    for (const d of mapNodes) {
      const a = floor(d, 1.5)
      g += txt(a[0] - 8, a[1] + (compact ? 31 : 22), d, 'end', font)
    }
    for (const q of qNodes) {
      const a = floor(0.6, q)
      g += txt(a[0] + 10, a[1] + (compact ? 31 : 22), q, 'start', font)
    }
    const left = clamp((front[0] + corner[0]) / 2, 75, 158)
    const right = clamp((front[0] + floor(0.6, -1.5)[0]) / 2, 255, 347)
    g +=
      txt(
        compact ? 100 : left,
        306,
        'd 轴电流 i_d / A',
        'middle',
        font + 1,
        axisColor,
        600,
        compact ? 190 : 123,
      ) +
      txt(
        compact ? 322 : right,
        306,
        'q 轴电流 i_q / A',
        'middle',
        font + 1,
        axisColor,
        600,
        compact ? 190 : 123,
      )
    return g
  }
}
