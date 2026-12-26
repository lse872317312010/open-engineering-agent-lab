/* Comparison of archived simulations. Call init({ctl, publicMotor, readSignal})
 * once the time-view archive is ready. load(caseId, controllerIds, field) keeps
 * each native clock in seconds, including nonuniform locked-rotor field samples.
 * summarize(t, y, ref?) accepts arrays. Times are sample crossings in ms.
 */
;(() => {
  const algorithms = {
    pi: '解耦 PI',
    hu_dual: 'Hu 双指令',
    hu_tracking: '双字回算',
    hu_return_edge: '撤回沿归零',
    hu_bias_return: '偏置归零',
  }
  const signals = {
    iq_a: ['Iq', 'A'],
    id_a: ['Id', 'A'],
    torque_nm: ['转矩', 'N·m'],
    speed_rad_s: ['机械角速度', 'rad/s'],
    rotor_angle_rad: ['机械角', 'rad'],
    bus_v: ['母线电压', 'V'],
    flux_d_wb: ['d 轴磁链', 'Wb'],
    flux_q_wb: ['q 轴磁链', 'Wb'],
    gap_radial_t: ['径向磁密', 'T'],
    gap_tangent_t: ['切向磁密', 'T'],
  }
  // SPMSM_001 initial states from the frozen motion manifest (#118).
  const motion = {
    forward: ['正转', 7.5, 6, 0.020, 25],
    reverse: ['反转', 52.3, -9, -0.030, 65],
    midangle: ['中间角留出', 31.25, 11.5, 0.025, 45],
  }

  function summarize(t, y, ref = null) {
    const n = t.length
    if (!n || y.length !== n || (ref && ref.length !== n)) throw Error('波形与时钟长度不一致')
    let peakAbs = 0, power = 0, error = 0, edge = -1, changes = 0
    for (let i = 0; i < n; ++i) {
      if (!Number.isFinite(t[i]) || !Number.isFinite(y[i]) || (ref && !Number.isFinite(ref[i])) ||
          (i > 0 && t[i] <= t[i - 1])) throw Error('时标或信号无效，无法比较')
      peakAbs = Math.max(peakAbs, Math.abs(y[i]))
      power += y[i] ** 2
      if (ref) {
        error += (y[i] - ref[i]) ** 2
        if (i && ref[i] !== ref[i - 1]) {
          edge = i
          changes++
        }
      }
    }
    const result = {
      peakAbs, rms: Math.sqrt(power / n), rmse: ref ? Math.sqrt(error / n) : null,
      riseMs: null, settleMs: null, overshootPct: null,
    }
    // A pulse has two edges. Reporting one step time for it would be ambiguous.
    if (changes !== 1 || edge + 1 >= n) return result
    const amplitude = ref[edge] - ref[0]
    let first10 = -1, first90 = -1, lastOutside = edge - 1, peak = 1
    for (let i = edge; i < n; i++) {
      const v = (y[i] - ref[0]) / amplitude
      if (first10 < 0 && v >= 0.1) first10 = i
      if (first90 < 0 && v >= 0.9) first90 = i
      if (v < 0.98 || v > 1.02) lastOutside = i
      peak = Math.max(peak, v)
    }
    if (first90 >= 0) result.riseMs = 1000 * (t[first90] - t[first10])
    if (lastOutside + 1 < n) result.settleMs = 1000 * (t[lastOutside + 1] - t[edge])
    result.overshootPct = (peak - 1) * 100
    return result
  }

  function describe(r) {
    if (r.electrical_hz != null) {
      const hz = r.electrical_hz, scale = r.inductance_scale
      const f = Number(hz.toFixed(3))
      return {
        kind: 'step', id: 'step-' + f + '-' + scale, hz, scale, target: 0.25,
        label: '阶跃 · ' + f + ' Hz · ' + (scale === 1 ? '标称电感' : 'L × ' + scale),
        params: [['电机', '合成 SPMSM'], ['母线', '48 V'], ['电频', f + ' Hz'],
          ['实际电感', scale + ' L₀'], ['Iq 给定', '0 → 0.25 A'], ['控制周期', '50 μs']],
      }
    }
    const target = r.target_a, refinement = r.refinement
    const amp = (target > 0 ? '+' : '') + target.toFixed(2) + ' A'
    const suffix = [amp, 'n' + refinement]
    const common = [['电机', 'SPMSM_001'], ['Iq 目标', amp], ['积分细化', 'n' + refinement]]
    if (r.kind === 'locked') {
      return {
        kind: r.kind, target, refinement, angle: r.angle,
        id: ['locked', r.angle, target, refinement].join('-'),
        label: ['锁轴 ' + r.angle + '°', ...suffix].join(' · '),
        params: [...common, ['机械角', r.angle + '°'], ['转速', '0 rpm'], ['采样', '场积分时刻']],
      }
    }
    const scenario = r.scenario, deadtime = r.deadtime_ns
    const [name, angle, speed, load, temperature] = motion[scenario]
    return {
      kind: r.kind, scenario, angle, speed, temperature, deadtime, target, refinement,
      id: ['motion', scenario, deadtime, target, refinement].join('-'),
      label: [name, deadtime + ' ns', ...suffix].join(' · '),
      params: [...common, ['初始角', angle + '°'], ['初始角速度', speed + ' rad/s'],
        ['负载', load.toFixed(3) + ' N·m'], ['初温', temperature + ' °C'], ['死区', deadtime + ' ns']],
    }
  }

  function init({ctl, publicMotor, readSignal}) {
    const entries = new Map()
    for (const r of [...ctl.steps, ...publicMotor.traces]) {
      if (r.kind === 'edge' || !Object.hasOwn(algorithms, r.controller)) continue
      const c = describe(r)
      if (!entries.has(c.id)) entries.set(c.id, {...c, files: {}, sources: {}, heads: []})
      const entry = entries.get(c.id)
      if (entry.files[r.controller]) throw Error('重复工况 ' + r.file)
      entry.files[r.controller] = r.file
      entry.sources[r.controller] = { group: r.group, passed: r.joint_pass, sha256: r.sha256 }
      entry.heads.push(r.head || ['time_s', 'id_a', 'iq_a', 'iq_reference_a'])
    }
    const cases = [...entries.values()]
    for (const c of cases) {
      c.algorithms = Object.keys(algorithms).filter(k => c.files[k])
      c.signals = Object.entries(signals).filter(([id]) => c.heads.every(h => h.includes(id)))
        .map(([id, [label, unit]]) => ({id, label, unit}))
      c.hasReference = c.heads.every(h => h.includes('iq_reference_a'))
      delete c.heads
    }
    const priority = c => c.kind === 'step' ? (c.scale === 1 ? 0 : 2) + (c.hz > 1000 ? 0 : 1)
      : (c.kind === 'locked' ? 10 : 20) + (c.refinement === 2 ? 0 : 5) +
        (c.target === 0.8 ? 0 : 1) + (c.angle === 52.3 ? 0 : 1) + (c.deadtime === 500 ? 0 : 1)
    cases.sort((a, b) => priority(a) - priority(b))

    async function load(caseId, ids, signalId = 'iq_a') {
      const c = entries.get(caseId)
      const signal = c?.signals.find(s => s.id === signalId)
      if (!signal || !ids.length || ids.some(id => !c.algorithms.includes(id)))
        throw Error('尚未计算这一组合，请选择有同工况记录的算法和信号。')
      const sourceId = c.kind === 'step' ? 'hu-step' : 'spmsm-' + c.kind
      const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i])
      let reference = null
      const traces = await Promise.all(ids.map(async id => {
        const read = field => readSignal([sourceId, c.files[id], field])
        const {t, y, source} = await read(signalId)
        if (signalId === 'iq_a' && c.hasReference) {
          const ref = await read('iq_reference_a')
          if (!same(t, ref.t) || (reference && (!same(reference.t, t) || !same(reference.y, ref.y))))
            throw Error('各算法的给定或参考时标不同，已停止对比。')
          reference = {t, y: ref.y, label: 'Iq 给定'}
        }
        return {id, label: algorithms[id], t, y, source, ...c.sources[id],
          metrics: summarize(t, y, reference?.y)}
      }))
      return {traces, reference, signal, unit: signal.unit}
    }
    Object.assign(api, {cases, load})
    return api
  }

  const api = {init, algorithms, cases: [], summarize}
  window.OEALCompareData = api
})()
