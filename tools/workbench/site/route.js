let activeReport = 0
function closeReport() {
  activeReport++
  $('reportBody').replaceChildren()
  $('reportInfo').textContent = ''
}
$('reportDialog').onclose = closeReport
async function showArchive(entry) {
  const dialog = $('reportDialog')
  const info = $('reportInfo')
  const stamp = ++activeReport
  $('reportBody').replaceChildren()
  $('reportTitle').textContent = entry.title
  info.textContent = '正在载入并校验专题报告…'
  if (!dialog.open) dialog.showModal()
  try {
    const report = await OEALData.readText(entry.report)
    if (!dialog.open || stamp !== activeReport) return
    const frame = document.createElement('iframe')
    frame.title = entry.title + ' · 报告归档'
    frame.setAttribute('sandbox', 'allow-scripts')
    frame.referrerPolicy = 'no-referrer'
    frame.srcdoc = report
    $('reportBody').replaceChildren(frame)
    info.textContent = '报告归档 · 外部链接与附件下载已停用。关闭报告后可选择数据表、下载 CSV 并进行对比。'
  } catch (error) {
    if (!dialog.open || stamp !== activeReport) return
    info.textContent = error.message
    const retry = document.createElement('button')
    retry.textContent = '重新载入'
    retry.onclick = () => showArchive(entry)
    $('reportBody').append(retry)
  }
}

function moduleBoard() {
  $('heading').textContent = '模块进展'
  $('subtitle').textContent = '2026-12-20 工程快照　·　主线 ' + D.main.slice(0, 7) + '　·　研究分支的验证结果仅对应标注版本'
  $('content').innerHTML =
    '<div class="grid phase-grid">' +
    modules.map(([title, area, status, scope, note, path], i) =>
      '<article><div class="row"><h2>' + esc(title) + '</h2>' +
      tag(status, status === '已有基线' ? 'green' : 'gold') +
      '</div><p class="muted">' + esc(area) + ' · ' + esc(scope) +
      '</p><p>' + esc(note) + '</p>' +
      Lab.stageLinks(i) + '<div class="row phase-footer"><a href="#results/' + (i+1) +
      '">检索 ' + related(i).length + ' 项结果 →</a>' +
      '<a target="_blank" rel="noopener" href="' + repo + 'blob/' + D.main + '/' + path + '">查看依据 ↗</a></div></article>'
    ).join('') + '</div>'
}

function route() {
  Lab.stopReplay()
  window.OEALWorkspace.stop()
  if ($('reportDialog').open) $('reportDialog').close()
  const [page, id, target] = location.hash.slice(1).split('/')
  const section = !page ? 'compare' : ['compare','model','overview','signals','results'].includes(page) ? page : 'analysis'
  const current = section === 'analysis' ? (['bode','fft'].includes(id) ? 'frequency' : id==='overlay' ? 'results' : 'physics') : section
  document.querySelectorAll('nav [data-page]').forEach(a => {
    if (a.dataset.page === current) a.setAttribute('aria-current', 'page')
    else a.removeAttribute('aria-current')
  })
  if (section === 'compare' || section === 'model') {
    window.OEALWorkspace.open(section)
  } else if (section === 'overview') {
    moduleBoard()
  } else if (section === 'signals') {
    $('heading').textContent = '跨宿主波形'
    $('subtitle').textContent = 'FMPy / Simulink　·　同一 FMU 的电流、轴转矩与执行延迟'
    $('content').innerHTML = '<article id="chart"></article>'
    chart()
  } else if (section === 'results') {
    $('heading').textContent = '实验结果'
    $('subtitle').textContent = '41 份专题报告 · 13 组补充实验 · ' + experiments.flatMap(e=>e.series.filter(isChart)).length + ' 张在线数据表 · 按归档版本展示'
    reportLibrary(id && (experiments.some(e=>e.key===id) || /^[1-8]$/.test(id)) ? id : '')
    const record = experiments.find(e=>e.key===id)
    if (record) {
      for (const [file] of record.series.filter(r=>!isChart(r))) {
        const row = document.createElement('article')
        const title = document.createElement('h3')
        title.textContent = '原始记录 · ' + file
        const description = document.createElement('p')
        description.textContent = '此表未标明两个可确认物理量与单位的字段，仅提供原始记录。'
        const button = document.createElement('button')
        button.textContent = '下载原始 CSV'
        button.onclick = async () => {
          button.disabled = true
          try {
            const text = await csvText(record, file)
            downloadText(file.split('/').pop(),text,'text/csv;charset=utf-8')
          } catch(err) { description.textContent = err.message }
          finally { button.disabled = false }
        }
        row.append(title,description,button)
        $('content').append(row)
      }
    }
  } else {
    Lab.open(id || 'replay', target)
  }
  document.title = $('heading').textContent + ' · OEAL 电机建模工作台'
  window.scrollTo(0, 0)
}

$('guideOpen').onclick = () => $('guideDialog').showModal()
window.onhashchange = route
route()
