function exportMatrix(ids) {
  const gates = Object.keys(record.cases[0].gate)
  const rows = [
    [
      'run_index',
      'algorithm',
      'scenario',
      'target_a',
      'dead_time_ns',
      'refinement',
      'initial_angle_deg',
      'initial_speed_rad_s',
      'load_nm',
      'initial_winding_c',
      ...gates,
      'estimated_stator_max_c',
      'peak_copper_rise_k',
      'trace_file',
      'trace_sha256',
    ],
  ]
  for (const i of ids) {
    const r = tracks[i],
      setup = record.setups[r.scenario],
      h = record.cases[i]
    rows.push([
      i,
      r.controller,
      r.scenario,
      r.target_a,
      r.deadtime_ns,
      r.refinement,
      setup.angle_deg,
      setup.initial_rad_s,
      setup.load_nm,
      setup.winding_c,
      ...gates.map((k) => h.gate[k]),
      h.max_c,
      h.max_k,
      r.file,
      r.sha256,
    ])
  }
  downloadRows('OEAL-matrix-' + ids.length + '.csv', rows)
}
function bindSnapshots(pair, frames, pixels, currentScale, pause) {
  function* samples() {
    const pinned = state.probe?.pinned
    const keys = Object.keys(signal).filter((key) => pair.runs.every((r) => r.y[key]))
    yield [
      'lane',
      'algorithm',
      'scenario',
      'target_a',
      'dead_time_ns',
      'refinement',
      'frame',
      'time_s',
      ...(pinned ? ['probe_x_mm', 'probe_y_mm'] : []),
      ...keys.map((key) => signal[key][3]),
      'initial_angle_deg',
      'initial_speed_rad_s',
      'load_nm',
      'initial_winding_c',
      'joint_pass',
      'trace_sha256',
    ]
    for (let k = 0; k < N; k++)
      for (let i = 0; i < 2; i++) {
        const { t, y, clock } = pair.runs[i]
        const s = record.setups[t.scenario]
        yield [
          letter(i),
          t.controller,
          t.scenario,
          t.target_a,
          t.deadtime_ns,
          t.refinement,
          k + 1,
          clock[k],
          ...(pinned ? [state.probe.x * 1000, state.probe.y * 1000] : []),
          ...keys.map((key) => (Number.isFinite(y[key][k]) ? y[key][k] : '')),
          s.angle_deg,
          s.initial_rad_s,
          s.load_nm,
          s.winding_c,
          t.joint_pass,
          t.sha256,
        ]
      }
  }
  function snapshot() {
    pause()
    const k = state.k
    const title = 'SPMSM_001 · 带载运行同步对照'
    let body =
      txt(30, 35, title, 'start', 22, axisColor, 700) +
      txt(1256, 35, 't = ' + stamps(k) + '　帧 ' + (k + 1) + ' / ' + N, 'end', 19, axisColor, 700)
    pair.runs.forEach((r, i) => {
      body += txt(
        30,
        66 + i * 23,
        letter(i) + ' · ' + runLabel(r.t) + '　' + fullLabel(r.t),
        'start',
        15,
        colors[i],
        550,
        940,
      )
      body += txt(
        1256,
        66 + i * 23,
        signal[state.wave][1] + ' = ' + showVal(r.y[state.wave][k], state.wave, 8),
        'end',
        15,
        colors[i],
        650,
      )
    })
    body += txt(
      30,
      113,
      'A 实线　B 虚线　' +
        (state.wave === 'iq' ? '点线为电流给定　' : '') +
        '浅黄色区域为给定脉冲　·　控制周期 50 µs',
      'start',
      14,
    )
    body += '<g transform="translate(12 124)">' + wavePlot(pair.runs, state.wave).plot(k) + '</g>'
    const scale = currentScale()
    const map = surface(pair.runs, state)
    pair.runs.forEach((r, i) => {
      const top = 334 + i * 427
      body += txt(
        28,
        top + 15,
        letter(i) +
          ' · ' +
          runLabel(r.t) +
          '　ωₘ = ' +
          fmt(r.y.speed[k]) +
          ' rad/s　Tₑ = ' +
          fmt(r.y.torque[k]) +
          ' N·m　T_w = ' +
          r.y.winding[k].toFixed(6) +
          ' °C　T_c = ' +
          r.y.housing[k].toFixed(6) +
          ' °C',
        'start',
        16,
        colors[i],
        650,
      )
      for (const [j, type] of ['mag', 'temp', 'map'].entries()) {
        const id = type + i,
          x = 18 + j * 424
        body +=
          '<g transform="translate(' +
          x +
          ' ' +
          (top + 30) +
          ')">' +
          txt(7, 18, $('rName' + id).textContent, 'start', 15, axisColor, 650) +
          txt(402, 18, $('rVal' + id).textContent, 'end', 14)
        body +=
          '<g transform="translate(0 25)">' + (type === 'map' ? map(r, k, i) : spatialAxes(scale[type], id))
        if (type === 'mag') body += bearing(r.y.theta[k], i)
        if (type !== 'map') {
          const canvas = document.createElement('canvas')
          const { f, values } = frames[i],
            hot = type === 'temp'
          pixels(hot ? pair.mesh : f.geometry, hot, 960).render(
            canvas,
            hot ? values : f[state.mag],
            scale[type],
            f.phi,
          )
          body +=
            '<image x="' +
            fieldLeft +
            '" y="' +
            fieldTop +
            '" width="' +
            side +
            '" height="' +
            side +
            '" href="' +
            canvas.toDataURL() +
            '"/>'
          const probe = state.probe
          if (probe?.pinned) {
            const x = fieldLeft + side * (0.5 + probe.x / 0.1),
              y = fieldTop + side * (0.5 - probe.y / 0.1)
            body += dot(x, y, 5, 'none', '#192d40') + dot(x, y, 4, 'none', 'white')
          }
        }
        body += '</g>' + txt(207, 363, $('rFoot' + id).textContent, 'middle', 14) + '</g>'
      }
    })
    body += txt(
      26,
      1203,
      '坐标为定子参考系 · T_FE 源自独立 xFEMM 复算，|δB| ≤ 0.1 mT · P7 定子热场按周期铜耗复算 · 三维磁图圆环为工作点，尾迹为最近 16 步在当前截面的投影',
      'start',
      14,
    )
    body += txt(
      26,
      1229,
      'OEAL #118 · ' +
        publicMotor.commit +
        '　|　Pyleecan SPMSM_001 · 仿真数据　|　环境 25 °C，h = 20 W/(m²·K)',
      'start',
      13,
    )
    if (state.probe?.pinned)
      body += txt(
        26,
        1256,
        '同坐标探针　' +
          Array.from($('rProbe').children)
            .slice(0, -1)
            .map((el) => el.textContent)
            .join('　·　'),
        'start',
        14,
      )
    return new DOMParser().parseFromString(
      svgBox(1296, state.probe?.pinned ? 1282 : 1254, title, body, 'rSnapshot'),
      'image/svg+xml',
    ).documentElement
  }
  const meta = {
    model: 'SPMSM_001',
    revision: publicMotor.commit,
    solver: induction.solver,
    thermal: record.thermal.manifest,
    experiments: pair.runs.map((r) => ({
      trace: r.t.sha256,
      az: induction.runs[r.index].az,
      file: r.t.file,
      gate: r.heat.gate,
      setup: record.setups[r.t.scenario],
    })),
    table: record.table,
    step_s: record.dt,
    limits_t: induction.meshes.map((m) => m.max_error_t),
    coordinates: 'stator · x, y / mm',
    clock: 'controller',
    signals: signal,
    thermal_h_w_m2_k: 20,
    ambient_c: 25,
    get time_s() {
      return state.k * record.dt
    },
    get frame() {
      return state.k + 1
    },
    view: state,
  }
  const name = (format) => {
    const prefix = 'OEAL-linked-' + state.ids.join('-')
    if (format === 'csv') return prefix + '-series'
    return [prefix, frameTag(), state.wave, state.mag, state.temp, state.map].join('-')
  }
  bindExport('rBundle', name, samples, meta, snapshot)
  $('rFields').onclick = () => exportSpace(pair, frames, pause)
}
function frameTag() {
  return 'f' + String(state.k + 1).padStart(3, '0') + '-' + Math.round(state.k * record.dt * 1e6) + 'us'
}
// Use the native centroids and nodes, including cells below screen resolution.
function exportSpace(pair, frames, pause) {
  pause()
  const k = state.k,
    lines = [
      'lane,frame,time_s,trace,kind,index,x_mm,y_mm,bx_t,by_t,b_norm_t,delta_t_cu_k,t_stator_c,id_a,iq_a,theta_m_deg,flux_d_wb,flux_q_wb,flux_0_wb,torque_nm,gap_radial_t,gap_tangential_t',
    ]
  for (let i = 0; i < 2; i++) {
    const r = pair.runs[i],
      prefix = [letter(i), k + 1, r.clock[k], r.t.file]
    const { f } = frames[i],
      { xy, tri } = f.geometry
    for (let j = 0; j < f.mag.length; j++) {
      const a = tri[3 * j] * 2,
        b = tri[3 * j + 1] * 2,
        c = tri[3 * j + 2] * 2
      let x = ((xy[a] + xy[b] + xy[c]) * 1000) / 3,
        y = ((xy[a + 1] + xy[b + 1] + xy[c + 1]) * 1000) / 3
      if (f.rot[j]) [x, y] = [x * f.c - y * f.s, x * f.s + y * f.c]
      lines.push(
        [
          ...prefix,
          'xfemm_element',
          j,
          x,
          y,
          f.bx[j],
          f.by[j],
          f.mag[j],
          '',
          '',
          '',
          '',
          r.y.theta[k],
          '',
          '',
          '',
          '',
          '',
          '',
        ].join(','),
      )
    }
    const coords = pair.mesh.xy
    const rise = temperatures(r, k, pair.heat, false, new Float64Array(coords.length / 2))
    const temp = temperatures(r, k, pair.heat, true, new Float64Array(coords.length / 2))
    for (let j = 0; j < temp.length; j++) {
      lines.push(
        [
          ...prefix,
          'thermal_node',
          j,
          1000 * coords[2 * j],
          1000 * coords[2 * j + 1],
          '',
          '',
          '',
          rise[j] * 1e-6,
          temp[j],
          '',
          '',
          r.y.theta[k],
          '',
          '',
          '',
          '',
          '',
          '',
        ].join(','),
      )
    }
    for (let j = 0; j < 9; j++) {
      lines.push(
        [
          ...prefix,
          'angular_slice',
          j,
          '',
          '',
          '',
          '',
          '',
          '',
          '',
          mapNodes[Math.floor(j / 3)],
          qNodes[j % 3],
          r.y.theta[k],
          ...r.grids[k].subarray(6 * j, 6 * j + 6),
        ].join(','),
      )
    }
    const d = r.y.id[k],
      q = r.y.iq[k]
    lines.push(
      [
        ...prefix,
        'working_point',
        0,
        '',
        '',
        '',
        '',
        '',
        '',
        '',
        d,
        q,
        r.y.theta[k],
        ...Array.from({ length: 6 }, (_, j) => sample(r.grids[k], d, q, j)),
      ].join(','),
    )
  }
  downloadText(
    'OEAL-linked-fields-' + state.ids.join('-') + '-' + frameTag() + '.csv',
    '\uFEFF' + lines.join('\r\n'),
    'text/csv;charset=utf-8',
  )
}
