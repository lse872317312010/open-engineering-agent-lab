// Run the browser's numerical functions against the original per-frame
// solver cache. This optional audit has no browser or package dependencies.
'use strict'
const assert = require('node:assert/strict')
const path = require('node:path')
const fs = require('node:fs')
const { createHash } = require('node:crypto')
const { inflateSync } = require('node:zlib')
const read = (name) => JSON.parse(fs.readFileSync(path.join(__dirname, 'data', name + '.json')))
const motor = read('motor'),
  D = { motor, replay: read('replay'), induction: read('replay-magnetic') }
const assets = [motor.embedded, D.replay.embedded, D.induction.embedded, read('embedded')]
const dir = path.resolve(__dirname, '../../outputs/workbench-analysis/replay')
const cache = new Map()
function fieldFile(id) {
  if (cache.has(id)) return cache.get(id)
  const raw = assets.find((obj) => obj[id])[id],
    result = {}
  for (const [key, val] of Object.entries(raw)) {
    const bytes = inflateSync(Buffer.from(val, 'base64'))
    const Type = key.endsWith('F32')
      ? Float32Array
      : key.endsWith('I16')
        ? Int16Array
        : ['tri', 'edges'].includes(key)
          ? Uint32Array
          : Float64Array
    result[key] = new Type(bytes.buffer, bytes.byteOffset, bytes.length / Type.BYTES_PER_ELEMENT)
  }
  cache.set(id, result)
  return result
}
const kernel = fs.readFileSync(path.join(__dirname, 'replay_data.js'), 'utf8')
const { sliceAt, sample, available, flux, temperatures, runData, loadPair, locator, probeHistory } =
  new Function(
    'D',
    'publicMotor',
    'M',
    'clamp',
    'fieldFile',
    kernel + '\nreturn {sliceAt,sample,available,flux,temperatures,runData,loadPair,locator,probeHistory}',
  )(D, motor, { check: assert }, (x, a, b) => Math.min(b, Math.max(a, x)), fieldFile)
const digest = (buf) => createHash('sha256').update(buf).digest('hex')

function validateTable(coefficients) {
  assert.deepEqual(sliceAt(coefficients, 0), sliceAt(coefficients, 90))
  for (const row of motor.map.samples) {
    if (row[0] === 0 || row[0] === 90) continue
    const table = sliceAt(coefficients, row[0])
    for (let j = 0; j < 6; j++) assert.ok(Math.abs(sample(table, row[1], row[2], j) - row[j + 3]) < 1e-12)
  }
  assert.throws(() => sample(sliceAt(coefficients, 0), 0.61, 0, 0))
}

// Independent P1 curl, followed by a physical rotation of both components.
// Check every element, including ones too small to cover a single screen pixel.
function compareNative(field, az) {
  const { xy, tri } = field.geometry
  let worst = 0,
    sum = 0
  for (let i = 0; i < field.mag.length; i++) {
    const a = tri[3 * i],
      b = tri[3 * i + 1],
      c = tri[3 * i + 2]
    const x0 = xy[2 * a],
      x1 = xy[2 * b],
      x2 = xy[2 * c]
    const y0 = xy[2 * a + 1],
      y1 = xy[2 * b + 1],
      y2 = xy[2 * c + 1]
    const area2 = (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0)
    const bx = (az[a] * (x2 - x1) + az[b] * (x0 - x2) + az[c] * (x1 - x0)) / area2
    const by = (az[a] * (y2 - y1) + az[b] * (y0 - y2) + az[c] * (y1 - y0)) / area2
    const rotor = x0 * x0 + y0 * y0 < 0.02735 ** 2
    const ex = (rotor ? bx * field.c - by * field.s : bx) - field.bx[i]
    const ey = (rotor ? bx * field.s + by * field.c : by) - field.by[i]
    const err = ex * ex + ey * ey
    worst = Math.max(err, worst)
    sum += err
  }
  return { worst: Math.sqrt(worst), sum }
}

