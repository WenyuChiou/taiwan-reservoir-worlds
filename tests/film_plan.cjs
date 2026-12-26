// Exercise the edit decisions without a canvas, video or model.
const {strict: assert}=require('node:assert')
const {plan,entry,cuts,fps,titleFor}=require('../scripts/footage.js')
assert.deepEqual(cuts,[0,3,8,14,20,26,30])
assert.equal(fps,24)
const may=266
const frames=Array.from({length:720},(_,i)=>plan(i,may))
for(let j=0;j<6;j++){
  const f=frames.filter(r=>r.shot===j)
  assert.equal(f.length,(cuts[j+1]-cuts[j])*fps)
  assert.equal(f[0].time,0)
}
for(const i of [-1,1.1,720])assert.throws(()=>plan(i,may))
assert.throws(()=>plan(0,-1))
const last=frames[8*fps-1]
assert.deepEqual(last.answers,[1,0,1])
assert.equal(last.amount,159)
assert.equal(last.amount,last.pick)
const reveal=frames.filter(r=>r.shot===2)
assert(reveal.every(r=>r.reveal[0]>=r.reveal[1]&&r.reveal[1]>=r.reveal[2]))
assert.deepEqual(reveal.at(-1).reveal,[1,1,1])
assert.deepEqual([...new Set(frames.filter(r=>r.shot===3).map(r=>r.weekDay))],[0,1,2,3,4,5,6])
const run=frames.filter(r=>r.shot===4)
assert.equal(run[0].day,0)
assert.deepEqual([...new Set(run.map(f=>Math.floor(f.day/7)))],Array.from({length:44},(_,i)=>i))
assert.equal(run.at(-25).day,307)
assert(run.slice(-24).every(r=>r.end&&r.day===may))
assert.deepEqual(entry({days:[]},0),{state:'停止推演',row:null})
const row={date:'2021-05-25',capacity:10,end:0}
const labeled=by=>entry({days:[row],records:[
  {period:{from:row.date,to:row.date},rule_check:{decided_by:by}}
]},0)
assert.equal(labeled('model').state,'AI 決定')
assert.equal(labeled('code_after_rejection').state,'程式代決')
assert.equal(labeled('code_no_calls_left').state,'程式代決')
assert.match(labeled('failed').state,/失敗/)
const stopped=entry({days:[]},0)
assert.match(titleFor([stopped,labeled('failed'),labeled('code_after_rejection'),stopped]),/無 AI/)
assert.match(titleFor([stopped,labeled('model'),labeled('code_after_rejection'),stopped]),/同一個 AI/)
assert.throws(()=>labeled('unknown'))
assert.throws(()=>entry({days:[row],records:[]},0))
console.log('720 edit steps checked without rendering')
