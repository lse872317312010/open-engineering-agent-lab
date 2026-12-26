/* Same-origin data only. Validate the complete encoded payload before inflating. */
const OEALData = (() => {
  const untangle = async (bytes) => {
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))
    return new Response(stream).arrayBuffer()
  }

  async function checked(meta) {
    if (!meta || !/^[0-9a-f]{64}$/.test(meta.sha)) throw Error('当前版本没有该记录。')
    if (!globalThis.crypto?.subtle || typeof DecompressionStream !== 'function') {
      throw Error('请通过 HTTPS 使用支持流式解压的新版浏览器。')
    }
    const url = new URL('./assets/linked/' + meta.sha + '.bin', document.baseURI)
    let last
    for (let i = 0; i < 2; ++i) {
      try {
        const response = await fetch(url, {
          cache: i ? 'reload' : 'default',
          mode: 'same-origin',
          credentials: 'same-origin',
          signal: AbortSignal.timeout(45000),
        })
        if (!response.ok) throw Error('HTTP ' + response.status)
        const data = await response.arrayBuffer()
        if (data.byteLength !== meta.size) throw Error('数据长度不符')
        const hash = await crypto.subtle.digest('SHA-256', data)
        const actual = Array.from(new Uint8Array(hash), (v) => v.toString(16).padStart(2, '0')).join('')
        if (actual !== meta.sha) throw Error('SHA-256 校验失败')
        return data
      } catch (err) {
        last = err
      }
    }
    throw Error('实验数据加载失败。请检查网络后重试。' + (last?.message || ''))
  }

  async function readText(meta) {
    const parts = await Promise.all((Array.isArray(meta) ? meta : [meta]).map(checked))
    const bytes = parts.length === 1 ? parts[0] : await new Blob(parts).arrayBuffer()
    return new TextDecoder('utf-8', {fatal:true, ignoreBOM:true}).decode(await untangle(bytes))
  }

  function normalizeCSV(format, head, raw) {
    const text = raw.replace(/^\uFEFF/, '')
    if (format === 'headerless') return head.join(',') + '\n' + text
    if (format === 'indexed') {
      return head.join(',') + '\n' + text.trimEnd().split(/\r?\n/).slice(1)
        .map((v,i) => String(i+1) + ',' + v).join('\n')
    }
    return text
  }

  async function arrays(meta) {
    const raw = await checked(meta)
    const result = {}
    let offset = 0
    for (const [key, size] of meta.columns) {
      const buffer = await untangle(new Uint8Array(raw, offset, size))
      const Type = ['tri','edges'].includes(key) ? Uint32Array
        : key.endsWith('F32') ? Float32Array : key.endsWith('I16') ? Int16Array : Float64Array
      result[key] = new Type(buffer)
      offset += size
    }
    if (offset !== raw.byteLength) throw Error('数组长度不匹配。')
    return result
  }
  return { arrays, readText, normalizeCSV }
})()
