// The controller tick is the only replay clock. All four panels consume a
// single immutable frame index. Dwell endpoints have been matched offline.
const record = D.replay,
  induction = D.induction
const tracks = publicMotor.traces.filter((t) => t.kind === 'motion')
const available = Object.keys(induction.runs).map(Number)
const N = record.n,
  last = N - 1
const timeMs = (k) => k * record.dt * 1000
const stamps = (k) => timeMs(k).toFixed(2) + ' ms'
const setups = { forward: '初始正转', reverse: '初始反转', midangle: '中间角' }
const algorithms = {
  hu_dual: 'Hu 双指令',
  hu_tracking: 'Hu 跟踪',
  hu_return_edge: 'Hu 边沿返回',
  hu_bias_return: 'Hu 偏置返回',
}
const signedTarget = (t) => (t.target_a > 0 ? '+' : '') + t.target_a.toFixed(2) + ' A'
const runLabel = (t) =>
  [
    algorithms[t.controller],
    setups[t.scenario],
    signedTarget(t),
    'n' + t.refinement,
    t.deadtime_ns + ' ns',
  ].join(' · ')
const fullLabel = (t) => {
  const s = record.setups[t.scenario]
  return (
    'θₘ₀ = ' +
    s.angle_deg +
    '°　ωₘ₀ = ' +
    s.initial_rad_s +
    ' rad/s　T_L = ' +
    s.load_nm +
    ' N·m　T_w₀ = ' +
    s.winding_c +
    ' °C'
  )
}
const pointSignal = {
  probeMag: ['探针磁通密度模', '|B|', 'T', 'probe_b_norm_t'],
  probeBx: ['探针磁通密度', 'Bₓ', 'T', 'probe_bx_t'],
  probeBy: ['探针磁通密度', 'Bᵧ', 'T', 'probe_by_t'],
  probeRise: ['探针铜耗温升', 'ΔT_Cu', 'µK', 'probe_delta_t_cu_uk'],
  probeTemp: ['探针估算温度', 'T', '°C', 'probe_t_stator_c'],
}
const signal = {
  iq: ['q 轴电流', 'i_q', 'A', 'iq_a'],
  id: ['d 轴电流', 'i_d', 'A', 'id_a'],
  torque: ['电磁转矩', 'Tₑ', 'N·m', 'torque_nm'],
  speed: ['机械角速度', 'ωₘ', 'rad/s', 'speed_rad_s'],
  theta: ['机械角', 'θₘ', '°', 'mechanical_angle_deg'],
  bus: ['直流母线电压', 'U_dc', 'V', 'bus_v'],
  power: ['周期平均铜耗', 'P_Cu', 'W', 'mean_copper_w'],
  energy: ['累计铜耗能量', 'E_Cu', 'mJ', 'copper_energy_mj'],
  rise: ['铜耗峰值温升', 'ΔT_Cu,max', 'µK', 'peak_copper_rise_uk'],
  winding: ['绕组温度', 'T_w', '°C', 'winding_c'],
  housing: ['机壳温度', 'T_c', '°C', 'case_c'],
  maxT: ['估算定子最高温度', 'T_max', '°C', 'max_stator_c'],
  ld: ['d 轴磁链', 'ψ_d', 'Wb', 'flux_d_wb'],
  lq: ['q 轴磁链', 'ψ_q', 'Wb', 'flux_q_wb'],
  br: ['气隙径向磁通密度', 'Bᵣ', 'T', 'gap_radial_t'],
  bt: ['气隙切向磁通密度', 'Bₜ', 'T', 'gap_tangential_t'],
  maxB: ['峰值磁通密度', '|B|max', 'T', 'peak_magnetic_t'],
  nativeTorque: ['场解转矩', 'T_FE', 'N·m', 'xfemm_torque_nm'],
  torqueDiff: ['转矩差', 'T_FE − Tₑ', 'mN·m', 'xfemm_minus_map_torque_mnm'],
  brDiff: ['径向场差', 'Bᵣ,FE − Bᵣ', 'µT', 'xfemm_minus_map_radial_ut'],
  btDiff: ['切向场差', 'Bₜ,FE − Bₜ', 'µT', 'xfemm_minus_map_tangential_ut'],
  ref: ['q 轴给定', 'i_q*', 'A', 'iq_reference_a'],
  ...pointSignal,
}
const mapSignals = { torque: 3, ld: 0, lq: 1, br: 4, bt: 5 }
const caption = (key) => signal[key].slice(0, 2).join(' ') + ' / ' + signal[key][2]
const valuesOf = (a) => Object.keys(a).map((k) => [k, caption(k)])
const mapNodes = [-0.6, 0, 0.6],
  qNodes = [-1.5, 0, 1.5]
