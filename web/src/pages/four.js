// Compare policies on one clock. An interrupted line can never borrow a later value.
function gateCredit(){
  return `<p>參考 ${link('WAGF','https://github.com/WenyuChiou/WAGF')} 的把關方式。這裡執行本機數值檢查（local_numeric_precondition），用同一條上限分辨能否通過。通用的 WAGF 代理流程不能直接接進這套離線題庫。</p>`
}
function gateTrail(branch=policy){
  const records=branch.arms.gate.records
  const scope=branch===week?'那一週':'大旱'
  const returned=records.filter(r=>r.rejected.length)
  const history=!records.length?'還沒有紀錄。':
    returned.length===0?'這次沒有任何答案被退回。':
      `${records.length} 次決定裡，程式共退回 ${records.reduce((n,r)=>n+r.rejected.length,0)} 次。`
  return `<h2>水閘前，多一道檢查。</h2>
    <ol class="process"><li>和「要遵守」用同一套問法。若前一次放水不同，這次看到的蓄水就可能不同。題目完全相同才沿用原答。</li>
      <li>如果放太多，程式說明超過多少，連原答一起留下。</li>
      <li>有額度才請它改。仍過不了，就明寫這次由程式決定。</li></ol>
    <p>${scope}的「有把關」${badge()}　${history} ${sample?'離線演練沒有呼叫模型。':'每一題只問了一次。'}退回後帶著原因的改答另記。</p>
    ${gateCredit()}`
}
function failureList(key,arm){
  const bad=arm.records.filter(r=>r.failure||r.rule_check.decided_by!=='model'||r.status!=='locked')
  const paused=arm.stopped?`<p>${armName(key)} AI 跑到這裡。${esc(arm.stopped)} 起沒有下一筆決定，水面留在最後有資料的那天。</p>`:''
  return paused+(bad.length?bad.map(r=>`<p>${armName(key)} · ${esc(r.period.from)}　${decisionStatus(r)||'沒有可比較的模型回答。'}${badge()}</p>`).join(''):'')
}
function allStats(){
  if(sample)return '<p>？　示意中。四個小畫面只用來試走時間軸，不能拿來比較哪一種管法比較省水。</p>'
  const fields=['管法','末日剩水（萬 m³）','總少供（萬 m³）','有效日少供（萬 m³）','平均缺水率平方','退回','程式代決','有效日']
  const list=arms.map(([key,name])=>{
    const a=policy.arms[key],v=a.stats
    return [name,a.stopped?'未完成':fmt(v.remaining),fmt(v.total_shortage),fmt(v.shortage),
      fmt(v.mean_squared_shortage,5),v.rejected,v.code,v.valid_days]
  })
  const flood=policy.baselines.rule.filter(r=>r.flood).map(d=>d.date)
  return rows(fields,list)+`<p>少供只算計畫用水減去實放的正值。有效日排除決定失敗和日均進水達 1,000 cms 的日子。先把每天少供的比例平方，再對有效日取平均。總量與最後剩水一起看。</p>
     <p>高進水日另列　${flood.length?flood.map(esc).join('、'):'本期沒有'}。日資料看不出防洪好壞。</p>`
}
function incompleteArms(){
  return arms.some(([key])=>policy.arms[key].stopped||!policy.arms[key].days.length)
}
function comparisonQuestion(){
  if(sample)return '怎麼看這四格？'
  return incompleteArms()?'這次能比到哪裡？':'你猜哪一個先見底？'
}
function summaryArms(){
  if(sample)return '拖動日期，四格會一起往前走。水尺短線是起點，水面越低，剩下的水越少。這裡用樣本示範，不能判定誰先見底。'
  const lines=arms.map(([key])=>policy.arms[key])
  if(incompleteArms()){
    const last=lines.map(a=>a.days.at(-1)?.date)
    const until=last.every(Boolean)?'四格都有紀錄的最後一天是 '+dated(last.sort()[0])+'。':'四格沒有共同的紀錄日。'
    return '有的決定停在半路。'+until
  }
  const highestGap=Math.max(...lines[0].days.map((_,i)=>{
    const r=lines.map(a=>a.days[i].end/a.days[i].capacity)
    return Math.max(...r)-Math.min(...r)
  }))
  const close=highestGap<.01?'規則怎麼給，這一次幾乎沒差。每天的蓄水率都相差不到一個百分點。':''
  const firstDry=lines.map((a,i)=>[arms[i][1],a.days.find(r=>r.end<1e-8)?.date]).filter(r=>r[1]).sort((a,b)=>a[1].localeCompare(b[1]))
  if(!firstDry.length)return '走完這場大旱，四格都沒有見底。'+close
  const first=firstDry[0][1]
  return dated(first)+'，'+firstDry.filter(r=>r[1]===first).map(r=>r[0]).join('、')+' 先用完有效蓄水。'+close
}
function quartetLabels(){
  return `<div class="quartet">${arms.map(([key,title,note],i)=>`<div class="quarter" data-arm="${key}">
    <b><span>0${i+1}</span> ${title}</b><small>${note}</small>
    <div class="shaft" aria-hidden="true"><i></i><em></em></div>
    <div class="arm-reading"></div>
  </div>`).join('')}</div>`
}
function drawQuartet(i){
  const day=data.history.season[i],rain=clamp(day[2]/50)
  const Q=arms.map(([key])=>{
    const frame=document.querySelector(`[data-arm="${key}"]`)
    const a=policy.arms[key],row=a.days[i],point=row||a.days.at(-1)
    const ratio=point?point.end/point.capacity:0
    const first=a.days[0],initial=first?first.start/first.capacity:0
    frame.querySelector('.shaft').hidden=!point
    frame.querySelector('i').style.height=ratio*100+'%'
    frame.querySelector('em').style.bottom=initial*100+'%'
    const current=a.records.find(rec=>rec.period.from<=day[0]&&day[0]<=rec.period.to)
    const state=!row?'AI 跑到這裡':row.failed?'模型失敗':current&&current.rule_check.decided_by!=='model'?'程式代決':''
    const number=sample?'？ 示意':point?'剩 '+fmt(ratio*10,2)+' 成':'沒有資料'
    const notes=sample?'':point?`少供 ${fmt(point.shortage)} 萬 m³　退回 ${a.records.filter(r=>r.period.from<=point.date).reduce((n,r)=>n+r.rejected.length,0)} 次`:''
    frame.querySelector('.arm-reading').innerHTML=`<strong>${number}</strong><small>${state||notes}</small>`
    frame.classList.toggle('paused',!row)
    return {...world(ratio,row?.applied||0,'ai',row?.demand?row.applied/row.demand:0),
      reference:initial,rain:row?rain:0}
  })
  const narrow=$('land').clientWidth/$('land').clientHeight<1
  const camera=viewFor('',narrow?.66:1.4)
  camera.oy=narrow?-.08:-.06
  camera.yaw=-1.04+i*.00088
  camera.d=narrow?8:6.7
  stage.set({Q,rain,dry:clamp(.88-rain),camera})
}
function four(){
  mount('four',`<div class="question four-title">
     <h1>同一個 AI，四種管法。</h1>
     <p>同一場雨，只改規則怎麼給。${sample?'示意 · 水面用樣本推演。':'每一題只問了一次。'}</p>
   </div>
   <div class="console timeline">
     <div class="date-stamp">${calendarTitle()}<small>水尺短線是起點</small></div>
     ${dateBar('四座山谷一起走')}
   </div>`,
   `<div class="next">${pill(comparisonQuestion(),'reveal-arms',true,'aria-controls="peek" aria-expanded="false"')}${pill('看一次判斷紀錄','go-log')}${pill('回到大旱','go-drought')}</div>
    <div id="peek" hidden></div>
    <p>${sample?'這裡用樣本演示四種管法。':'每一題只問了一次。四種管法都沿用同一個模型。'}44 週有 10 個事先定好的決定日，只在那天檢查規線，中間即使跨過另一條線也不會再問。其他日子由程式逐日計算，水不夠就只放得出手上有的。</p>
    ${gateTrail()}
    ${catalog('看數字',curveChart()+comparisonCharts()+allStats())}
    ${catalog('哪些決定缺了，或由程式接手',arms.map(([key])=>failureList(key,policy.arms[key])).join('')||'沒有這類紀錄。')}
    ${footnote()}`)
  $('marks').innerHTML=quartetLabels()
  clockDays(drawQuartet,indexOfDay('2021-05-25'))
  charts($('below'))
}
actions['reveal-arms']=el=>{
  const title=$('peek')
  title.hidden=!title.hidden
  title.textContent=summaryArms()
  title.setAttribute('role','status')
  el.textContent=title.hidden?comparisonQuestion():'收起來'
  el.setAttribute('aria-expanded',String(!title.hidden))
}
