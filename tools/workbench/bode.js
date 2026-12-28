const bodeSettings = {
  family: 'paper',
  unit: '1',
  kind: 'tracking',
  axis: 'qq',
  amp: '0.05',
  unwrap: true,
  cases: ['forward/1.0', 'forward/0.5'],
  imported: [],
}
const responses = {
  tracking: ['闭环跟踪 T = YR⁻¹', '1', '给定电流 → 测量电流'],
  return: ['输入返回比 L = −UX⁻¹', '1', '总指令电压 → 负控制电压'],
  plant: ['被控对象 P = YX⁻¹', 'A/V', '总指令电压 → 测量电流'],
  sensitivity: ['输入灵敏度 S = XW⁻¹', '1', '注入电压 → 总指令电压'],
  disturbance: ['扰动传递 G = YW⁻¹', 'A/V', '注入电压 → 测量电流'],
}
function caseLabel(k) {
  const [id, beta] = k.split('/'),
    m = ctl.sfra.spinning[id]
  return (
    m.rpm + ' r/min · L=' + fmt(m.inductance_h * 1000) + ' mH · 延迟 ' + m.delay_ticks + ' 拍 · β=' + beta
  )
}
function bodeView(target) {
  const s = bodeSettings
  if (target === 'paper') s.family = 'paper'
  if (target === 'tone')
    Object.assign(s, {
      family: 'sfra',
      kind: 'tracking',
      axis: 'qq',
      amp: '0.05',
      cases: ['forward/1.0', 'forward/0.5'],
    })
  const families = [
    ['paper', 'Hu 单 / 双指令 · 开环'],
    ['nominal', 'PI / Hu · 标称闭环'],
    ['sfra', 'SFRA · 双轴注入'],
    ['local', '本地频响 CSV'],
  ]
  const opts = Object.keys(ctl.sfra.spinning).flatMap((k) =>
    ['1.0', '0.5'].map((b) => [k + '/' + b, caseLabel(k + '/' + b)]),
  )
  function setup() {
    let spec = ''
    if (s.family === 'sfra') {
      spec =
        '<div class="controls">' +
        select(
          'transfer',
          '传递定义',
          Object.entries(responses).map(([k, v]) => [k, v[0]]),
          s.kind,
        ) +
        select(
          'axis',
          '输出 ← 输入',
          [
            ['qq', 'q ← q'],
            ['dd', 'd ← d'],
            ['dq', 'd ← q'],
            ['qd', 'q ← d'],
          ],
          s.axis,
        ) +
        select('amp', '注入幅值 / ' + (s.kind === 'tracking' ? 'A' : 'V'), ['0.05', '0.1'], s.amp) +
        '</div>' +
        '<div class="flex-split source">' +
        s.cases.map((k, i) => select('case' + i, '曲线 ' + letter(i), opts, k, 'stack')).join('') +
        '</div>' +
        '<div class="controls"><button id="addCase" ' +
        (s.cases.length >= 4 ? 'disabled' : '') +
        '>＋ 工况</button><button id="removeCase" ' +
        (s.cases.length === 1 ? 'disabled' : '') +
        '>移除末条</button><small>8 个相干频点，每个频点做两次独立轴注入。固定控制增益，β 仅改变比例给定权重。</small>' +
        '<a href="#analysis/fft/tone">核对 2500 Hz · 正转 β=1 的给定注入 FFT ↗</a></div>'
    } else if (s.family === 'local') {
      spec =
        '<div class="controls"><label>选择 1–4 个 CSV <input type="file" multiple accept=".csv" id="frfFiles"></label>' +
        select(
          'frfUnits',
          '0 dB 参考',
          [
            ['1', '1 · 无量纲'],
            ['A/V', '1 A/V'],
            ['V/A', '1 V/A'],
          ],
          s.unit,
        ) +
        '</div>' +
        '<p class="muted">按 UTF-8 读取。列名必须为 frequency_hz,gain_db,phase_deg。各文件需采用相同传递定义和所选参考值。文件名标识算法和工况，数据仅保留在当前页面。</p>'
    } else {
      spec =
        '<p class="muted">' +
        (s.family === 'paper'
          ? '论文 Fig. 6(a) 重建 · Rₛ = 0.57 Ω · L = 3.75 mH · 电频 500 Hz · K = 0.4 · n = 4，m = 2。'
          : '48 V 合成 SPMSM · 0.8 mH 标称电感 · 两种电频分别配平标称闭环 q 轴 −3.0103 dB 带宽。仅显示标称模型。') +
        '</p>'
    }
    $('labOptions').innerHTML =
      '<div class="row"><h2>Bode 幅频与相频</h2><div class="controls">' +
      select('family', '频响来源', families, s.family) +
      toggle('unwrap', '相位展开', s.unwrap) +
      '</div></div>' +
      spec
    for (const [id, k] of [
      ['family', 'family'],
      ['transfer', 'kind'],
      ['axis', 'axis'],
      ['amp', 'amp'],
      ['frfUnits', 'unit'],
    ]) {
      if ($(id))
        $(id).onchange = (ev) => {
          s[k] = ev.target.value
          setup()
        }
    }
    $('unwrap').onchange = (ev) => {
      s.unwrap = ev.target.checked
      render()
    }
    if (s.family === 'sfra') {
      s.cases.forEach(
        (_, i) =>
          ($('case' + i).onchange = (ev) => {
            s.cases[i] = ev.target.value
            render()
          }),
      )
      $('addCase').onclick = () => {
        s.cases.push(opts.find(([k]) => !s.cases.includes(k))[0])
        setup()
      }
      $('removeCase').onclick = () => {
        s.cases.pop()
        setup()
      }
    }
    if (s.family === 'local')
      $('frfFiles').onchange = (ev) => {
        const files = [...ev.target.files]
        redraw(async (live) => {
          M.check(files.length && files.length <= 4, '选择 1 至 4 份频响文件。')
          const data = await Promise.all(
            files.map(async (f) => {
              M.check(f.size < 16 * 1024 ** 2, '单个频响文件应小于 16 MiB。')
              const lines = (await f.text()).trim().split(/\r?\n/)
              M.check(
                csvRow(lines.shift()).join(',') === 'frequency_hz,gain_db,phase_deg',
                '频响表列名或顺序不符。',
              )
              const freq = [],
                mag = [],
                phase = []
              for (const line of lines) {
                const r = csvRow(line)
                M.check(
                  r.length === 3 && r.every((v) => v.trim() && Number.isFinite(+v)),
                  '存在无效频响数据。',
                )
                freq.push(+r[0])
                mag.push(10 ** (+r[1] / 20))
                const angle = (+r[2] * Math.PI) / 180
                phase.push(Math.atan2(Math.sin(angle), Math.cos(angle)))
              }
              M.bode(freq, mag, phase, false)
              return { freq, mag, phase, label: f.name, source: '本地频响文件 / ' + f.name }
            }),
          )
          if (live()) {
            s.imported = data
            render()
          }
        })
      }
    render()
  }
  function render() {
    redraw(() => {
      const lines = [],
        paper = s.family === 'paper',
        sfra = s.family === 'sfra',
        local = s.family === 'local'
      let title,
        subtitle,
        stamp,
        footer,
        method,
        unit = '1',
        summary = ''
      function add(label, source, freq, mag, phase, extra = {}) {
        lines.push({ label, source, ...M.bode(freq, mag, phase, s.unwrap), mag, ...extra })
      }
      if (sfra) {
        const [name, u, transfer] = responses[s.kind],
          axis = s.axis[0] + ' ← ' + s.axis[1]
        const ampUnit = s.kind === 'tracking' ? 'A' : 'V'
        unit = u
        title = name + '　·　' + axis
        subtitle =
          transfer +
          '　·　注入 ' +
          s.amp +
          ' ' +
          ampUnit +
          '　·　fₛ = 20 kHz　·　Rₛ = 0.3 Ω　·　Kₚ = 6 V/A　·　Kᵢ = 2250 V/(A·s)'
        stamp = '#112 · ' + ctl.commits.sfra.slice(0, 12) + ' · 模型仿真 · 8 个独立测点 · 连线仅辅助阅读'
        method =
          '注入节点在计算延迟与静止坐标电压保持之前。每轴先舍弃 1600 点，再用 1600 点投影。矩阵下标按输出、输入排列。离散点之间无法确认相位变化，禁止从单元素推出多变量稳定裕量。不自动报告交越频率、闭环带宽或相位裕量。'
        for (const item of s.cases) {
          const [k, beta] = item.split('/'),
            m = ctl.sfra.spinning[k]
          const freq = ctl.sfra.limits.frequency_hz,
            mag = [],
            phase = [],
            errs = [],
            fits = [],
            conds = []
          for (const f of freq) {
            const run = m.tones[f].runs[beta + ':' + s.amp]
            const [re, im] = run.matrices_re_im[s.kind]['dq'.indexOf(s.axis[0])]['dq'.indexOf(s.axis[1])]
            mag.push(Math.hypot(re, im))
            phase.push(Math.atan2(im, re))
            errs.push(run.max_analytic_error)
            fits.push(run.max_fit)
            conds.push(run.condition_x)
          }
          add(
            caseLabel(item),
            '#112 · ' +
              ctl.commits.sfra +
              ' / ' +
              k +
              ' / ' +
              s.kind +
              ' / ' +
              axis +
              ' / ' +
              s.amp +
              ' ' +
              ampUnit,
            freq,
            mag,
            phase,
            { err: Math.max(...errs), fit: Math.max(...fits), cond: Math.max(...conds) },
          )
        }
        summary = table(
          ['曲线与工况', '最大拟合残差 / 1', '最大解析差 · 各矩阵数值', '最大 κ(X) / 1'],
          lines.map((l, i) => [chip(i) + ' ' + esc(l.label), fmt(l.fit), fmt(l.err), fmt(l.cond)]),
        )
        summary += note('不自动报告交越频率、闭环带宽或相位裕量。')
        if (lines.some((l) => l.y.some((v) => v === null)))
          summary += note('存在零传递分量，相应的 dB 和相位不显示。')
      } else if (local) {
        if (!s.imported.length) {
          $('labOutput').innerHTML = note('可同时选择多种算法在相同传递定义下的扫频记录。')
          return
        }
        title = '导入频响 · 用户给定传递函数'
        unit = s.unit
        subtitle = '本地 CSV　·　相同传递定义与单位由数据提供方确认'
        stamp = '本地导入 · 频率严格递增 · 幅值参考 ' + (unit === '1' ? '1' : '1 ' + unit)
        method = '按 frequency_hz 使用原始频点。相位转换到主值后按显示选项展开。未核实开环或闭环定义、参考归一化及适用判据；不自动报告交越频率、闭环带宽或相位裕量。'
        for (const t of s.imported) add(t.label, t.source, t.freq, t.mag, t.phase)
        summary = note(method)
      } else {
        title = paper ? 'Hu · 单与双指令开环 L_qq' : '闭环参考跟踪 · i_q / i_q*'
        subtitle = paper
          ? 'fₛ = 5 kHz　·　fₑ = 500 Hz　·　Rₛ = 0.57 Ω　·　L = 3.75 mH　·　n = 4，m = 2　·　K = 0.4'
          : 'fₛ = 20 kHz　·　Rₛ = 0.3 Ω　·　L = 0.8 mH　·　n = 2，m = 1　·　标称 SPMSM'
        stamp =
          '#102 · ' +
          ctl.commits.hu.slice(0, 12) +
          ' · 解析重建 · 4096 个频点 / 曲线 · ' +
          (paper ? '0 dB 开环交越' : '标称闭环 −3.0103 dB 带宽')
        method = paper
          ? '论文 DOI ' +
            ctl.hu.doi +
            '。只对该解耦模型使用 q 轴开环 0 dB 交越及该交越处的相位裕量；不是闭环 −3.0103 dB 带宽。采用基准的首个下降交点，按线性幅值插值；指标来自固定基准 hu.fig6a_m2，不从显示曲线重新估算。'
          : '标称控制器按 q 轴闭环幅值降至 1/√2（−3.0103 dB）匹配带宽；指标来自固定基准的 nominal_q_bandwidth_hz，不从显示曲线重新估算。闭环相位达到 −90° 或开环幅值为 −3.0103 dB 均不是这一判据。不能由闭环跟踪曲线直接推导一般双自由度系统的返回比或相位裕量。'
        const names = Object.keys(ctl.responses).filter((k) => k.startsWith(paper ? 'paper' : 'nominal'))
        for (const file of names) {
          const d = ctl.responses[file]
          for (let j = 0; j < 2; j++) {
            const hz = file.includes('1166') ? (7000 * 10) / 60 : 125
            const label = paper
              ? ['单 dq 指令', '双 dq 指令'][j]
              : (j ? 'Hu 双指令' : '解耦 PI') + ' · fₑ=' + fmt(hz, 7) + ' Hz'
            const ref = ctl.hu.fig6a_m2[j]
            const bw = ctl.steps.find(
              (t) =>
                t.electrical_hz === hz && t.controller === (j ? 'hu_dual' : 'pi') && t.inductance_scale === 1,
            ).nominal_q_bandwidth_hz
            const metric = paper
              ? ' · 0 dB 开环交越 ' + fmt(ref.crossover_hz) + ' Hz · 相位裕量 ' + fmt(ref.phase_margin_deg) + '°'
              : ' · −3.0103 dB 闭环带宽 ' + fmt(bw, 7) + ' Hz'
            add(label + metric, '#102 · ' + ctl.commits.hu + ' / ' + file, d[0], d[1 + j * 2], d[2 + j * 2], {
              guide: { x: paper ? ref.crossover_hz : bw, y: paper ? 0 : -10 * Math.log10(2) },
              pm: paper ? ref.phase_margin_deg : null,
            })
          }
        }
        summary = table(
          paper ? ['算法', '0 dB 开环交越频率 / Hz', '开环相位裕量 / °'] : ['算法与电频', '闭环 −3.0103 dB 带宽 / Hz'],
          lines.map((l, i) => [
            chip(i) + ' ' + esc(l.label),
            fmt(l.guide.x, 9),
            ...(paper ? [fmt(l.pm, 8)] : []),
          ]),
        )
        summary += note(method)
      }
      const level = unit === '1' ? '1' : '1 ' + unit
      const db = unit === '1' ? 'dB' : 'dB re ' + level
      footer =
        '幅值 20 log₁₀(|H| / ' +
        (unit === '1' ? '1' : '(1 ' + unit + ')') +
        ')　·　相位 ' +
        (s.unwrap ? '沿采样频率展开' : '主值 ±180°') +
        (sfra
          ? '　·　仅作单矩阵元素对照，无稳定裕量判据'
          : local
            ? '　·　传递定义由提供方确认，无指标判定'
            : '　·　基准交点标记 ' + (paper ? '开环 0 dB' : '闭环 −3.0103 dB'))
      const rows = Array.from(new Set(lines.flatMap((l) => l.x))).sort((a, b) => a - b)
      if (sfra)
        summary += table(
          ['频率 / Hz', ...lines.map((l, i) => letter(i) + '　幅值 / ' + db + '　·　相位 / °')],
          rows.map((f, j) => [f, ...lines.map((l) => fmt(l.y[j], 7) + '　·　' + fmt(l.deg[j], 7))]),
        )
      figureArea(sfra ? '扫频数值与独立核对' : local ? '导入记录' : '基准指标', lines, summary, method)
      linePlot({
        title,
        subtitle,
        lines,
        badge: 'Bode　/　' + (sfra ? '相干注入' : local ? '本地导入' : '解析模型'),
        log: true,
        xLabel: '频率 f',
        xUnit: 'Hz',
        panels: [
          {
            key: 'y',
            title: '幅值 / ' + db,
            unit: db,
            short: '幅值',
            guide: paper ? 0 : sfra || local ? null : -10 * Math.log10(2),
          },
          {
            key: 'deg',
            title: '相位 φ / °',
            unit: '°',
            short: '相位',
            guide: paper ? -180 : null,
            wrap: !s.unwrap,
            caption: s.unwrap ? '展开相位' : '相位主值',
          },
        ],
        footer,
        stamp,
        filename: 'oeal-bode-' + s.family + (sfra ? '-' + s.kind + '-' + s.axis : ''),
        ticks: sfra ? ctl.sfra.limits.frequency_hz : null,
        cursor: sfra ? 4 : lines[0].guide ? M.nearest(lines[0].x, lines[0].guide.x) : 0,
        csv: function* () {
          yield [
            '曲线',
            '算法与工况',
            '传递函数',
            '频率 f / Hz',
            '线性幅值 / ' + unit,
            '幅值 / ' + db,
            '相位 / °',
            '相位展开 / 1',
            '来源',
          ]
          for (const [i, l] of lines.entries())
            for (let j = 0; j < l.x.length; j++)
              yield [letter(i), l.label, title, l.x[j], l.mag[j], l.y[j], l.deg[j], +s.unwrap, l.source]
        },
      })
    })
  }
  setup()
}
