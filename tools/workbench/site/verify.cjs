// Exercise the Site's own decoder against its content-addressed files, without a network.
'use strict'
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const { inflateSync } = require('node:zlib')
const root = path.resolve(__dirname, '../../../outputs')
const site = path.join(root, 'workbench-site')
const data = path.resolve(__dirname, '../data')
const bundle = fs.readFileSync(path.join(site, 'assets/linked-analysis.js'), 'utf8')
const manifest = JSON.parse(bundle.match(/^const manifest = (.+)$/m)[1])
const used = new Set()
const load = async (url) => {
  assert.equal(url.origin, 'https://workbench.test')
  assert.match(url.pathname, /^\/assets\/linked\/[\da-f]{64}\.bin$/)
  used.add(path.basename(url.pathname))
  return new Response(fs.readFileSync(path.join(site, url.pathname)))
}
const src = fs.readFileSync(path.join(__dirname, 'loader.js'), 'utf8')
assert.ok(bundle.startsWith(src))
const loader = new Function('document', 'fetch', src + '\nreturn OEALData')(
  { baseURI: 'https://workbench.test/workbench.html' }, load
)

async function verify() {
  const doc = JSON.parse(await loader.readText(manifest))
  assert.equal(doc.catalog.length, 54)
  assert.equal(doc.replay.cases.length, 52)
  assert.equal(doc.replay.n, 285)
  assert.equal(doc.replay.dt, 0.00005)
  const payload = (file) => JSON.parse(fs.readFileSync(path.join(data, file + '.json')))
  const original = payload('embedded')
  for (const name of ['motor', 'traces', 'replay', 'replay-magnetic']) {
    const {embedded, ...model} = payload(name)
    Object.assign(original, embedded)
    assert.deepEqual(doc[name === 'replay-magnetic' ? 'induction' : name], model)
  }
  assert.equal(Object.keys(doc.embedded).length, Object.keys(original).length)
  for (const [id, columns] of Object.entries(original)) {
    const decoded = await loader.arrays(doc.embedded[id])
    assert.deepEqual(Object.keys(decoded), Object.keys(columns))
    for (const [key, encoded] of Object.entries(columns)) {
      const view = decoded[key]
      const bytes = Buffer.from(view.buffer, view.byteOffset, view.byteLength)
      assert.ok(bytes.equals(inflateSync(Buffer.from(encoded, 'base64'))), id + '/' + key)
    }
  }
  let reports = 0, tables = 0
  for (const experiment of doc.catalog) {
    if (experiment.template) {
      const html = await loader.readText(experiment.report)
      assert.ok(html.includes("default-src 'none'") && html.length > 2000, experiment.key)
      reports++
    }
    assert.equal(experiment.series.length, experiment.totalCSV)
    for (const [file, head] of experiment.series) {
      const raw = await loader.readText(experiment.csv[file])
      const name = path.join(root, 'workbench-results', experiment.key, file)
      assert.ok(raw === fs.readFileSync(name, 'utf8'), 'Changed CSV ' + name)
      const script = fs.readFileSync(name + '.js', 'utf8').trim()
      const prefix = 'document.currentScript.rows = '
      assert.ok(script.startsWith(prefix) && script.endsWith(';'), name)
      const reference = JSON.parse(script.slice(prefix.length, -1))
      const normalized = loader.normalizeCSV(experiment.formats[file], head, raw)
      const clean = (text) => text.trimEnd().replace(/\r\n/g, '\n')
      assert.ok(clean(normalized) === clean(reference), 'Chart rows differ for ' + name)
      tables++
    }
  }
  assert.equal(tables, 681)
  assert.equal(reports, 41)
  assert.deepEqual(used, new Set(fs.readdirSync(path.join(site, 'assets/linked'))))
  console.log('Site round trip:', {reports, tables, arrays: Object.keys(original).length,
    blocks: used.size})
}
verify().catch((err) => { console.error(err.stack.slice(0, 1500)); process.exitCode = 1 })