const degrees = (a) => (a * 180) / Math.PI

// Match P9 CyclePlant. Input coefficients are periodic cubics on 0..90 deg.
// The 3 x 3 slice stays at this mechanical angle, without rounding it.
function sliceAt(coeff, angle) {
  const theta = ((angle % 90) + 90) % 90
  const i = Math.min(89, Math.floor(theta)),
    x = theta - i,
    stride = 90 * 54
  const grid = new Float64Array(54)
  for (let k = 0; k < 54; k++) {
    const j = i * 54 + k
    grid[k] = ((coeff[j] * x + coeff[stride + j]) * x + coeff[2 * stride + j]) * x + coeff[3 * stride + j]
  }
  return grid
}
function sample(grid, d, q, k) {
  M.check(Math.abs(d) <= 0.600000000001 && Math.abs(q) <= 1.500000000001, '工作点越出磁图电流范围')
  const a = d >= 0 ? 1 : 0,
    b = q >= 0 ? 1 : 0
  const u = clamp((d - mapNodes[a]) / 0.6, 0, 1),
    v = clamp((q - qNodes[b]) / 1.5, 0, 1)
  const j = (3 * a + b) * 6 + k
  const lo = grid[j] + v * (grid[j + 6] - grid[j])
  const hi = grid[j + 18] + v * (grid[j + 24] - grid[j + 18])
  return lo + u * (hi - lo)
}
async function runData(index, coefficients) {
  const t = tracks[index],
    heat = record.cases[index],
    mag = induction.runs[index]
  M.check(t && mag && t.n === N && t.sha256 === heat.trace && t.sha256 === mag.trace, '轨迹与场解来源不一致')
  const [raw, thermal, field] = await Promise.all([t.data, heat.data, mag.data].map(fieldFile))
  const [clock, id, iq, ref, angle, speed, bus] = t.head.map((_, i) =>
    raw.values.subarray(i * N, (i + 1) * N),
  )
  M.check(
    clock.every((x, k) => Math.abs(x - record.dt * k) < 1e-14) &&
      field.index.length === N * 9 &&
      thermal.coeff.length === N * record.thermal.rank,
    '控制时钟或热场维度不一致',
  )
  const theta = angle.map(degrees),
    grids = Array.from(theta, (a) => sliceAt(coefficients, a))
  const mapSeries = {}
  for (const [key, j] of Object.entries(mapSignals)) {
    mapSeries[key] = id.map((d, k) => sample(grids[k], d, iq[k], j))
  }
  let joules = 0
  const y = {
    id,
    iq,
    ref,
    theta,
    speed,
    bus,
    ...mapSeries,
    maxB: id.map((_, k) => field.index[k * 9 + 4]),
    nativeTorque: id.map((_, k) => field.index[k * 9 + 6]),
    torqueDiff: id.map((_, k) => (field.index[k * 9 + 6] - mapSeries.torque[k]) * 1e3),
    brDiff: id.map((_, k) => (field.index[k * 9 + 7] - mapSeries.br[k]) * 1e6),
    btDiff: id.map((_, k) => (field.index[k * 9 + 8] - mapSeries.bt[k]) * 1e6),
    rise: thermal.peak.map((x) => x * 1e6),
    maxT: thermal.tmax,
    winding: thermal.tw,
    housing: thermal.tc,
    energy: thermal.energy.map((x) => (joules += x) * 1000),
    power: thermal.energy.map((x, k) => (k ? x / record.dt : NaN)),
  }
  const crossing = speed.findIndex((w, k) => k > 0 && speed[k - 1] * w < 0)
  return {
    index,
    t,
    heat,
    field,
    thermal,
    y,
    angle,
    grids,
    clock,
    crossing,
    init: record.setups[t.scenario].winding_c,
  }
}

