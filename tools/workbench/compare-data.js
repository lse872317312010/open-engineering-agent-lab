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
    iq_reference_a: ['Iq 给定', 'A'],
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
      riseMs: null, riseEvidence: null, settleMs: null, overshootPct: null,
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
    // Keep the old sampled metric but report what was actually observed. A
    // threshold already reached at the command edge has no post-edge bracket.
    const sample = index => ({index, timeS: t[index], value: y[index]})
    const crossing = index => index < 0 ? null : {
      ...sample(index),
      previous: index > edge ? sample(index - 1) : null,
      intervalMs: index > edge ? 1000 * (t[index] - t[index - 1]) : null,
    }
    const first10Sample = crossing(first10), first90Sample = crossing(first90)
    result.riseEvidence = {
      status: first90 < 0 ? 'not_reached'
        : !first10Sample.previous || !first90Sample.previous ? 'unbracketed'
        : first10 === first90 ? 'same_interval' : 'distinct_samples',
      edgeIndex: edge, first10: first10Sample, first90: first90Sample,
    }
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
      kind: r.kind, scenario, angle, speed, load, temperature, deadtime, target, refinement,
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
    async function probes(c,id) {
      const sha=c.sources[id].sha256
      if(publicMotor.probes?.[sha])return publicMotor.probes[sha]
      if(!/^[0-9a-f]{64}$/.test(sha))return null
      const response=await fetch('./assets/probes/'+sha+'.bin')
      if(!response.ok)throw Error('缺少原始端口数据')
      const bytes=new Uint8Array(await response.arrayBuffer()), end=bytes.indexOf(10)
      const index=JSON.parse(new TextDecoder().decode(bytes.subarray(0,end)))
      for(const rec of Object.values(index))rec.payload=bytes.subarray(end+1+rec.start,end+1+rec.stop)
      return index
    }
    async function channels(records,clock) {
      const {keys,n,payload}=records[clock]
      const bytes=typeof payload==='string'?Uint8Array.from(atob(payload),c=>c.charCodeAt(0)):payload
      const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))
      const values=new Float64Array(await new Response(stream).arrayBuffer())
      if(values.length!==n*keys.length)throw Error('端口数据长度不符')
      const raw=Object.fromEntries(keys.map((key,i)=>[key,values.subarray(i*n,(i+1)*n)]))
      const row={t:raw[clock],raw}
      const names={ref_q_a:'iq_reference_a',iq_ref_a:'iq_reference_a',theta_rad:'rotor_angle_rad',
        memory_d_v:'oldxd',memory_q_v:'oldxq',bias_d_v:'biasd',bias_q_v:'biasq',
        trigger_reason:'reason',horizon_ticks:'horizon',applied_alpha_v:'alpha',applied_beta_v:'betaV',
        valpha_v:'alpha',vbeta_v:'betaV',vdc_v:'bus_v',tw_c:'winding_c',tc_c:'case_c',copper_w:'copper_loss_w',
        br_t:'gap_radial_t',bt_t:'gap_tangent_t',r_ohm:'R'}
      for(const key of keys){
        const name=key.replace(/^edge_/,'')
        row[names[name]||name.replace(/^u([12])([abc])$/,'pwm$1$2').replace(/_v$|^(i[abc])_a$/,'$1')]=raw[key]
      }
      if(raw.bus_v)row.bus_v=raw.bus_v
      if(raw.tick){
        for(const axis of ['d','q']){
          const request=raw['request_'+axis+'_v']
          row['carry'+axis]=request.map((v,i)=>request[i-i%2])
          row['u1'+axis]=request.map((v,i)=>request[i-i%2+1])
          row['u2'+axis]=request.map((v,i)=>request[i-i%2+2]??NaN)
          row['prev'+axis]=request.map((v,i)=>{
            const j=i-i%2-2
            return j<0?0:(axis==='q'?raw.iq_ref_a[j]:0)-raw['i'+axis+'_a'][j]
          })
        }
      }else if(raw.u1d_v){
        for(const axis of ['d','q']){
          row['carry'+axis]=row['u2'+axis].map((v,i,a)=>i?a[i-1]:NaN)
          row['prev'+axis]=row.t.map((v,i)=>i?(axis==='q'?raw.ref_q_a[i-1]:0)-raw['i'+axis+'_a'][i-1]:0)
        }
      }
      return row
    }
    async function inspect(c,id,edge=false) {
      const file=c.files[id]
      const extra=publicMotor.traces.find(r=>r.kind==='edge' && r.file===file && r.controller===id)
      const source=edge?'spmsm-edge':c.kind==='step'?'hu-step':'spmsm-'+c.kind
      const keys=edge?extra.head.slice(1):c.signals.map(s=>s.id)
      const row={hasEdge:!!extra}
      for(const key of keys) {
        const {t,y}=await readSignal([source,file,key])
        row.t=t
        row[key]=y
      }
      return row
    }
    Object.assign(api, {cases, load, inspect, probes, channels})
    return api
  }

  const api = {init, algorithms, cases: [], summarize}
  window.OEALCompareData = api
})()
