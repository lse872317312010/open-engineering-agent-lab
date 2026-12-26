// Browser implementation of the exact linear half-period plant in
// benchmarks/reproduce_hu_fscd.py (OEAL main, e187fce). Only use in the
// unsaturated SPMSM domain. Reject an out-of-domain pair together.
;window.OEALStep = (() => {
  const add = ([x,y],[u,v]) => [x+u,y+v]
  const scale = ([x,y],q) => [x*q,y*q]
  const sub = (a,b) => add(a,scale(b,-1))
  const mul = ([x,y],[u,v]) => [x*u-y*v,x*v+y*u]
  const conj = ([x,y]) => [x,-y]
  const norm = ([x,y]) => x*x+y*y
  const div = (a,b) => scale(mul(a,conj(b)),1/norm(b))
  const zero = [0,0], Ts = 50e-6, h = Ts/2, R = .3, L = .0008
  function defaults(c) {
    // Matched at the first nominal q-axis -3 dB crossing for each archived speed.
    const tune = c.hz < 500 ? 7939.6099588278885 : 9716.954203538116
    return {kp:L*tune,ki:R*tune,k:.4,amplitude:.25,kind:'step',start:5,end:80,frequency:500}
  }
  function reference(p,i) {
    if (i < p.start) return 0
    if (p.kind === 'sine') return p.amplitude*Math.sin(2*Math.PI*p.frequency*(i-p.start)*Ts)
    if (i >= p.end && p.kind==='pulse') return 0
    if (i >= p.end && p.kind==='reverse') return -p.amplitude
    return p.amplitude
  }
  function solve(c,p,algorithm,probe=false) {
    if (c.kind!=='step' || !['pi','hu_dual'].includes(algorithm)) throw Error('该模型没有可用的在线求解器。')
    const w = 2*Math.PI*c.hz
    function plant(l) {
      const decay=-R/l, rot=[Math.cos(w*h),-Math.sin(w*h)]
      const G=scale(rot,Math.exp(decay*h)), H=scale(rot,Math.expm1(decay*h)/decay)
      const emf=mul(div(sub(G,[1,0]),[decay,-w]),[0,w*.003])
      return {G,H,emf}
    }
    const {G,H,emf}=plant(L*c.scale), model=plant(L)
    const equilibrium=div(emf,H), ng=mul(model.G,model.G)
    const a=conj(model.H), b=conj(mul(model.G,model.H))
    let current=zero, integral=zero, lastError=zero, v=zero, queued=equilibrium
    const data={t:[],iq_a:[],id_a:[],iq_reference_a:[]}
    function record(key,pair) {
      if(!probe)return
      for(const [i,axis] of ['d','q'].entries()) (data[key+axis]??=[]).push(pair[i])
    }
    for(let i=0;i<160;i++){
      const q=reference(p,i), error=sub([0,q],current)
      data.t.push(i*Ts)
      data.iq_a.push(current[1])
      data.id_a.push(current[0])
      data.iq_reference_a.push(q)
      let first,second
      record('eq',equilibrium)
      record('carry',queued)
      if(algorithm==='pi'){
        record('oldz',integral)
        record('prop',scale(error,p.kp))
        record('cross',mul([0,w*L],current))
        integral=add(integral,scale(error,p.ki*Ts))
        record('z',integral)
        first=second=add(add(equilibrium,mul([0,w*L],current)),add(integral,scale(error,p.kp)))
      } else {
        const next=add(v,scale(sub(error,mul(ng,lastError)),p.k*L/norm(add(a,b))))
        first=add(equilibrium,add(mul(scale(a,2),next),mul(sub(b,a),v)))
        second=add(equilibrium,mul(add(a,b),next))
        record('prev',lastError)
        record('oldx',scale(v,Ts))
        record('x',scale(next,Ts))
        v=next
        lastError=error
      }
      if(!(norm(second)<=48*48/3)) throw Error('指令超出 48 V 线性调制范围，请减小增益或幅值。')
      record('u1',first)
      record('u2',second)
      if(probe)(data.margin??=[]).push(48/Math.sqrt(3)-Math.sqrt(Math.max(norm(first),norm(second))))
      for(const u of [queued,first]){
        if(!(norm(u)<=48*48/3)) throw Error('指令超出 48 V 线性调制范围。请减小激励幅值或控制增益。')
        current=add(mul(G,current),scale(sub(mul(H,u),emf),1/(L*c.scale)))
      }
      record('next',current)
      queued=second
    }
    return data
  }
  return {defaults,reference,solve}
})()