function expand(out, coeff, start, basis, rank, add = false, nodes = null) {
  const n = out.length
  // For a fixed probe reconstruct only the vertices of the containing cell.
  if (nodes) {
    for (const i of nodes) {
      let value = add ? out[i] : 0
      for (let j = 0; j < rank; j++) value += coeff[start + j] * basis[j * n + i]
      out[i] = value
    }
    return
  }
  if (!add) out.fill(0)
  for (let j = 0; j < rank; ++j) {
    const w = coeff[start + j]
    if (!w) continue
    for (let i = 0, p = j * n; i < n; ++i) out[i] += w * basis[p + i]
  }
}
function temperatures(run, k, shared, absolute, out, nodes = null) {
  const { basis, cold, initial } = shared,
    { rank, initial_rank: r } = record.thermal
  expand(out, run.thermal.coeff, k * rank, basis, rank, false, nodes)
  if (absolute && run.init !== 25) {
    const w = initial.slice(k * r, k * r + r)
    for (let i = 0; i < r; i++) w[i] *= run.init - 25
    expand(out, w, 0, cold, r, true, nodes)
  }
  if (nodes) {
    for (const i of nodes) out[i] = absolute ? out[i] + 25 : out[i] * 1e6
  } else if (absolute) {
    for (let i = 0; i < out.length; i++) out[i] += 25
  } else {
    for (let i = 0; i < out.length; i++) out[i] *= 1e6
  }
  return out
}
const rotorAt = (x, y) => x * x + y * y < 0.02735 ** 2
function gradient(geometry) {
  const { xy, tri } = geometry,
    n = tri.length / 3
  const rot = new Uint8Array(n),
    grad = new Float64Array(n * 4)
  for (let i = 0; i < n; i++) {
    const a = 2 * tri[3 * i],
      b = 2 * tri[3 * i + 1],
      c = 2 * tri[3 * i + 2]
    const ux = xy[b] - xy[a],
      uy = xy[b + 1] - xy[a + 1],
      vx = xy[c] - xy[a],
      vy = xy[c + 1] - xy[a + 1]
    const det = ux * vy - uy * vx
    rot[i] = Number(rotorAt(xy[a], xy[a + 1]))
    grad[4 * i] = ux / det
    grad[4 * i + 1] = vx / det
    grad[4 * i + 2] = uy / det
    grad[4 * i + 3] = vy / det
  }
  return { grad, rot }
}

function flux(run, k, meshes, scratch, cell = null) {
  const { index, coefF32, deltaF32 } = run.field
  const [id, ci, pi, count, peak, where] = index.subarray(k * 9, k * 9 + 6)
  const { mesh, geometry, grad, rot, modes } = meshes[id]
  const { n, m, rank } = mesh,
    { tri } = geometry
  const az = scratch.az.subarray(0, n)
  const nodes = cell === null ? null : tri.subarray(3 * cell, 3 * cell + 3)
  const first = cell ?? 0,
    end = cell === null ? m : cell + 1
  expand(az, coefF32, ci, modes, rank, false, nodes)
  if (nodes) {
    for (const i of nodes) az[i] += meshes[id].mean[i]
  } else {
    for (let i = 0; i < n; i++) az[i] += meshes[id].mean[i]
  }
  const bx = scratch.bx.subarray(0, m),
    by = scratch.by.subarray(0, m),
    norm = scratch.mag.subarray(0, m)
  for (let i = first; i < end; i++) {
    const base = az[tri[i * 3]],
      u = az[tri[i * 3 + 1]] - base,
      v = az[tri[i * 3 + 2]] - base
    bx[i] = grad[4 * i] * v - grad[4 * i + 1] * u
    by[i] = grad[4 * i + 2] * v - grad[4 * i + 3] * u
  }
  for (let p = pi; p < pi + 3 * count; p += 3) {
    const i = deltaF32[p]
    if (cell !== null && cell !== i) continue
    bx[i] += deltaF32[p + 1]
    by[i] += deltaF32[p + 2]
  }
  // FEMM's inner ring is positioned at the query's mechanical angle + 22.5°.
  // Rotate both geometry and vector components into the stator axes.
  const phi = run.angle[k] + Math.PI / 8,
    c = Math.cos(phi),
    s = Math.sin(phi)
  for (let i = first; i < end; i++) {
    const x = bx[i],
      y = by[i]
    norm[i] = Math.sqrt(x * x + y * y)
    if (rot[i]) {
      bx[i] = x * c - y * s
      by[i] = x * s + y * c
    }
  }
  return { id, geometry, rot, phi, c, s, bx, by, mag: norm, peak, where }
}
function magneticCell(find, geometry, x, y, c, s) {
  const locate = find(geometry)
  return rotorAt(x, y) ? locate(x * c + y * s, y * c - x * s) : locate(x, y)
}
// Always sample at a fixed stator coordinate. A moving rotor may place a
// different triangle under it every tick. Do not interpolate across holes.
function probeHistory(run, pair, at, find, scratch) {
  const { x, y } = at
  const trace = Object.fromEntries(
    Object.keys(pointSignal).map((key) => [key, new Float64Array(N).fill(NaN)]),
  )
  const heatAt = find(pair.mesh)
  const h = heatAt(x, y)
  const nodes = h === null ? null : pair.mesh.tri.subarray(3 * h, 3 * h + 3)
  for (let k = 0; k < N; k++) {
    const phi = run.angle[k] + Math.PI / 8
    const geometry = pair.meshes[run.field.index[k * 9]].geometry
    const j = magneticCell(find, geometry, x, y, Math.cos(phi), Math.sin(phi))
    if (j !== null) {
      const field = flux(run, k, pair.meshes, scratch, j)
      trace.probeMag[k] = field.mag[j]
      trace.probeBx[k] = field.bx[j]
      trace.probeBy[k] = field.by[j]
    }
    if (nodes) {
      trace.probeRise[k] = heatAt(x, y, temperatures(run, k, pair.heat, false, scratch.heat, nodes))
      trace.probeTemp[k] = heatAt(x, y, temperatures(run, k, pair.heat, true, scratch.heat, nodes))
    }
  }
  return trace
}
async function sharedData() {
  const { thermal, spline, table } = record
  M.check(
    typeof DecompressionStream === 'function',
    '联动回放需要支持 DecompressionStream 的浏览器，请用近期的 Edge 或 Chrome 打开。',
  )
  M.check(
    publicMotor.map.sha256 === table && publicMotor.map.model_sha256 === induction.model,
    '磁图与电机模型不匹配',
  )
  const [mesh, heat, tableData, ...meshes] = await Promise.all([
    fieldFile(thermal.mesh),
    fieldFile(thermal.data),
    fieldFile(spline),
    ...induction.meshes.map(async (m) => {
      const [geometry, data] = await Promise.all([fieldFile(m.id), fieldFile(m.basis)])
      const modes = new Float32Array(m.n * m.rank)
      modes.set(data.modesF32)
      modes.set(data.modesI16, data.modesF32.length)
      M.check(
        geometry.xy.length === m.n * 2 && geometry.tri.length === m.m * 3 && data.mean.length === m.n,
        '磁场网格维度不符',
      )
      return { mesh: m, geometry, ...gradient(geometry), modes, mean: data.mean }
    }),
  ])
  return { mesh, heat, meshes, tableData }
}
async function loadPair(ids, previous) {
  const shared = previous?.shared || (await sharedData())
  const { mesh, heat, meshes, tableData } = shared
  const runs = await Promise.all(
    ids.map((i) => previous?.runs.find((r) => r.index === i) || runData(i, tableData.coefficients)),
  )
  const np = Math.max(...meshes.map((m) => m.mesh.n)),
    nt = Math.max(...meshes.map((m) => m.mesh.m))
  const buffers = runs.map(() => ({
    az: new Float64Array(np),
    bx: new Float64Array(nt),
    by: new Float64Array(nt),
    mag: new Float64Array(nt),
    heat: new Float64Array(mesh.xy.length / 2),
  }))
  return { runs, mesh, heat, meshes, buffers, shared, rasters: previous?.rasters || new Map() }
}

