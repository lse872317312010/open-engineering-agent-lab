const fs=require('node:fs'),assert=require('node:assert/strict')
global.window={}
const motor=JSON.parse(fs.readFileSync(require('node:path').join(__dirname,'data/motor.json')))
require('./compare-data.js')
const api=window.OEALCompareData.init({ctl:{steps:[]},publicMotor:motor})
;(async()=>{
 let count=0
 for(const c of api.cases)for(const id of c.algorithms){
   const rec=await api.probes(c,id)
   const row=await api.channels(rec,'t_s')
   const r=row.raw
   assert(row.iq_reference_a && row.id_a && row.oldxd)
   if(c.kind==='locked'){
     for(let i=0;i<row.t.length;i++){
       const j=i-i%2+1
       assert.equal(r.word_tick[j],r.tick[i])
       assert.equal(r.word_slot[j],1)
       assert.equal(row.u1q[i],r.request_q_v[j])
       if(j+1<row.t.length){
         assert.equal(r.word_tick[j+1],r.tick[i])
         assert.equal(r.word_slot[j+1],2)
         assert.equal(row.u2q[i],r.request_q_v[j+1])
       }else assert(Number.isNaN(row.u2q[i]))
     }
   }else{
     const h=await api.channels(rec,'half_t_s')
     assert(h.alpha && h.betaV)
     for(let i=0;i<row.t.length;i++)for(const axis of 'abc'){
       assert.equal(row['pwm1'+axis][i],h['compare_'+axis][2*i+1])
       if(i)assert.equal(row['pwm2'+axis][i-1],h['compare_'+axis][2*i])
     }
   }
   count++
 }
 assert.equal(count,100)
 console.log('Verified command and latch alignment for',count,'motor records')
})()
