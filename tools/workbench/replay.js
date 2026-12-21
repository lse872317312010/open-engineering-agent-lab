// One controller clock drives two full simulations and six spatial views.
const replay = (() => {
  /*REPLAY_DATA*/
  /*REPLAY_PLOTS*/
  const presets = {
    strategy: ['算法 · 双指令与边沿返回', 9, 14],
    observer: ['算法 · 边沿与偏置返回', 14, 35],
    tracking: ['算法 · 双指令与跟踪', 9, 12],
    direction: ['工况 · 正转与反转', 14, 30],
    holdout: ['工况 · 正转与中间角', 35, 49],
    sign: ['工况 · 正负给定', 14, 6],
    deadtime: ['工况 · 500 与 0 ns', 14, 15],
    refinement: ['数值 · n1 与 n2', 13, 14],
  }
  const windows = {
    full: ['全程', 0, last, [0, 2, 4, 6, 8, 10, 12, 14.2]],
    start: ['上升沿', 0, 15, [0, 0.15, 0.3, 0.45, 0.6, 0.75]],
    pulse: ['给定脉冲', 5, 45, [0.25, 0.75, 1.25, 1.75, 2.25]],
    release: ['释放段', 40, 72, [2, 2.4, 2.8, 3.2, 3.6]],
    tail: ['恢复段', 45, last, [2.25, 4, 6, 8, 10, 12, 14.2]],
    final: ['末段', 250, last, [12.5, 12.8, 13.1, 13.4, 13.7, 14, 14.2]],
  }
  const limits = () => windows[state.window]
  const state = {
    ids: [9, 14],
    k: 45,
    fps: 12,
    loop: false,
    wave: 'iq',
    map: 'torque',
    mag: 'mag',
    window: 'full',
    temp: 'rise',
    az: 42,
    elev: 29,
    layout: 'all',
  }
  const magneticModes = { mag: ['磁通密度模 |B|', 'T'], bx: ['磁通密度 Bₓ', 'T'], by: ['磁通密度 Bᵧ', 'T'] }
  const thermalModes = { rise: ['铜耗附加温升 ΔT_Cu', 'µK'], absolute: ['估算温度 T', '°C'] }
  const choices = (o) => Object.entries(o).map(([k, v]) => [k, v.join(' / ')])
  let session
  const matrix = { expanded: false, slot: 1, same: false }
  const conditions = (t) => [t.scenario, t.target_a, t.refinement, t.deadtime_ns].join('/')
  const verdict = (ok) => (ok ? '通过' : '未通过')
  function catalogue() {
    const [a, b] = state.ids.map((i) => tracks[i])
    const diff = [
      ['controller', '算法'],
      ['scenario', '初始工况与负载'],
      ['target_a', '给定'],
      ['deadtime_ns', '死区'],
      ['refinement', '积分细化'],
    ]
      .filter(([key]) => a[key] !== b[key])
      .map(([, name]) => name)
    const summary =
      '实验矩阵 · ' +
      available.length +
      ' 组　|　' +
      (diff.length ? '对比项　' + diff.join('、') : '选择了同一条轨迹') +
      '　|　联合判定　A ' +
      verdict(a.joint_pass) +
      '　·　B ' +
      verdict(b.joint_pass)
    return (
      '<details id="rCatalogue" ' +
      (matrix.expanded ? 'open' : '') +
      '><summary>' +
      summary +
      '</summary>' +
      '<div class="r-catalogue"><div class="r-matrix-tools">' +
      select(
        'rSlot',
        '点击表格填入',
        [
          [0, '实验 A'],
          [1, '实验 B'],
        ],
        matrix.slot,
      ) +
      toggle('rSame', '仅显示与 A 同工况的算法', matrix.same) +
      '<span>点选实验保留回放时刻</span><button id="rMatrixCSV">导出矩阵 CSV</button><button id="rCollapse">收起矩阵</button></div>' +
      '<div id="rMatrix"></div><p>各单元格为原实验的脉冲与恢复联合判定，空白项表示未记录该组合。n1 / n2 为开关驻留积分细化级别。中间角为留出工况。</p>' +
      '<div id="rGate"></div></div></details>'
    )
  }
  function matrixContents() {
    const target = $('rMatrix')
    const byCondition = new Map()
    available.forEach((i) => {
      const r = tracks[i],
        key = conditions(r)
      if (matrix.same && key !== conditions(tracks[state.ids[0]])) return
      if (!byCondition.has(key)) byCondition.set(key, { example: r })
      byCondition.get(key)[r.controller] = i
    })
    const entries = Array.from(byCondition.values())
    const compare = (a, b) =>
      Object.keys(setups).indexOf(a.scenario) - Object.keys(setups).indexOf(b.scenario) ||
      b.target_a - a.target_a ||
      a.deadtime_ns - b.deadtime_ns ||
      a.refinement - b.refinement
    entries.sort((a, b) => compare(a.example, b.example))
    const ids = entries
      .flatMap((row) => Object.keys(algorithms).map((key) => row[key]))
      .filter(Number.isInteger)
    $('rMatrixCSV').textContent = '导出 ' + ids.length + ' 组 CSV'
    $('rMatrixCSV').onclick = () => exportMatrix(ids)
    function cell(i) {
      if (i === undefined) return '<span aria-label="此组合无归档">—</span>'
      const r = tracks[i]
      const selected = state.ids.map((id, l) => (id === i ? chip(l) : '')).join('')
      return (
        '<button data-match="' +
        i +
        '" class="' +
        (r.joint_pass ? 'r-ok' : 'r-fail') +
        '" aria-label="' +
        esc(runLabel(r) + '，联合判定' + verdict(r.joint_pass) + '，选择为 ' + letter(matrix.slot)) +
        '" title="' +
        esc(fullLabel(r)) +
        '">' +
        selected +
        verdict(r.joint_pass) +
        '</button>'
      )
    }
    target.innerHTML = table(
      ['初始工况', '给定 i_q* / A', '死区 / ns', '积分级别', ...Object.values(algorithms)],
      entries.map((row) => {
        const t = row.example
        return [
          setups[t.scenario],
          t.target_a.toFixed(2),
          t.deadtime_ns,
          'n' + t.refinement,
          ...Object.keys(algorithms).map((key) => cell(row[key])),
        ]
      }),
    )
    const recovery = (x) => (x == null ? '未稳定' : fmt(1000 * x))
    $('rGate').innerHTML =
      table(
        [
          '实验',
          '脉冲尾段均值 i_q / A',
          '脉冲判定',
          '恢复时间 / ms',
          '恢复判定',
          '开关沿恢复 / ms',
          '相电流峰值 / A',
          '峰值复核',
        ],
        state.ids.map((id, i) => {
          const g = record.cases[id].gate
          return [
            chip(i),
            fmt(g.tail_q_a),
            verdict(g.pulse_pass),
            recovery(g.recovery_s),
            verdict(g.recovery_pass),
            recovery(g.edge_recovery_s),
            fmt(g.peak_phase_a),
            verdict(g.phase_review_pass),
          ]
        }),
      ) +
      '<p>归档判据采用给定脉冲末 1/4 段的均值，允许相对偏差 10%。撤回给定后，dq 电流幅值需在 2 ms 内进入并保持在 0.05 A 以内。未稳定表示截至原实验终点仍未满足持续入带条件。开关沿恢复和 0.95 A 相电流峰值单独复核。</p>'
    target.onclick = (e) => {
      const button = e.target.closest('[data-match]')
      if (!button) return
      state.ids[matrix.slot] = +button.dataset.match
      open()
    }
  }
  function bindMatrix() {
    const details = $('rCatalogue')
    if (matrix.expanded) matrixContents()
    details.ontoggle = () => {
      matrix.expanded = details.open
      if (details.open) matrixContents()
    }
    $('rCollapse').onclick = () => {
      details.open = false
    }
    $('rSlot').onchange = (e) => {
      matrix.slot = +e.target.value
      matrixContents()
    }
    $('rSame').onchange = (e) => {
      matrix.same = e.target.checked
      matrixContents()
    }
  }
  function options() {
    const preset = Object.keys(presets).find((p) => presets[p].slice(1).join() === state.ids.join())
    const choices = available.map((i) => [i, runLabel(tracks[i])])
    const list = Object.entries(presets)
      .filter(([, v]) => v.slice(1).every((i) => available.includes(i)))
      .map(([k, v]) => [k, v[0]])
    return (
      '<div class="r-setup"><div class="r-presets"><b>SPMSM_001</b>' +
      select('rPreset', '对比方案', [['custom', '自选轨迹'], ...list], preset || 'custom') +
      '</div>' +
      state.ids
        .map(
          (id, i) =>
            '<div class="r-pick">' +
            chip(i) +
            select('rRun' + i, '实验 ' + letter(i), choices, id) +
            '<small>' +
            fullLabel(tracks[id]) +
            '</small></div>',
        )
        .join('') +
      '<button id="rSwap" title="交换实验 A 与 B" aria-label="交换实验 A 与 B">A ⇄ B</button></div>' +
      catalogue()
    )
  }
  const icon = (path) =>
    '<svg width="16" height="16" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.8" aria-hidden="true"><path d="' +
    path +
    '"/></svg>'
  const pauseIcon = icon('M6 3V15 M12 3V15'),
    playIcon = icon('M4 2L15 9L4 16Z')
  function transport() {
    return (
      '<div class="r-clock" role="group" aria-label="联动回放时间控制">' +
      '<button id="rPrev" aria-label="上一帧" title="上一帧（←）">' +
      icon('M4 3V15 M14 3L6 9L14 15Z') +
      '</button>' +
      '<button id="rPlay" title="播放或暂停（空格）">' +
      playIcon +
      '播放</button>' +
      '<button id="rNext" aria-label="下一帧" title="下一帧（→）">' +
      icon('M14 3V15 M4 3L12 9L4 15Z') +
      '</button>' +
      '<output id="rStamp"></output><input id="rTime" type="range" min="0" max="' +
      last +
      '" step="1" value="' +
      state.k +
      '" aria-label="仿真时间，每帧 50 微秒">' +
      '<output id="rFrame"></output>' +
      select(
        'rRate',
        '帧率',
        [2, 5, 12, 24, 30].map((i) => [i, i + ' 帧/s']),
        state.fps,
      ) +
      toggle('rLoop', '循环', state.loop) +
      '<button id="rFit" title="在当前窗口内同时显示波形与六幅图（Esc 退出）" aria-pressed="false">同屏</button></div>'
    )
  }
  function panel(type, i) {
    const map = type === 'map',
      id = type + i
    return (
      '<section class="r-panel r-' +
      type +
      '" data-lane="' +
      i +
      '" data-view="' +
      type +
      '">' +
      '<div class="r-title">' +
      chip(i) +
      '<b id="rName' +
      id +
      '"></b><output id="rVal' +
      id +
      '"></output></div>' +
      '<div class="r-art">' +
      svgBox(
        width,
        height,
        '实验 ' + letter(i) + ' ' + { map: '三维磁图', mag: '二维磁场', temp: '温度云图' }[type],
        '<g id="rBody' + id + '"></g>',
        'rPlot' + id,
      ) +
      (map
        ? ''
        : '<canvas aria-hidden="true" id="rImage' +
          id +
          '" style="left:' +
          (fieldLeft / width) * 100 +
          '%;top:' +
          (fieldTop / height) * 100 +
          '%;width:' +
          (side / width) * 100 +
          '%;height:' +
          (side / height) * 100 +
          '%"></canvas><i class="r-cross" hidden></i>') +
      '</div><div class="r-foot" id="rFoot' +
      id +
      '"></div></section>'
    )
  }
  function workspace() {
    return (
      '<div class="r-work" id="rWork" data-view="' +
      state.layout +
      '">' +
      transport() +
      '<div class="r-wavesection"><div class="r-choices">' +
      select('rSignal', '时域波形', valuesOf(signal), state.wave) +
      '<div id="rLegend"></div><div class="r-marks"><button data-k="0">起点</button><button data-k="5">给定</button><button data-k="45">释放</button><button data-k="' +
      last +
      '">终点</button><button id="rDifference">最大差异</button></div></div>' +
      '<div id="rWave"></div></div>' +
      '<div class="r-config">' +
      select('rMag', '二维磁场', choices(magneticModes), state.mag) +
      select('rTemp', '温度云图', choices(thermalModes), state.temp) +
      select('rMap', '三维磁图', valuesOf(mapSignals), state.map) +
      select(
        'rLayout',
        '视图',
        [
          ['all', '全部联动'],
          ['mag', '放大磁场'],
          ['temp', '放大温度'],
          ['map', '放大磁图'],
        ],
        state.layout,
      ) +
      select(
        'rWindow',
        '区间',
        Object.entries(windows).map(([id, a]) => [id, a[0]]),
        state.window,
      ) +
      '<button id="rReset">复位视角</button></div>' +
      '<div id="rProbe"></div>' +
      '<div class="r-grid">' +
      [0, 1]
        .map(
          (i) =>
            '<div class="r-strip r-strip' +
            i +
            '" id="rStrip' +
            i +
            '"></div>' +
            panel('mag', i) +
            panel('temp', i) +
            panel('map', i),
        )
        .join('') +
      '</div><div id="rHelp"><span>定子坐标 · A/B 共用全程量程 · 空白处无网格解</span><span>温度为 P7 热模型复算</span><span>磁图可拖动 · 圆环为工作点，尾迹为最近 16 步投影</span></div>' +
      '<div class="r-tools" id="rBundle"><b>导出联动帧与整段波形</b>' +
      buttons('rBundle') +
      '<button id="rFields">场值 CSV</button><a id="rLink">当前帧链接 ↗</a><a id="rOverlay">时域叠加 ↗</a></div>' +
      '<div id="rDetails"></div></div>'
    )
  }
  function close() {
    if (!session) return
    document.body.classList.remove('r-fitting')
    session.abort.abort()
    cancelAnimationFrame(session.raf)
    session = null
  }
  function scales(pair) {
    const max = Math.max(...pair.runs.map((r) => Math.max(...r.y.maxB)))
    const ceiling = Math.ceil((max + 0.00011) * 10) / 10
    const field =
      state.mag === 'mag'
        ? lutScale(0, ceiling, positiveColors, 'T')
        : lutScale(-ceiling, ceiling, signedColors, 'T')
    const lo = Math.min(...pair.runs.map((r) => r.heat.min_c)),
      hi = Math.max(...pair.runs.map((r) => r.heat.max_c))
    const peak = Math.max(...pair.runs.map((r) => r.heat.max_k * 1e6))
    const temp =
      state.temp === 'rise'
        ? lutScale(0, Math.ceil(peak * 10) / 10, thermalColors, 'µK')
        : lutScale(lo, hi, thermalColors, '°C')
    return { mag: field, temp }
  }
  function showVal(v, key, n = 6, difference = false) {
    const temperature = signal[key][2] === '°C'
    const unit = temperature && difference ? 'K' : signal[key][2]
    return Number.isFinite(v)
      ? (temperature && !difference ? v.toFixed(key === 'housing' ? 10 : 8) : fmt(v, n)) + ' ' + unit
      : '—'
  }
  function legend(runs) {
    const key = state.wave
    const same = runs[0].t.target_a === runs[1].t.target_a
    return (
      runs
        .map(
          (r, i) =>
            '<span style="color:' +
            colors[i] +
            '"><i></i>' +
            letter(i) +
            ' ' +
            showVal(r.y[key][state.k], key, 8) +
            '</span>',
        )
        .join('') +
      (key === 'iq' ? '<span><i></i>' + (same ? '共用给定' : '同色给定') + '</span>' : '') +
      '<span>差值 B − A　' +
      showVal(runs[1].y[key][state.k] - runs[0].y[key][state.k], key, 5, true) +
      '</span>'
    )
  }
  function readings(r, k, i) {
    const speed = r.y.speed[k],
      turn = r.crossing
    const label = (speed === 0 ? '静止' : speed > 0 ? '正转' : '反转') + '　ωₘ = ' + fmt(speed) + ' rad/s'
    const link =
      turn > 0
        ? '<button class="r-turn" data-turn="' +
          i +
          '" title="查看转速变号区间 ' +
          stamps(turn - 1) +
          ' 至 ' +
          stamps(turn) +
          '">' +
          label +
          ' · 过零 ↗</button>'
        : '<span>' + label + '</span>'
    return (
      '<b>' +
      runLabel(r.t) +
      '</b>' +
      link +
      '<span>Tₑ = ' +
      fmt(r.y.torque[k]) +
      ' N·m</span>' +
      '<span>T_w = ' +
      r.y.winding[k].toFixed(6) +
      ' °C</span><span>T_c = ' +
      r.y.housing[k].toFixed(6) +
      ' °C</span>'
    )
  }
  function initialize(pair, active) {
    const { runs, mesh, heat, meshes, buffers } = pair
    const cache = pair.rasters
    const pixels = (geo, linear, size = state.layout === 'all' ? 400 : 720) => {
      const key = (linear ? 'T' : meshes.findIndex((m) => m.geometry === geo)) + '-' + size
      if (!cache.has(key)) cache.set(key, raster(geo, size, linear))
      return cache.get(key)
    }
    const frames = []
    const probe = probeTools(pair, frames, () => {
      axes()
      render(state.k)
    })
    let cursor, drawMap, scale
    function resizeWave() {
      if (session !== active || !$('rWave')) return
      const w = Math.max(270, $('rWave').clientWidth)
      const fit = $('rWork').classList.contains('r-fit') && innerWidth >= 1000
      const h = fit ? Math.round(clamp(innerHeight * 0.175, 143, 192)) : w < 695 ? 214 : 195
      cursor = wavePlot(runs, state.wave, w, h)
      $('rWave').innerHTML = svgBox(
        w,
        h,
        caption(state.wave) + ' 随时间变化',
        cursor.plot(state.k),
        'rWavePlot',
      )
    }
    function axes() {
      const [, from, to] = limits()
      $('rTime').min = from
      $('rTime').max = to
      const key = state.wave
      let peak = -1,
        at = from
      for (let k = from; k <= to; k++) {
        const d = Math.abs(runs[1].y[key][k] - runs[0].y[key][k])
        if (d > peak) {
          peak = d
          at = k
        }
      }
      $('rDifference').disabled = peak <= 0
      $('rDifference').title = '区间内最大 |B − A| = ' + showVal(peak, key, 6, true) + '　t = ' + stamps(at)
      $('rDifference').onclick = () => seek(at)
      scale = scales(pair)
      const art = $('rWork').querySelector('.r-art')
      const compact =
        $('rWork').classList.contains('r-fit') &&
        state.layout === 'all' &&
        art.clientWidth < 345 &&
        art.parentElement.clientWidth > art.clientWidth * 1.26
      const margin = compact ? 52 : 0
      for (const graph of $('rWork').querySelectorAll('.r-art svg.lab-viz')) {
        graph.setAttribute('viewBox', [-margin, 0, width + 2 * margin, height].join(' '))
        graph.setAttribute('width', width + 2 * margin)
        graph.style.width = ((width + 2 * margin) / width) * 100 + '%'
        graph.style.marginLeft = (-margin / width) * 100 + '%'
      }
      for (const [type, dict, key] of [
        ['mag', magneticModes, state.mag],
        ['temp', thermalModes, state.temp],
      ]) {
        for (let i = 0; i < 2; i++) {
          const id = type + i
          $('rBody' + id).innerHTML =
            spatialAxes(scale[type], id, compact) + (type === 'mag' ? '<g id="rShaft' + i + '"></g>' : '')
          $('rName' + id).textContent = dict[key].join(' / ')
        }
      }
      drawMap = surface(runs, state, compact)
      for (let i = 0; i < 2; i++) $('rNamemap' + i).textContent = '三维磁图'
      resizeWave()
    }
    function updateLink() {
      const at = state.probe
      $('rLink').href =
        '#analysis/replay/' +
        [
          ...state.ids,
          state.k,
          state.wave,
          state.mag,
          state.temp,
          state.map,
          state.layout,
          state.az,
          state.elev,
          state.window,
        ].join('-') +
        (at?.pinned ? '~' + at.x + ',' + at.y : '')
    }
    function maps() {
      updateLink()
      runs.forEach((r, i) => {
        const k = state.k
        $('rBodymap' + i).innerHTML = drawMap(r, k, i)
        $('rValmap' + i).textContent = signal[state.map][1] + ' = ' + showVal(r.y[state.map][k], state.map)
        $('rFootmap' + i).textContent = 'i_d = ' + fmt(r.y.id[k], 5) + ' A　i_q = ' + fmt(r.y.iq[k], 5) + ' A'
      })
    }
    function render(tick) {
      if (session !== active || !$('rWork')) return
      const [, from, to] = limits()
      const k = (state.k = clamp(Math.round(tick), from, to))
      $('rTime').value = k
      $('rTime').setAttribute('aria-valuetext', stamps(k) + '，第 ' + (k + 1) + ' 帧')
      $('rStamp').textContent = 't = ' + stamps(k)
      $('rFrame').textContent = k + 1 + ' / ' + N + ' 帧'
      $('rPrev').disabled = k === from
      $('rNext').disabled = k === to
      $('rLegend').innerHTML = legend(runs)
      const code = state.wave === 'theta' ? 'rotor_angle_rad' : signal[state.wave][3]
      const field = tracks[state.ids[0]].head.includes(code) ? code : 'iq_a'
      $('rOverlay').href = '#analysis/overlay/linked-' + state.ids.join('-') + '-' + field
      $('rOverlay').textContent = field === 'iq_a' ? '叠加两组 i_q ↗' : '叠加所选轨迹 ↗'
      $('rWork').dataset.frame = k
      cursor.update(k)
      for (let i = 0; i < 2; i++) {
        const r = runs[i],
          v = r.y
        const f = flux(r, k, meshes, buffers[i])
        const values = temperatures(r, k, heat, state.temp === 'absolute', buffers[i].heat)
        frames[i] = { f, values }
        $('rShaft' + i).innerHTML = bearing(v.theta[k], i)
        pixels(f.geometry, false).render($('rImagemag' + i), f[state.mag], scale.mag, f.phi)
        pixels(mesh, true).render($('rImagetemp' + i), values, scale.temp)
        $('rStrip' + i).innerHTML = chip(i) + readings(r, k, i)
        $('rValmag' + i).textContent = '|B|max = ' + fmt(f.peak, 6) + ' T'
        $('rValtemp' + i).textContent =
          state.temp === 'rise'
            ? '峰值 ' + showVal(v.rise[k], 'rise')
            : '峰值 ' + v.maxT[k].toFixed(6) + ' °C'
        $('rFootmag' + i).textContent =
          'θₘ = ' + v.theta[k].toFixed(3) + '°　T_FE = ' + fmt(v.nativeTorque[k]) + ' N·m'
        $('rFoottemp' + i).textContent =
          'E_Cu = ' + fmt(v.energy[k]) + ' mJ　P_Cu = ' + showVal(v.power[k], 'power', 5)
      }
      maps()
      if (state.probe || !$('rProbe').firstChild) probe()
      for (const element of $('rWork').querySelectorAll('.r-panel,#rWavePlot')) element.dataset.frame = k
    }
    function pause() {
      active.playing = false
      cancelAnimationFrame(active.raf)
      if (session !== active || !$('rPlay')) return
      $('rPlay').innerHTML = playIcon + (state.k === limits()[2] ? '重播' : '播放')
      $('rPlay').setAttribute('aria-pressed', 'false')
    }
    function seek(k) {
      render(k)
      pause()
    }
    function playback() {
      if (active.playing) {
        pause()
        return
      }
      if (state.k === limits()[2]) render(limits()[1])
      active.playing = true
      $('rPlay').innerHTML = pauseIcon + '暂停'
      $('rPlay').setAttribute('aria-pressed', 'true')
      let due = performance.now() + 1000 / state.fps
      function advance(now) {
        if (session !== active || !$('rWork') || !active.playing) return
        if (now >= due) {
          const [, from, to] = limits()
          render(state.k === to ? from : state.k + 1)
          if (state.k === to && !state.loop) {
            pause()
            return
          }
          due = Math.max(due + 1000 / state.fps, now)
        }
        active.raf = requestAnimationFrame(advance)
      }
      active.raf = requestAnimationFrame(advance)
    }
    $('rPrev').onclick = () => seek(state.k - 1)
    $('rNext').onclick = () => seek(state.k + 1)
    $('rTime').onpointerdown = pause
    $('rTime').oninput = (e) => seek(+e.target.value)
    $('rPlay').onclick = playback
    $('rLoop').onchange = (e) => (state.loop = e.target.checked)
    $('rRate').onchange = (e) => (state.fps = +e.target.value)
    function fit(yes) {
      document.body.classList.toggle('r-fitting', yes)
      $('rWork').classList.toggle('r-fit', yes)
      $('rFit').textContent = yes ? '退出' : '同屏'
      $('rFit').setAttribute('aria-pressed', String(yes))
      $('rWork').scrollTop = 0
      axes()
      render(state.k)
    }
    $('rFit').onclick = () => fit(!$('rWork').classList.contains('r-fit'))
    $('rWork')
      .querySelectorAll('[data-k]')
      .forEach(
        (b) =>
          (b.onclick = () => {
            const k = +b.dataset.k
            if (k < limits()[1] || k > limits()[2]) {
              state.window = 'full'
              $('rWindow').value = 'full'
              axes()
            }
            seek(k)
          }),
      )
    $('rWindow').onchange = (e) => {
      state.window = e.target.value
      axes()
      seek(limits()[1])
    }
    const strips = $('rWork').querySelector('.r-grid')
    strips.addEventListener('pointerdown', (ev) => {
      if (ev.target.closest('[data-turn]')) pause()
    })
    strips.addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-turn]')
      if (!b) return
      state.wave = $('rSignal').value = 'speed'
      state.window = $('rWindow').value = 'final'
      axes()
      seek(runs[+b.dataset.turn].crossing)
    })
    const opts = { signal: active.abort.signal }
    window.addEventListener(
      'resize',
      () => {
        axes()
        render(state.k)
      },
      opts,
    )
    document.addEventListener(
      'visibilitychange',
      () => {
        if (document.hidden) pause()
      },
      opts,
    )
    window.addEventListener('pagehide', pause, opts)
    document.addEventListener(
      'keydown',
      (e) => {
        if (session !== active || !$('rWork') || e.altKey || e.ctrlKey || e.metaKey || $('guideDialog').open)
          return
        if (e.key === 'Escape') {
          fit(false)
          return
        }
        if (e.key === ' ' && e.target.id === 'rTime') {
          e.preventDefault()
          if (!e.repeat) playback()
          return
        }
        if (e.target.closest('select,input,textarea,[contenteditable]')) return
        const actions = {
          ArrowLeft: () => seek(state.k - 1),
          ArrowRight: () => seek(state.k + 1),
          Home: () => seek(limits()[1]),
          End: () => seek(limits()[2]),
        }
        if (!e.target.closest('button,a')) actions[' '] = playback
        if (actions[e.key]) {
          e.preventDefault()
          actions[e.key]()
        }
      },
      opts,
    )
    $('rWave').onpointerdown = (e) => {
      if (e.button !== 0) return
      $('rWave').setPointerCapture(e.pointerId)
      dragWave(e)
    }
    function dragWave(e) {
      const point = localPoint($('rWavePlot'), e)
      seek(cursor.tick(point.x))
    }
    $('rWave').onpointermove = (e) => {
      if ($('rWave').hasPointerCapture(e.pointerId)) dragWave(e)
    }
    for (let i = 0; i < 2; i++) {
      const elem = $('rPlotmap' + i)
      let start
      elem.onpointerdown = (e) => {
        if (e.button !== 0) return
        start = { x: e.clientX, y: e.clientY, a: state.az, b: state.elev }
        elem.setPointerCapture(e.pointerId)
      }
      elem.onpointermove = (e) => {
        if (!elem.hasPointerCapture(e.pointerId)) return
        state.az = clamp(start.a + (e.clientX - start.x) * 0.25, 21, 69)
        state.elev = clamp(start.b - (e.clientY - start.y) * 0.2, 18, 42)
        maps()
      }
    }
    $('rReset').onclick = () => {
      state.az = 42
      state.elev = 29
      maps()
    }
    for (const [id, key] of [
      ['rSignal', 'wave'],
      ['rMap', 'map'],
      ['rMag', 'mag'],
      ['rTemp', 'temp'],
      ['rLayout', 'layout'],
    ]) {
      $(id).onchange = (e) => {
        state[key] = e.target.value
        $('rWork').dataset.view = state.layout
        axes()
        render(state.k)
      }
    }
    axes()
    render(state.k)
    pause()
    details(pair)
    bindSnapshots(pair, frames, pixels, () => scale, pause)
  }
  function details(pair) {
    $('rDetails').innerHTML =
      '<details><summary>数据来源与计算边界 · ' +
      available.length +
      ' 组仿真 · 285 个控制采样点 · 50 µs / 帧</summary>' +
      '<p>按空格播放或暂停，用 ← / → 逐帧移动，Home / End 跳至首尾。拖动波形或时间轴会暂停播放。目标帧率表示每秒显示的样点数，计算缓慢时逐帧顺延。</p>' +
      '<p>控制记录与三维磁图来自 ' +
      sourceLink('spmsm-001') +
      '。0 至 14.20 ms 为共同控制采样区间。给定脉冲区间为 [0.25, 2.25) ms。n1 / n2 表示开关驻留积分细分级别，死区以 ns 计。图中给出机械角，正向为逆时针。</p>' +
      '<p>三维截面用原 819 点磁图在机械角方向作 90° 周期三次样条，在电流方向作双线性插值。黑点为 3 × 3 截面节点，彩色圆环为当前工作点，尾迹为最近 16 步电流在当前角度截面的投影。色彩与高度均表示纵轴量。表内转矩 Tₑ 与独立复算转矩 T_FE 分开显示。</p>' +
      '<p>二维磁场按各帧转角和三相电流独立运行 xFEMM。转子网格与矢量一起转到定子坐标，滑动气隙内环角为 θₘ + 22.5°。由节点磁矢势计算单元磁通密度，峰值取压缩前原解。离线重建的矢量误差 ≤ 0.1 mT。</p>' +
      '<p>转矩差、径向场差、切向场差均为同一实验、同一时刻的独立 xFEMM 积分或滑动气隙输出减去磁图插值。两者取自未压缩的求解器和磁图标量。这三条差值反映查表近似，两组波形的差值另按 B 减 A 显示。</p>' +
      '<p>原始 T_w、T_c 分别为两节点模型的绕组和机壳温度。定子云图使用 ' +
      sourceLink('p7-simulation-evidence') +
      ' 的 14,566 节点全阶热模型复算，未反馈到控制回路。逐开关区间累积铜耗，按 24 个绕组区体积均匀分配。P_Cu 取前一控制周期均值，首帧无该值。ΔT_Cu 只表示铜耗附加温升。估算温度另计初始绕组与铁芯的热扩散，铁芯及环境假设 25 °C，界面按节点热容量加权，对流系数为 20 W/(m²·K)。合成材料参数，不代表实测。</p>' +
      pair.runs
        .map(
          (r, i) =>
            '<p>' +
            chip(i) +
            ' ' +
            esc(r.t.file) +
            ' · 轨迹 SHA-256 <code>' +
            r.t.sha256 +
            '</code> · 磁场序列 SHA-256 <code>' +
            induction.runs[r.index].az +
            '</code></p>',
        )
        .join('') +
      '</details>' +
      motorCredits()
  }
  /*REPLAY_EXPORT*/
  function open(target) {
    const previous = session?.pair
    close()
    const [address, coordinates] = (target || '').split('~')
    const parts =
      /^(\d+)-(\d+)-(\d+)(?:-([a-zA-Z]+)(?:-(mag|bx|by)-(rise|absolute)-([a-z]+)-(all|temp|mag|map)-([\d.]+)-([\d.]+)(?:-([a-z]+))?)?)?$/.exec(
        address,
      )
    if (Object.hasOwn(presets, target)) state.ids = presets[target].slice(1)
    if (parts) {
      state.ids = [+parts[1], +parts[2]]
      state.k = clamp(+parts[3], 0, last)
      state.window = Object.hasOwn(windows, parts[11]) ? parts[11] : 'full'
      if (parts[5]) {
        // Preserve both coordinates in metres, including points close to a cell edge.
        const xy = coordinates?.split(',').map((s) => (s ? Number(s) : NaN))
        state.probe =
          xy?.length === 2 && xy.every((x) => Math.abs(x) <= 0.05)
            ? { x: xy[0], y: xy[1], pinned: true }
            : null
      }
      if (Object.hasOwn(signal, parts[4])) state.wave = parts[4]
      if (Object.hasOwn(mapSignals, parts[7]) && Number.isFinite(+parts[9]) && Number.isFinite(+parts[10])) {
        Object.assign(state, {
          mag: parts[5],
          temp: parts[6],
          map: parts[7],
          layout: parts[8],
          az: clamp(+parts[9], 21, 69),
          elev: clamp(+parts[10], 18, 42),
        })
      }
    }
    $('lab').classList.add('r-lab')
    if (!state.ids.every((v) => available.includes(v))) {
      $('labOptions').innerHTML = '<a href="#analysis/replay/strategy">打开可用的实验</a>'
      notifyError(Error('所选轨迹未包含逐帧场解，请选择已计算的带载工况。'))
      return
    }
    const active = (session = { abort: new AbortController(), playing: false })
    if (!state.probe?.pinned) state.probe = null
    $('labOptions').innerHTML = options()
    bindMatrix()
    $('rPreset').onchange = (e) => {
      if (presets[e.target.value]) open(e.target.value)
    }
    $('rSwap').onclick = () => {
      state.ids.reverse()
      open()
    }
    for (let i = 0; i < 2; i++)
      $('rRun' + i).onchange = (e) => {
        state.ids[i] = Number(e.target.value)
        open()
      }
    const ids = state.ids.slice()
    redraw(async (live) => {
      const pair = await loadPair(ids, previous)
      if (!live() || session !== active) return
      active.pair = pair
      $('labOutput').innerHTML = workspace()
      initialize(pair, active)
    })
  }
  function overlayRows(target) {
    const match = /^linked-(\d+)-(\d+)-([a-z_]+)$/.exec(target || '')
    if (!match) return
    const ids = [+match[1], +match[2]],
      field = match[3]
    if (ids.every((i) => available.includes(i) && tracks[i].head.includes(field)) && field !== 'time_s') {
      return ids.map((i) => ['spmsm-motion', tracks[i].file, field])
    }
  }
  function fromRows(rows) {
    if (rows.length < 2 || !rows.slice(0, 2).every((row) => row[0] === 'spmsm-motion')) return ''
    const ids = rows.slice(0, 2).map((row) => tracks.findIndex((t) => t.file === row[1]))
    if (!ids.every((i) => available.includes(i))) return ''
    const key =
      rows[0][2] === 'rotor_angle_rad'
        ? 'theta'
        : Object.keys(signal).find((s) => signal[s][3] === rows[0][2]) || 'iq'
    return (
      '<a class="button" href="#analysis/replay/' +
      ids.join('-') +
      '-' +
      state.k +
      '-' +
      key +
      '">A / B 联动回放 ↗</a>'
    )
  }
  return { open, close, overlayRows, fromRows }
})()