function locator({ xy, tri }) {
  const dim = 96,
    bins = Array.from({ length: dim * dim }, () => [])
  const box = (v) => clamp(Math.floor((v + 0.05) * 10 * dim), 0, dim - 1)
  for (let i = 0; i < tri.length; i += 3) {
    const a = 2 * tri[i],
      b = 2 * tri[i + 1],
      c = 2 * tri[i + 2]
    const loX = box(Math.min(xy[a], xy[b], xy[c])),
      hiX = box(Math.max(xy[a], xy[b], xy[c]))
    const loY = box(Math.min(xy[a + 1], xy[b + 1], xy[c + 1])),
      hiY = box(Math.max(xy[a + 1], xy[b + 1], xy[c + 1]))
    for (let row = loY; row <= hiY; row++)
      for (let col = loX; col <= hiX; col++) bins[row * dim + col].push(i)
  }
  return (x, y, values = null) => {
    for (const i of bins[box(y) * dim + box(x)]) {
      const a = tri[i],
        b = tri[i + 1],
        c = tri[i + 2],
        x0 = xy[2 * a],
        y0 = xy[2 * a + 1]
      const u = xy[2 * b] - x0,
        v = xy[2 * b + 1] - y0,
        h = xy[2 * c] - x0,
        k = xy[2 * c + 1] - y0
      const det = u * k - v * h
      const w1 = ((x - x0) * k - (y - y0) * h) / det,
        w2 = ((y - y0) * u - (x - x0) * v) / det
      if (w1 < -1e-9 || w2 < -1e-9 || w1 + w2 > 1.000000001) continue
      return values ? values[a] + (values[b] - values[a]) * w1 + (values[c] - values[a]) * w2 : i / 3
    }
    return null
  }
}
