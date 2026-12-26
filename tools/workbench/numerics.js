/* DSP and comparisons for the offline workbench. The FFT kernel is fft.js 4.0.4. */
function makeNumerics(FFT) {
  const check = (ok, msg) => {
    if (!ok) throw Error(msg)
  }
  const tau = 2 * Math.PI
  function stats(values) {
    let min = Infinity,
      max = -Infinity,
      sum = 0,
      peak = -1,
      index = -1,
      n = 0
    for (let i = 0; i < values.length; i++) {
      const v = values[i]
      if (!Number.isFinite(v)) continue
      min = Math.min(min, v)
      max = Math.max(max, v)
      sum += v * v
      n++
      if (Math.abs(v) > peak) {
        peak = Math.abs(v)
        index = i
      }
    }
    return { min, max, rms: Math.sqrt(sum / n), peak, index, n }
  }
  function clock(t) {
    check(t.length >= 2, '时间轴需要至少两个样本。')
    const dt = (t[t.length - 1] - t[0]) / (t.length - 1)
    check(Number.isFinite(dt) && dt > 0, '时间轴必须严格递增。')
    let jitter = 0
    for (let i = 1; i < t.length; i++) {
      const step = t[i] - t[i - 1]
      check(Number.isFinite(step) && step > 0, '时间戳重复、倒序或无效，无法作为时序曲线。')
      jitter = Math.max(jitter, Math.abs(step - dt) / dt)
    }
    return { dt, fs: 1 / dt, jitter }
  }
  function delta(a, b) {
    if (a.x.length !== b.x.length || a.y.length !== b.y.length) return null
    const diff = []
    for (let i = 0; i < a.x.length; i++) {
      const tol = 16 * Number.EPSILON * Math.max(1, Math.abs(a.x[i]), Math.abs(b.x[i]))
      if (Math.abs(a.x[i] - b.x[i]) > tol) return null
      diff.push(a.y[i] - b.y[i])
    }
    const result = stats(diff)
    return { ...result, x: a.x[result.index], values: diff }
  }
  // Conservative contiguous runs, kept in raw acquisition order. Never invent
  // sample times. The final candidate is checked by the full FFT clock gate.
  function fftInterval(t) {
    const limit = 262144
    let from = 0,
      lo = Infinity,
      hi = 0,
      best = null
    for (let i = 1; i < t.length; i++) {
      const dt = t[i] - t[i - 1]
      if (!(dt > 0) || !Number.isFinite(dt)) {
        from = i
        lo = Infinity
        hi = 0
        continue
      }
      if (Math.max(hi, dt) > Math.min(lo, dt) * (1 + 1e-6)) {
        from = i - 1
        lo = dt
        hi = dt
      } else {
        lo = Math.min(lo, dt)
        hi = Math.max(hi, dt)
      }
      if (i - from + 1 > limit) from = i - limit + 1
      // A time-range selection must also exclude a repeated boundary sample.
      const start = from + (from > 0 && t[from] === t[from - 1] ? 1 : 0)
      const n = i - start + 1
      if (n >= 8 && n > (best?.n || 0) && t[i + 1] !== t[i]) best = { start, end: i, n }
    }
    if (!best) return null
    const segment = t.slice(best.start, best.end + 1)
    return clock(segment).jitter <= 1e-6 ? { from: segment[0], to: segment.at(-1), n: best.n } : null
  }
  // Use a chirp convolution when the native record length is not a power of two.
  // The transform always represents exactly N samples with frequencies k*fs/N.
  function transform(input) {
    const n = input.length
    const buf = (size) => new Float64Array(2 * size)
    if ((n & (n - 1)) === 0) {
      const out = buf(n)
      new FFT(n).realTransform(out, input)
      return out
    }
    const m = 2 ** Math.ceil(Math.log2(2 * n - 1)),
      fft = new FFT(m)
    const a = buf(m),
      b = buf(m),
      fa = buf(m),
      fb = buf(m)
    for (let j = 0; j < n; j++) {
      const theta = (Math.PI * ((j * j) % (2 * n))) / n
      const c = Math.cos(theta),
        s = Math.sin(theta)
      a[2 * j] = input[j] * c
      a[2 * j + 1] = -input[j] * s
      b[2 * j] = c
      b[2 * j + 1] = s
      if (j) {
        b[2 * (m - j)] = c
        b[2 * (m - j) + 1] = s
      }
    }
    fft.transform(fa, a)
    fft.transform(fb, b)
    for (let k = 0; k < 2 * m; k += 2) {
      const re = fa[k],
        im = fa[k + 1]
      fa[k] = re * fb[k] - im * fb[k + 1]
      fa[k + 1] = re * fb[k + 1] + im * fb[k]
    }
    fft.inverseTransform(a, fa)
    for (let k = 0; k <= n / 2; k++) {
      const i = 2 * k,
        re = a[i],
        im = a[i + 1]
      a[i] = re * b[i] + im * b[i + 1]
      a[i + 1] = im * b[i] - re * b[i + 1]
    }
    return a
  }
  function spectrum(t, y, windowName, removeMean) {
    const n = t.length
    check(n === y.length && n >= 8, 'FFT 至少需要 8 个有效样本。')
    check(n <= 262144, '单条 FFT 最多 262144 点，请缩小时间范围。')
    const { fs, jitter } = clock(t)
    check(jitter <= 1e-6, '时间步长相对偏差超过 10⁻⁶，拒绝直接 FFT。请核对时钟或选取等间隔区段。')
    check(['rect', 'hann', 'blackman'].includes(windowName), '未知窗函数。')
    check(y.every(Number.isFinite), '样本不能包含非有限数。')
    const mean = removeMean ? y.reduce((a, v) => a + v, 0) / n : 0
    const input = new Float64Array(n)
    let sum = 0
    for (let j = 0; j < n; j++) {
      const theta = (tau * j) / n
      const w =
        windowName === 'rect'
          ? 1
          : windowName === 'hann'
            ? 0.5 - 0.5 * Math.cos(theta)
            : 0.42 - 0.5 * Math.cos(theta) + 0.08 * Math.cos(2 * theta)
      sum += w
      input[j] = (y[j] - mean) * w
    }
    const out = transform(input),
      x = [],
      amp = []
    for (let k = 0; k <= n / 2; k++) {
      x.push((k * fs) / n)
      amp.push((Math.hypot(out[k * 2], out[k * 2 + 1]) * (k === 0 || 2 * k === n ? 1 : 2)) / sum)
    }
    check(amp.every(Number.isFinite), '频谱超出数值范围。')
    return { x, amp, n, fs, df: fs / n, cg: sum / n, mean }
  }
  function bode(freq, mag, phase, unwrap) {
    check(freq.length === mag.length && freq.length === phase.length && freq.length > 1, '频响列长度不一致。')
    const gain = [],
      deg = []
    let prev = null
    for (let i = 0; i < freq.length; i++) {
      check(
        Number.isFinite(freq[i]) && freq[i] > 0 && (!i || freq[i] > freq[i - 1]),
        '频率必须为正且严格递增。',
      )
      check(Number.isFinite(mag[i]) && mag[i] >= 0 && Number.isFinite(phase[i]), '频响必须有限且幅值非负。')
      if (mag[i] === 0) {
        gain.push(null)
        deg.push(null)
        prev = null
        continue
      }
      let p = phase[i]
      if (unwrap && prev !== null) p += tau * Math.round((prev - p) / tau)
      prev = p
      gain.push(20 * Math.log10(mag[i]))
      deg.push((p * 180) / Math.PI)
    }
    return { x: freq, y: gain, deg }
  }
  function nearest(arr, value) {
    let lo = 0,
      hi = arr.length - 1
    while (lo < hi) {
      const mid = (lo + hi) >> 1
      if (arr[mid] < value) lo = mid + 1
      else hi = mid
    }
    return lo && Math.abs(arr[lo - 1] - value) < Math.abs(arr[lo] - value) ? lo - 1 : lo
  }
  return { stats, clock, delta, spectrum, bode, nearest, fftInterval, check }
}
if (typeof module !== 'undefined' && module.exports) module.exports = makeNumerics