async function main() {
  const full = process.argv.includes('--native')
  const info = D.induction
  let requests
  const distinct = new Set()
  let worstCurrent = 0,
    worstAngle = 0
  if (full) {
    const spec = JSON.parse(fs.readFileSync(path.join(dir, 'requests.json')))
    assert.equal(spec.model, motor.map.model_sha256)
    assert.equal(digest(fs.readFileSync(path.join(dir, 'motor.fem'))), spec.model)
    requests = new Map(spec.runs.map((r) => [r.index, r]))
    assert.equal(requests.size, 52)
  }
  const pair = await loadPair([9, 14])
  const { coefficients } = fieldFile(D.replay.spline)
  validateTable(coefficients)
  const grids = new Set()
  const locators = new Map()
  const find = (geometry) => {
    if (!locators.has(geometry)) locators.set(geometry, locator(geometry))
    return locators.get(geometry)
  }
  const stator = { x: 0.045, y: 0.006 },
    rotor = { x: 0.02, y: 0 }
  const unmeshed = probeHistory(pair.runs[0], pair, { x: 0, y: 0 }, find, pair.buffers[0])
  for (const a of Object.values(unmeshed)) assert.ok(a.every(Number.isNaN))
  let elements = 0,
    frames = 0,
    sum2 = 0,
    maxB = 0,
    maxHeat = 0,
    maxTemp = 0,
    maxTorque = 0,
    maxBr = 0,
    maxBt = 0
  for (const i of available) {
    const r = await runData(i, coefficients),
      b = pair.buffers[0]
    const fixed = probeHistory(r, pair, stator, find, b),
      moving = probeHistory(r, pair, rotor, find, b)
    assert.ok(moving.probeTemp.every(Number.isNaN))
    assert.ok(Number.isNaN(r.y.power[0]))
    assert.equal(r.y.energy[0], 0)
    let raw,
      src,
      offset = 0
    if (full) {
      const base = path.join(dir, 'run-' + String(i).padStart(2, '0'))
      src = JSON.parse(fs.readFileSync(base + '.json'))
      raw = fs.readFileSync(base + '.bin')
      assert.equal(digest(raw), info.runs[i].az)
      assert.equal(src.trace, r.t.sha256)
      assert.equal(src.solver, info.solver)
      assert.equal(src.model, info.model)
      assert.equal(src.frames.length, D.replay.n)
      assert.equal(requests.get(i).digest, r.t.sha256)
      assert.equal(requests.get(i).points.length, D.replay.n)
    }
    const ticks = full ? Array.from({ length: D.replay.n }, (_, k) => k) : [0, 5, 13, 45, 46, 109, 284]
    for (const k of ticks) {
      const f = flux(r, k, pair.meshes, b)
      for (const [series, x, y] of [
        [fixed, stator.x, stator.y],
        [moving, rotor.x * f.c, -rotor.x * f.s],
      ]) {
        const j = find(f.geometry)(x, y)
        assert.notEqual(j, null)
        assert.equal(series.probeMag[k], f.mag[j])
        assert.equal(series.probeBx[k], f.bx[j])
        assert.equal(series.probeBy[k], f.by[j])
      }
      grids.add(f.id)
      let peak = 0
      for (let j = 0; j < f.mag.length; j++) {
        peak = Math.max(peak, f.mag[j])
        if (j % 97 === 0) assert.ok(Math.abs(Math.hypot(f.bx[j], f.by[j]) - f.mag[j]) < 1e-12)
      }
      assert.ok(Math.abs(f.mag[f.where] - f.peak) < 0.0001001)
      assert.ok(Math.abs(peak - f.peak) < 0.0001001)
      if (full) {
        const ref = src.frames[k]
        // Recompute dq from the three currents submitted to the independent solver.
        const [degrees, a, bPhase, cPhase] = requests.get(i).points[k]
        const phi = (degrees * Math.PI) / 180
        const e = 4 * phi + motor.map.electrical_zero_rad
        const alpha = (2 * a - bPhase - cPhase) / 3
        const beta = (bPhase - cPhase) / Math.sqrt(3)
        const d = alpha * Math.cos(e) + beta * Math.sin(e)
        const q = beta * Math.cos(e) - alpha * Math.sin(e)
        worstCurrent = Math.max(
          worstCurrent,
          Math.abs(a + bPhase + cPhase),
          Math.hypot(d - r.y.id[k], q - r.y.iq[k]),
        )
        worstAngle = Math.max(worstAngle, Math.abs(phi - r.angle[k]))
        assert.ok(worstCurrent < 1e-12 && worstAngle < 1e-13, 'Field excitation or angle mismatch')
        distinct.add(ref.input)
        assert.equal(info.meshes[f.id].hash, ref.mesh)
        const az = new Float64Array(raw.buffer, raw.byteOffset + offset, ref.n)
        const check = compareNative(f, az)
        maxB = Math.max(maxB, check.worst)
        assert.ok(check.worst <= 0.0001000001, 'Maximum vector error at run ' + i + ', frame ' + k)
        sum2 += check.sum
        offset += ref.n * 8
        assert.equal(r.y.nativeTorque[k], ref.torque_nm)
        assert.equal(r.field.index[9 * k + 7], ref.br_t)
        assert.equal(r.field.index[9 * k + 8], ref.bt_t)
      }
      const temp = temperatures(r, k, pair.heat, true, b.heat)
      assert.equal(fixed.probeTemp[k], find(pair.mesh)(stator.x, stator.y, temp))
      maxTemp = Math.max(
        maxTemp,
        Math.abs(Math.max(...temp) - r.thermal.tmax[k]),
        Math.abs(Math.min(...temp) - r.thermal.tmin[k]),
      )
      const rise = temperatures(r, k, pair.heat, false, b.heat)
      assert.equal(fixed.probeRise[k], find(pair.mesh)(stator.x, stator.y, rise))
      maxHeat = Math.max(maxHeat, Math.abs(Math.max(...rise) - r.y.rise[k]))
      assert.ok(Math.min(...rise) > -1e-6)
      maxTorque = Math.max(maxTorque, Math.abs(r.y.torqueDiff[k]) / 1000)
      maxBr = Math.max(maxBr, Math.abs(r.y.brDiff[k]) / 1e6)
      maxBt = Math.max(maxBt, Math.abs(r.y.btDiff[k]) / 1e6)
      frames++
      elements += f.mag.length
    }
    if (full) {
      assert.equal(offset, raw.length)
      console.log('Audited run', i, '·', frames, 'frames')
    }
  }
  assert.ok(maxTemp < 1e-8)
  assert.ok(maxHeat < 1e-6)
  assert.equal(grids.size, info.meshes.length)
  const report = {
    runs: available.length,
    frames,
    elements,
    meshes: grids.size,
    peak_rise_error_k: maxHeat * 1e-6,
    temperature_extrema_error_k: maxTemp,
    max_table_discrepancy: { torque_nm: maxTorque, radial_t: maxBr, tangential_t: maxBt },
  }
  if (full) {
    report.distinct_inputs = distinct.size
    report.max_excitation_error_a = worstCurrent
    report.max_mechanical_angle_error_rad = worstAngle
    report.max_vector_error_t = maxB
    report.rms_vector_error_t = Math.sqrt(sum2 / elements)
    fs.writeFileSync(path.join(dir, 'browser-check.json'), JSON.stringify(report, null, 2) + '\n')
  }
  console.log(JSON.stringify(report))
}
main().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
