// Kept in one closure so the offline file needs no JS modules or localhost server.
const Lab = (() => {
  'use strict'
  const fftKernel = (() => {
    const module = { exports: {} }
    /*FFT_KERNEL*/
    return module.exports
  })()
  const ctl = D.control
  const publicMotor = D.motor
  const sections = [
    ['overlay', '多实验叠加', 'M2 20H31 M3 17C8 17 9 3 13 4S16 12 21 10H30 M3 18C12 18 11 7 16 7S22 7 30 7'],
    ['bode', 'Bode 图', 'M2 3H12L22 10H30 M2 14H10C16 14 16 21 23 21H30'],
    ['fft', 'FFT 频谱', 'M2 21H31 M5 20V16 M9 20V5 M13 20V11 M17 20V2 M21 20V14 M25 20V10 M29 20V18'],
    ['magnetic', '二维磁场', 'M3 4Q17 19 29 4 M3 10Q17 25 29 10 M3 16Q17 31 29 16'],
    [
      'thermal',
      '温度云图',
      'M16 2A10 10 0 1 1 15.99 2 M16 7A5 5 0 1 1 15.99 7 M16 2V7 M16 17V22 M6 12H11 M21 12H26',
    ],
    ['map', '三维磁图', 'M2 15L13 3L30 9L18 21Z M7 10L23 16 M11 18L22 6 M2 15V20 M30 9V14'],
    ['replay', '联动回放', 'M3 4H30V17H3Z M14 7L20 10.5L14 14Z M3 22H30 M11 20V24'],
  ]
  let epoch = 0
  function redraw(run) {
    const stamp = ++epoch
    const element = $('labOutput')
    element.innerHTML = '<div class="lab-note" role="status">正在读取与校验实验记录…</div>'
    const live = () => stamp === epoch && element === $('labOutput')
    Promise.resolve()
      .then(() => run(live))
      .catch((err) => {
        if (live()) notifyError(err)
      })
  }
  function getScript(url, field) {
    return new Promise((resolve, reject) => {
      const el = document.createElement('script')
      el.src = url
      el.onerror = () => {
        el.remove()
        reject(Error('本地数据文件缺失。请按数据说明重建缓存。文件 ' + url))
      }
      el.onload = () => {
        const data = el[field]
        el.remove()
        if (data == null) reject(Error('本地数据格式无效。文件 ' + url))
        else resolve(data)
      }
      document.head.append(el)
    })
  }
  function modeLinks(key = '', prefix = '') {
    const items = sections.filter(([mode]) => {
      if (!key) return true
      if (mode === 'replay') return key === 'p7-simulation-evidence'
      if (mode === 'bode') return key === 'current-loop' || key === 'fmi-host' || key === 'p1-evidence'
      if (mode === 'overlay' || mode === 'fft') return temporal.some((t) => t.id === key)
      if (mode === 'map') return D.science.maps.some((d) => d.key === key)
      return D.science.fields.some(
        (d) => d.key === key && (mode === 'magnetic' ? d.family === 'magnetic' : d.family !== 'magnetic'),
      )
    })
    return items.length
      ? '<div class="analysis-links">' +
          prefix +
          items
            .map(
              ([mode, label]) =>
                '<a href="#analysis/' +
                mode +
                (key && mode !== 'bode' && mode !== 'replay' ? '/' + key : '') +
                '">' +
                (key && mode === 'bode' ? '独立 Bode 基准' : label) +
                ' ↗</a>',
            )
            .join('') +
          '</div>'
      : ''
  }
  function stageLinks(i) {
    const routes = [
      [
        ['overlay/delay', '执行延迟对比'],
        ['overlay/tune', '电流环验收'],
      ],
      [
        ['magnetic', '电机磁场'],
        ['replay', '运行状态回放'],
        ['map/motor', '角度磁图'],
        ['map', '外部点表'],
        ['thermal', '温度云图'],
      ],
      [
        ['overlay/step', 'PI 与 Hu'],
        ['overlay/loaded', '带载策略'],
        ['replay', '算法同步回放'],
        ['bode', '开环 Bode'],
        ['fft/tone', '注入频谱'],
      ],
      [
        ['overlay/host', 'FMPy / Simulink 对照'],
        ['fft/host', '宿主频谱'],
      ],
      [
        ['overlay/tune', '初始与修复'],
        ['overlay/cross', '电感偏差'],
      ],
      [
        ['bode/tone', '双轴扫频'],
        ['overlay/rom', 'FE / ROM 反馈'],
        ['thermal', '温升差'],
      ],
      [
        ['overlay/drive', '多速率仿真'],
        ['overlay/loaded', '带载反转'],
        ['replay/direction', '工况同步回放'],
        ['thermal', '定子热场'],
        ['magnetic', '原生场解'],
      ],
      [['overlay/drive', '多速率控制轨迹']],
    ]
    return (
      '<div class="analysis-links">' +
      routes[i].map(([href, t]) => '<a href="#analysis/' + href + '">' + t + ' ↗</a>').join('') +
      '</div>'
    )
  }
  function revisionLinks(p) {
    const routes = {
      102: [
        ctl.commits.hu,
        [
          ['overlay/step', '时域'],
          ['bode/paper', 'Bode'],
        ],
      ],
      112: [
        ctl.commits.sfra,
        [
          ['bode/tone', '扫频'],
          ['fft/tone', 'FFT'],
        ],
      ],
      118: [
        publicMotor.commit,
        [
          ['overlay/loaded', '带载'],
          ['replay', '联动回放'],
          ['magnetic', '二维磁场'],
          ['map/motor', '磁图'],
        ],
      ],
    }
    const item = routes[p.n]
    return item && p.sha === item[0]
      ? '<div class="analysis-links">' +
          item[1].map(([href, t]) => '<a href="#analysis/' + href + '">' + t + ' ↗</a>').join('') +
          '</div>'
      : ''
  }
  function open(mode, target) {
    epoch++
    if (!sections.some((s) => s[0] === mode)) mode = 'overlay'
    $('heading').textContent = '实验对比与分析'
    $('subtitle').textContent =
      '离线仿真与归档数据　·　' + sections.find((s) => s[0] === mode)[1] + '　·　来源、工况及单位随图导出'
    $('content').innerHTML =
      '<div class="lab-tabs" aria-label="选择分析视图">' +
      sections
        .map(
          ([id, label, path]) =>
            '<a href="#analysis/' +
            id +
            '" ' +
            (mode === id ? 'aria-current="page"' : '') +
            '><svg viewBox="0 0 33 25" aria-hidden="true"><path d="' +
            path +
            '" stroke="currentColor" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>' +
            label +
            '</a>',
        )
        .join('') +
      '</div><div class="lab-body" id="lab"><article id="labOptions"></article><div id="labOutput"></div></div>'
    if (mode === 'fft' || mode === 'overlay') timeView(mode, target)
    else if (mode === 'bode') bodeView(target)
    else if (mode === 'map') mapView(target)
    else if (mode === 'replay') replay.open(target)
    else fieldView(mode, target)
  }
  /*PLOTS*/
  /*TIME_VIEWS*/
  /*BODE_VIEW*/
  /*FIELD_VIEWS*/
  /*MAP_VIEW*/
  /*REPLAY_VIEW*/
  window.OEALCompareData.init({ctl,publicMotor,readSignal})
  return { open, modeLinks, stageLinks, revisionLinks, experimentActions, stopReplay: replay.close }
})()
