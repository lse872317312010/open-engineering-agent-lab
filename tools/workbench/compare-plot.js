// Offline and hosted entry point. Keep native samples, including variable switching clocks.
;(() => {
  const colors = ['#00776c', '#cd591e', '#5360bd', '#a02d70']
  const fmt = (n, digits = 5) => !Number.isFinite(n) ? '—' : String(+n.toPrecision(digits))
  const clamp = (x, min, max) => Math.max(min, Math.min(max, x))
  const escape = v => String(v).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  function bound(t, time, right = false) {
    let lo = 0, hi = t.length
    while (lo < hi) {
      const mid = (hi + lo) >>> 1
      if (t[mid] < time || (right && t[mid] === time)) lo = mid + 1
      else hi = mid
    }
    return lo
  }
  function stats(line, from, to) {
    const start = bound(line.t, from), end = bound(line.t, to, true)
    let min = Infinity, max = -Infinity, sum = 0
    for (let i = start; i < end; i++) {
      const value = line.y[i]
      min = Math.min(min, value)
      max = Math.max(max, value)
      sum += value * value
    }
    return { start, end, min, max, rms: Math.sqrt(sum / (end - start)), n: end - start }
  }
  function riseLabel(metrics) {
    const e = metrics.riseEvidence
    if (!e) return fmt(metrics.riseMs)
    if (e.status === 'same_interval') return '未分辨（' + fmt(e.first90.intervalMs * 1000, 8) + ' μs）'
    if (e.status === 'unbracketed') return fmt(metrics.riseMs) + '（缺少跨阈值前样本）'
    if (e.status === 'not_reached') return '未记录达到 90%'
    return fmt(metrics.riseMs)
  }
  function riseDetails(metrics, unit) {
    const e = metrics.riseEvidence
    if (!e) return ''
    const sample = r => '索引 ' + r.index + '，t=' + r.timeS + ' s，y=' + r.value + ' ' + unit
    const cross = (r, threshold) => threshold + '：' + (!r ? '未记录达到'
      : (r.previous ? sample(r.previous) + ' → ' + sample(r) + '（区间 ' + fmt(r.intervalMs * 1000, 8) + ' μs）'
        : sample(r) + '（给定切换样本已达阈值，缺少切换后的前样本）'))
    const caveat = e.status === 'same_interval'
      ? '首次记录 ≥10% 与 ≥90% 在同一采样区间，无法分辨。' : ''
    return caveat + ' 原始样本索引（0 起），给定切换索引 ' + e.edgeIndex + '。' +
      cross(e.first10, '10%') + '；' + cross(e.first90, '90%') + '。'
  }
  function mount(host, result) {
    const { traces, reference, signal, unit } = result
    const lines = reference ? [...traces, reference] : traces
    const colorsFor = line => line === reference ? '#65748a' : colors[traces.indexOf(line)]
    const low = Math.min(...lines.map(r => r.t[0]))
    const high = Math.max(...lines.map(r => r.t[r.t.length - 1]))
    const unitText = escape(unit || '1')
    let from = low, to = high, cursor = null, drag = null, layout
    let visibleRef = !!reference
    const root = document.createElement('div')
    root.className = 'oeal-plot'
    host.replaceChildren(root)
    root.innerHTML = `
      <div class="op-head">
        <strong>${escape(signal.label)} <span>/ ${unitText}</span></strong>
        <div class="op-tools">
          <button type="button" data-op="zoom" aria-label="放大时间范围">＋</button>
          <button type="button" data-op="reset">全程</button>
          <button type="button" data-op="csv">导出 CSV</button>
        </div>
      </div>
      <div class="op-legend">${lines.map(line => {
        const label = '<i style="border-color:' + colorsFor(line) + '"></i>' + escape(line.label || '给定')
        return line === reference
          ? '<label><input type="checkbox" checked>' + label + '</label>'
          : '<span>' + label + '</span>'
      }).join('')}</div>
      <div class="op-canvas" tabindex="0" role="group" aria-label="时间波形。左右方向键移动游标，加号放大，Esc 恢复全程。">
        <svg xmlns="http://www.w3.org/2000/svg"></svg>
      </div>
      <div class="op-readout"></div>
      <div class="op-table" tabindex="0" role="region" aria-label="算法性能指标"></div>
      <div class="op-info"></div>`
    const $ = selector => root.querySelector(selector)
    const canvas = $('.op-canvas'), svg = $('svg'), readout = $('.op-readout')
    const button = key => $('[data-op="' + key + '"]')
    const shown = () => visibleRef ? lines : traces
    const zoomed = () => from !== low || to !== high
    function table() {
      let rows = traces.map(r => r.metrics)
      let cols = [['peakAbs', '绝对峰值', unitText], ['rms', 'RMS', unitText],
        ['rmse', '跟踪 RMSE', unitText], ['riseMs', '上升（采样差）', 'ms'],
        ['overshootPct', '超调', '%'], ['settleMs', '调节', 'ms']]
      let note = '按全程原始样本等权统计。RMS 为信号均方根，RMSE 为相对给定的均方根误差。'
      if (zoomed()) {
        rows = traces.map(r => stats(r, from, to))
        cols = [['n', '样本数', ''], ['min', '最小值', unitText], ['max', '最大值', unitText], ['rms', 'RMS', unitText]]
        note = '选段内原始样本等权统计。点击「全程」恢复整段指标。'
      } else {
        cols = cols.filter(([key]) => rows.some(row => Number.isFinite(row[key]) || (key === 'riseMs' && row.riseEvidence)))
        if (cols.some(([key]) => key === 'riseMs'))
          note += ' 上升指标按给定的有符号变化量归一化，取首次记录达到 10% 与 90% 的样本时刻之差，不是连续轨迹的上升时间。调节时间取进入 ±2% 后不再越界的时刻。'
      }
      $('.op-table').innerHTML = '<table><thead><tr><th scope="col">' +
        (zoomed() ? '算法 · 选段' : '算法 · 全程') + '</th>' +
        cols.map(([,title,u]) => '<th scope="col">' + title + (u ? ' / ' + u : '') + '</th>').join('') +
        '</tr></thead><tbody>' + traces.map((r,i) => '<tr><th scope="row"><i style="border-color:' +
          colors[i] + '"></i>' + escape(r.label) + '</th>' +
          cols.map(([key]) => '<td>' + (key === 'riseMs' ? escape(riseLabel(rows[i])) : fmt(rows[i][key])) + '</td>').join('') + '</tr>').join('') +
          '</tbody></table>'
      $('.op-info').textContent = note + (zoomed() ? '' : traces.map((r,i) =>
        rows[i].riseEvidence ? ' ' + r.label + '：' + riseDetails(rows[i], unit || '1') : ''
      ).join(''))
    }
    function point(time) {
      cursor = time
      const group = $('.op-points')
      if (time == null) {
        group.replaceChildren()
        readout.textContent = '移动或轻点查看各曲线最近的原始采样点，横向拖选放大。'
        return
      }
      const {x, y, scale, suffix, top, bottom} = layout
      const stamp = t => fmt(t * scale, 6) + ' ' + suffix
      let info = '<b>' + stamp(time) + '</b>'
      let shapes = '<path d="M' + x(time) + ' ' + top + 'V' + bottom + '" stroke="#66768a" stroke-dasharray="3 3"/>'
      for (const r of shown()) {
        const a = statsBounds(r)
        let value = '—'
        if (a.start < a.end && time >= r.t[0] && time <= r.t[r.t.length - 1]) {
          let i = clamp(bound(r.t, time), a.start, a.end - 1)
          if (i > a.start && time - r.t[i-1] < r.t[i] - time) i--
          value = fmt(r.y[i]) + ' ' + unitText
          shapes += '<circle cx="' + x(r.t[i]) + '" cy="' + y(r.y[i]) + '" r="4" fill="' + colorsFor(r) + '" stroke="white" stroke-width="1.5"/>'
        }
        info += '<span><i style="border-color:' + colorsFor(r) + '"></i>' + escape(r.label) + ' ' + value + '</span>'
      }
      readout.innerHTML = info
      group.innerHTML = shapes
    }
    const statsBounds = r => ({start:bound(r.t, from), end:bound(r.t, to, true)})
    function draw() {
      const width = canvas.clientWidth, height = canvas.clientHeight
      if (!width || !height) return
      const active = shown()
      const ranges = active.map(r => stats(r, from, to))
      let min = Math.min(...ranges.map(r => r.min)), max = Math.max(...ranges.map(r => r.max))
      if (!Number.isFinite(min)) { min = -1; max = 1 }
      const gap = (max - min || Math.abs(max) || 1) * .08
      min -= gap
      max += gap
      const dy = (max - min) / 4
      const mag = 10 ** Math.floor(Math.log10(dy))
      const tick = [1, 2, 2.5, 5, 10].map(n => n * mag).find(n => n >= dy) || dy
      const labels = []
      for (let i = 0; i < 6; i++) {
        const v = (Math.ceil(min / tick) + i) * tick
        if (v > max) break
        labels.push(v)
      }
      const left = Math.max(42, ...labels.map(v => fmt(v).length * 8 + 14))
      const right = width - 30, top = 12, bottom = height - 32
      const x = t => left + (t - from) / (to - from) * (right - left)
      const y = v => bottom - (v - min) / (max - min) * (bottom - top)
      const [scale, suffix] = to - from < .001 ? [1e6,'µs'] : high < 1 ? [1000,'ms'] : [1,'s']
      layout = {left,right,top,bottom,x,y,scale,suffix}
      let markup = ''
      for (const v of labels) {
        markup += `<path d="M${left} ${y(v)}H${right}" stroke="${v === 0 ? '#a5b5be' : '#dfe7ec'}"/>
          <text x="${left-8}" y="${y(v)+4}" text-anchor="end">${fmt(v)}</text>`
      }
      const n = Math.max(2, Math.min(10, Math.floor((right-left) / 88)))
      for (let i = 0; i <= n; i++) {
        const t = from + (to - from) * i / n
        markup += `<path d="M${x(t)} ${top}V${bottom}" stroke="#e7edf1"/>
          <text x="${x(t)}" y="${bottom+21}" text-anchor="${i === n ? 'end' : 'middle'}">${fmt(t*scale,6)}${i === n ? ' '+suffix : ''}</text>`
      }
      active.forEach((r,k) => {
        const {start,end} = ranges[k]
        if (start === end) return
        if (end - start === 1) {
          markup += `<circle cx="${x(r.t[start])}" cy="${y(r.y[start])}" r="3" fill="${colorsFor(r)}"/>`
          return
        }
        let d = ''
        for (let i = start; i < end; i++) {
          const X = x(r.t[i]).toFixed(2), Y = y(r.y[i]).toFixed(2)
          d += (i === start ? 'M' : 'L') + X + ' ' + Y
        }
        const dash = r === reference ? '5 5' : ['none','9 3','3 3','12 3 2 3'][k]
        markup += `<path d="${d}" stroke="${colorsFor(r)}" fill="none" stroke-width="${r===reference ? 1.6 : 2.2}" stroke-dasharray="${dash}" stroke-linejoin="round"/>`
      })
      svg.innerHTML = markup + '<g class="op-points"></g><rect class="op-band" width="0" y="' + top + '" height="' + (bottom-top) + '" fill="#00776c" opacity=".14"/>'
      button('reset').disabled = !zoomed()
      button('zoom').disabled = ranges.every(s => s.n < 4)
      point(cursor)
    }
    function zoom(a, b) {
      if (a >= b || !traces.some(r => bound(r.t,b,true) - bound(r.t,a) >= 2)) return
      from = a
      to = b
      cursor = null
      draw()
      table()
    }
    function pointer(event) {
      const {left,right} = layout
      const local = event.clientX - canvas.getBoundingClientRect().left
      return from + (to-from) * clamp((local-left)/(right-left),0,1)
    }
    canvas.onpointerdown = event => {
      if (event.button !== 0 || !event.isPrimary) return
      canvas.setPointerCapture(event.pointerId)
      drag = pointer(event)
      point(drag)
    }
    canvas.onpointermove = event => {
      if (!event.isPrimary) return
      const time = pointer(event)
      if (drag !== null) {
        const rect = $('.op-band')
        rect.setAttribute('x', layout.x(Math.min(drag,time)))
        rect.setAttribute('width', Math.abs(layout.x(drag)-layout.x(time)))
      }
      point(time)
    }
    canvas.onpointerup = event => {
      if (drag === null || !event.isPrimary) return
      const t = pointer(event), start = drag
      drag = null
      $('.op-band').setAttribute('width', 0)
      if (Math.abs(layout.x(start)-layout.x(t)) > 9) zoom(Math.min(start,t),Math.max(start,t))
    }
    canvas.onpointercancel = () => { drag = null; draw() }
    canvas.onpointerleave = event => { if (drag === null && event.pointerType === 'mouse') point(null) }
    canvas.onkeydown = e => {
      if (e.key === 'Escape') button('reset').click()
      else if (e.key === '+' || e.key === '=') button('zoom').click()
      else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault()
        const r = traces[0], {start,end} = statsBounds(r)
        if (start >= end) return
        const i = cursor === null ? start : e.key === 'ArrowLeft' ? bound(r.t,cursor)-1 : bound(r.t,cursor,true)
        point(r.t[clamp(i,start,end-1)])
      }
    }
    button('reset').onclick = () => zoom(low,high)
    button('zoom').onclick = () => {
      const span = (to-from) / 2
      const mid = cursor ?? (from+to)/2
      const a = clamp(mid-span/2,from,to-span)
      zoom(a,a+span)
    }
    if (reference) $('input').onchange = e => { visibleRef = e.target.checked; draw() }
    button('csv').onclick = () => {
      const quote = v => '"' + String(v??'').replaceAll('"','""') + '"'
      const rows = ['algorithm,signal,unit,time_s,value,source']
      for (const line of shown()) {
        const {start,end} = statsBounds(line)
        const key = line === reference ? 'reference' : line.id
        const prefix = [key, signal.id,unit].map(quote).join(',')
        const source = quote(line.source)
        for (let i = start; i < end; i++) rows.push([prefix,line.t[i],line.y[i],source].join(','))
      }
      const link = document.createElement('a')
      link.href = URL.createObjectURL(new Blob(['\uFEFF',rows.join('\r\n')],{type:'text/csv;charset=utf-8'}))
      link.download = 'oeal-' + signal.id + (zoomed() ? '-selection' : '') + '.csv'
      link.click()
      setTimeout(() => URL.revokeObjectURL(link.href), 2000)
    }
    const size = new ResizeObserver(draw)
    size.observe(canvas)
    draw()
    table()
    return () => { size.disconnect(); root.remove() }
  }
  window.OEALComparePlot = {mount}
})()
