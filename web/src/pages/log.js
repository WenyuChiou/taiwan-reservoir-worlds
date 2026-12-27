// Only replay the recorded explanation. The replay clock is independent of provider time.
const optionName={less:'放少一點',full:'照計畫',own:'自己挑的'}
const checkName={schema_ok:'格式正確',feasible:'三個方案都在水量範圍內',
  less_is_less:'少放比計畫少，三個方案也不同',numbers_found:'理由裡的數字能找到出處',
  text_ok:'文字完整，沒有英文欄位名'}
const stageNames=['讀資料','比三個選項','寫下理由','最重要的資料','規則檢查','最沒把握的事','其他檢查','鎖定','揭曉']
function logClock(iso){
  if(!iso)return '沒有紀錄'
  return new Date(iso).toISOString().replace('T',' ').slice(0,19)+' UTC'
}
function tracedNumber(text){
  return String(text??'').split(/(-?\d+(?:[.,]\d+)*)/).map((v,i)=>i%2?`<mark>${v}</mark>`:esc(v)).join('')
}
function labelOf(k){
  const unit={farm:'農業',public:'公共',total:'合計'}
  return unit[k]||k
}
function readable(value,digits=4){
  if(Array.isArray(value))return value.map(v=>readable(v,digits)).join('、')
  if(value&&typeof value==='object')return Object.entries(value).map(([k,v])=>labelOf(k)+' '+readable(v,digits)).join('、')
  return Number.isFinite(value)?fmt(value,digits):String(value??'—')
}
function recordInput(r,k){
  return r.input.fields.find(v=>v.name===k)
}
function demandValue(f){
  const d=f.value
  return d.total??(d.public+d.farm)
}
function periodSteps(r){
  const branch=r.scenario.key==='choose_2021_05_25'?week:policy
  const arm=branch.arms[r.scenario.arm]
  const days=arm.days.filter(x=>x.date>=r.period.from&&x.date<=r.period.to)
  return {days,branch,arm}
}
function humanRelease(r){
  const {branch}=periodSteps(r)
  const offered=branch===week?week.comparison?.days:policy.comparison
  if(!offered)return null
  const start=branch===week?0:indexOfDay(r.period.from,-1)
  if(start<0)return null
  const slice=offered.slice(start,start+r.period.days)
  if(slice.length!==r.period.days||slice.some(v=>!Number.isFinite(v?.release)))return null
  return slice.reduce((a,d)=>a+d.release,0)/slice.length
}
function lockedBy(r){
  if(r.status==='model_failed')return '模型失敗，沿用備案'
  const by=r.rule_check.decided_by
  if(by==='model')return r.rejected.length?'AI 改答':'AI 選擇'
  if(by==='code_no_calls_left')return '額度有限，程式決定'
  return '程式代為決定'
}
function fieldsTable(r) {
  return rows(['資料','採用值','題目上的值','單位','依據','截至'],r.input.fields.map(f=>
    [f.label_zh,readable(f.value),readable(f.masked),f.unit.replace('萬立方公尺','萬 m³'),f.source_zh,dated(f.observed_at)]))
}
function inputHighlights(r) {
  return ['storage_now','planned_demand_per_day','expected_inflow_per_day'].map(k=>{
    const field=recordInput(r,k)
    if(!field)return '<li>缺少輸入</li>'
    const value=k==='planned_demand_per_day'?demandValue(field):field.value
    return `<li><span>${esc(field.label_zh)}</span><strong>${fmt(value)}</strong></li>`
  }).join('')
}
function optionsAt(r) {
  const picked=r.answer?.chosen
  if(!picked)return '<p>沒有收到可以比較的三個選項。</p>'
  const computer=r.rule_check.decided_by!=='model'
  return `<div class="choices3">${Object.entries(optionName).map(([key,title])=>{
    const c=r.checks.computed[key]
    const choice=key===picked
    return `<div class="candidate ${choice?'chosen':''}"><small>${title}</small><b>${fmt(c.release_per_day)}</b>
      <span>${choice?computer?'原答選這個':r.rejected.length?'AI 改答':'AI 選這個':'每天'}</span>
      <p>${esc(c.downside_zh)}</p>
      <small>期末估計　${fmt(c.projected_end)}<br>${zoneNames[c.zone]||'無法試算'}</small></div>`
  }).join('')}</div>`
}
function importantInputs(r) {
  const selected=r.answer?.inputs_used||[]
  if(!selected.length)return '<p>沒有提供欄位。</p>'
  return `<ul class="facts-read">${selected.map(key=>{
    const f=recordInput(r,key)
    return f?`<li><span>${esc(f.label_zh)}</span><strong>${esc(readable(f.value,1))}</strong></li>`:
       '<li>它提到的欄位不在輸入內。</li>'
  }).join('')}</ul>`
}
function rejectionList(r,verbose=false){
  if(!r.rejected.length)return ''
  return r.rejected.map((attempt,i)=>`<div class="rejection">
    <strong>${i===0?'原答':'改答 '+i}退回　每天 ${fmt(attempt.release_per_day)} 萬 m³</strong>
    <p>${esc(attempt.reason_zh)}</p>
    ${verbose?`<p>回答理由　${tracedNumber(attempt.answer?.reason_zh||'沒有說明')}</p>
    <p>收到時間　${logClock(attempt.at)}</p>
    ${catalog('展開原答與退回訊息',rawView({answer:attempt.answer,notice:attempt.reason}))}`:' '}</div>`).join('')
}
function ruleSummary(r,verbose=false){
  const g=r.rule_check,limit=g.limit_per_day
  const applies=g.enforced?'超過上限 2% 才退回。':'這一組只記錄結果，不退回。'
  const check=Number.isFinite(limit)?`這天的每日上限是 ${fmt(limit,2)} 萬 m³。${applies}`:'這個水量區間沒有每日放水上限。'
  const result=g.ok?'符合容許範圍':'超過容許差'
  const chosen=`<div class="adopted"><strong>${lockedBy(r)}　每天 ${fmt(r.release_per_day)} 萬 m³</strong>
    <p>最後採用量${result}。${badge()}</p></div>`
  return `<p>${check}</p>${rejectionList(r,verbose)}${chosen}`
}
function rawView(object){
  return `<pre class="raw" tabindex="0">${esc(JSON.stringify(object,null,2))}</pre>`
}
function fiveChecks(r){
  if(!r.answer)return '沒有可檢查的回答。'
  const checks=r.checks
  return `<ul class="audit-five">${Object.entries(checkName).map(([key,name])=>
    `<li>${checks[key]?'✓':'未過'}　${name}</li>`).join('')}</ul>`+
    (checks.inputs_ok?'':'<p>最重要的資料欄位也有疑問。</p>')+
    (checks.unknown_numbers?.length?`<p>找不到的數字　${esc(checks.unknown_numbers.join('、'))}</p>`:'')
}
function lockText(r){
  const policyValue=r.release_per_day
  return `<p class="lock-amount">${lockedBy(r)}<br><b>${fmt(policyValue)}</b> 萬 m³／天 ${badge()}</p>
   <small>${logClock(r.locked_at)} · ${esc(r.record_sha256.slice(0,12))}…</small>`
}
function revealRecord(r) {
  const value=humanRelease(r)
  const {days}=periodSteps(r)
  const amount=days.reduce((sum,d)=>sum+d.applied,0)/days.length
  if(!Number.isFinite(value)||days.length!==r.period.days)
    return '<p>沒有完整真人對照，差值留白。</p>'
  if(r.status==='model_failed')return '<p>這次模型失敗，備案只維持水量連續，不列入比較。</p>'
  const delta=amount-value
  const who=r.rule_check.decided_by==='model'?'這條線':'程式接手後'
  const msg=fmt(value)===fmt(amount)?'兩邊顯示到小數一位相同。':
    `${who}每天${delta>0?'多':'少'}放${Math.abs(delta)<.05?'不到 0.05':' '+fmt(Math.abs(delta))} 萬 m³。`
  return `<p class="reveal-diff">${msg} ${badge()}</p>
    <div class="revealed"><span>● 真人（推估）<b>${fmt(value)}</b></span>
    <span>■ 試算 ${badge()}<b>${fmt(amount)}</b></span></div>
    <small>${days.length} 天的日均放水，已扣掉試算中想放卻放不出的水。真人含發電和洪水調節。</small>`
}
function logBody(r,k,verbose=false){
  const a=r.answer
  switch(k) {
    case 0:return `<p>資料截至 ${dated(r.input.as_of)}。</p><ul class="facts-read">${inputHighlights(r)}</ul>`+(verbose?fieldsTable(r):'<button class="text" data-act="read-input">全部輸入、來源與時間 ↗</button>')
    case 1:return optionsAt(r)
    case 2:return a?`<blockquote>「${tracedNumber(a.reason_zh)}」</blockquote>`:
        `<p>${decisionStatus(r)||'沒有可重播的理由。'}</p>`
    case 3:return importantInputs(r)
    case 4:return ruleSummary(r,verbose)
    case 5:return a?`<p>${esc(a.not_known_zh)}</p><p>${esc(a.would_change_zh)}</p>`:'<p>沒有回答。</p>'
    case 6:return fiveChecks(r)
    case 7:return lockText(r)
    case 8:return revealRecord(r)
  }
}
function replayTime(r) {
  const receipt=r.model.receipts.at(-1)
  if(sample)return '離線樣本 · 沒有發問'
  if(!receipt)return '程式備案 · 未新增請求'
  return `事先跑好 · ${dated(receipt.at.slice(0,10))} UTC`
}
function rawSteps(r) {
  const labels={input_ready:'整理輸入',reserved:'登記待送',imported:'登記回覆',checked:'檢查完成',locked:'鎖定'}
  const result=rows(['紀錄的時點','時間'],r.steps.map(o=>[labels[o.step]||o.step,logClock(o.at)]))
  const shared=r.model.receipts[0]?.status==='failed'?'兩組沿用同一筆失敗紀錄，只計一次請求。':
    '首筆沿用「要遵守」的同一筆請求紀錄。'
  return `<p>題目版本 ${esc(r.model.prompt_version)}。${r.model.cached?shared:''}
    同一題的回覆會重用。退回後若有改答，會保留兩份。整理和鎖定記的是本次重播建檔時間，可能晚於原始回覆。動畫間隔不代表模型耗時。</p>${result}`
}
function logDetails(r) {
  const {days}=periodSteps(r)
  const dry=days.filter(d=>d.unserved>0)
  const intro=`<p>${sample?'樣本紀錄。沒有向 AI 送出問題。':''}下列量以萬 m³ 計，每天的放水是萬 m³／天。水量按同一比例遮住，月份保留，地名和年份省去。理由的數字保留它在題目看到的版本，表格並列原單位。</p>
    <p>三個選項的期末試算用前七天日進水中位數，假設每天都一樣，修正量為零。鎖定後再按當年逐日入流、各日容量與下表的修正量結算。${esc(r.rule_note)}。</p>
    ${decisionStatus(r)?'<p>'+decisionStatus(r)+'</p>':''}
    ${dry.length?'<p>放不夠的日子　'+dry.map(d=>dated(d.date)).join('、')+'</p>':''}`
  return intro+stageNames.map((title,k)=>`<section class="log-section"><h3>${k+1}　${title}</h3>${logBody(r,k,true)}</section>`).join('')+
    rawSteps(r)+`<p>鎖定指紋　<code>${esc(r.record_sha256)}</code></p>`+
    rows(['日期','預定放水','可放出的水','進水','修正','日末','溢流'],days.map(d=>
      [dated(d.date),...[d.requested,d.applied,d.inflow,d.adjustment,d.end,d.spill].map(v=>fmt(v,3))]))
}
function availableDecisions(){
  return [policy,week].flatMap(branch=>arms.flatMap(([key])=>branch.arms[key].records))
}
function chooseDecision(){
  const records=availableDecisions()
  const filtered=records.filter(r=>{
    const match=app.recFilter||'all'
    return match==='all'||(match==='rejected'&&r.rejected.length)||
      (match==='code'&&r.rule_check.decided_by.startsWith('code'))||
      (match==='failed'&&r.status==='model_failed')||match===r.scenario.arm
  })
  const options=[['all','全部'],...arms,['rejected','曾退回'],['code','程式代決'],['failed','模型失敗']]
  const lines=filtered.map(r=>{
    const title=r.scenario.key==='choose_2021_05_25'?'一週':'大旱'
    const who=r.status==='model_failed'?'模型失敗':r.rule_check.decided_by.startsWith('code')?'程式接手':''
    return `<button data-act="inspect-record" data-key="${esc(r.decision_id)}">
      <span>${title}　${dated(r.period.from)}</span><b>${armName(r.scenario.arm)}</b>
      <span>${r.rejected.length?('退回 '+r.rejected.length+' 次　'):''}${who||'已鎖定'}</span></button>`
  }).join('')
  const content=`<div class="record-tabs">${options.map(([key,name])=>
    `<button type="button" data-act="record-filter" data-filter="${key}" aria-pressed="${key===(app.recFilter||'all')}">${name}</button>`).join('')}</div>
    <p>${sample?'全部是示範紀錄。':'只列出存下來的紀錄。'}有 ${filtered.length} 筆。</p>
    <div class="record-list">${lines||'<p role="status">這個條件找不到紀錄，試試「全部」。</p>'}</div>`
  if($('modal').open){
    $('modal').querySelector('.inside').innerHTML=content
    $('modal').querySelector('[aria-pressed=true]').focus()
  }else detail('選一次決定來看',content)
}
function decisionLog(){
  const records=availableDecisions(),highlight=r=>r.scenario.arm==='gate'&&r.rejected.length
  const r=records.find(q=>q.decision_id===app.recID)||records.find(highlight)||
    records.find(q=>q.scenario.arm==='gate')||records[0]
  if(!r){
    mount('record','<div class="question"><h1>還沒有決定紀錄</h1><p>這一批尚未鎖定任何決定。</p></div>',
      catalog('看數字','沒有可重播的決定。')+footnote())
    return
  }
  app.recID=r.decision_id
  const {days}=periodSteps(r),start=days[0]
  const intro=sample?'樣本演練，沒有呼叫模型。':'每一題只問了一次。改答另計。'
  const caption=r.scenario.key==='choose_2021_05_25'?'那一週':'大旱'
  const trust='這是我們請它寫的說明，不代表它真正的思考過程。'
  const part=`<p>${caption} · ${dated(r.period.from)} 到 ${dated(r.period.to)}（${r.period.days} 天）</p>`
  mount('record',`<div class="control-room">
    <section class="gate-side">
      <p class="eyebrow">石門 · ${armName(r.scenario.arm)} ${badge('判斷紀錄')}</p>
      <h1>AI 怎麼判斷？</h1>${part}
      <div class="gate-stamp" id="gateStamp"></div>
    </section>
    <section class="transcript" aria-label="已存下的說明">
      <div class="tape-top">
       <div><b>▶ 重播</b><small>${replayTime(r)}</small></div>
       <button class="text" data-act="choose-record">換一筆 ↗</button>
      </div>
      <div class="track-dots" id="trackDots" aria-label="選擇重播段落">
       ${stageNames.map((v,n)=>`<button data-act="cue" data-i="${n}" aria-label="第 ${n+1} 步 ${v}"><i></i></button>`).join('')}
      </div>
      <div class="log-paper">
        <small id="logLabel"></small>
        <h2 id="logTitle" aria-live="polite"></h2>
        <div id="logFrame"></div>
      </div>
      <div class="tape-base">
        <button class="text" data-act="repeat-record">↺ 重播</button>
        <button data-act="back-record" aria-label="上一格">←</button>
        <button class="ghost" data-act="pause-record" id="logControl">暫停</button>
        <button data-act="next-record" aria-label="下一格">→</button>
        <button class="text" data-act="all-record">看全篇 ↓</button>
      </div>
      <p class="explain">${intro}${trust}</p>
    </section>
  </div>`,`<div class="next">${pill('對照四種管法 '+arrow,'go-rules',true)}${pill('換一次決定','choose-record')}</div>
   ${part}<p>${intro}只播放事前保存的紀錄。${trust}${esc(r.rule_note)}。</p>
   <div id="entireLog">${catalog('看數字',logDetails(r))}</div>
   ${catalog('原始判斷紀錄 '+(sample?'（樣本）':''),rawView(r))}
   ${catalog('把關怎麼做',gateTrail(periodSteps(r).branch))}
   <p>若可改答，退回原因會寫進另一題。已經問過的題目不重送。若本期沒有可用的發問額度，程式會直接決定。</p>
   ${footnote()}`)
  const stamps=['正在讀','正在比','正在寫','補充說明','對照規線','補充說明','逐項檢查','封存決定','回看紀錄']
  const spans=[3,5.3,4.5,3.6,r.rejected.length?5:3.3,4.8,3,3,4]
  const ends=spans.map((_,n)=>spans.slice(0,n+1).reduce((a,b)=>a+b,0))
  const cues=$('trackDots').querySelectorAll('button')
  const state=app.trace={index:-1,elapsed:0}
  const ledge=$('trackDots')
  const saved=$('content').querySelector('.explain')
  function paint(k){
    if(state.index===k)return
    state.index=k
    const lock=k>=7
    const released=lock?start?.applied||0:0
    const visit=lock?(released>0?'閘門開啟':'沒有水流出'):'閘門關閉'
    $('stage').dataset.beat='record-'+(k+1)
    $('stage').dataset.recordState=lock?'locked':'held'
    saved.textContent=intro+trust
    $('gateStamp').innerHTML=`<i class="lock-icon ${lock?'locked':''}"></i><div><small>${visit}</small><b>${lock?fmt(released)+' 萬 m³ · 第一天':'等決定鎖定'}</b> ${badge()}</div>`
    const measure=k===0||k===1||k===3?' · 水量以萬 m³ 計':''
    $('logLabel').textContent=`重播　${String(k+1).padStart(2,'0')} / 09　·　${stamps[k]}${measure}`
    $('logTitle').textContent=stageNames[k]
    $('logFrame').innerHTML=logBody(r,k)
    $('logFrame').scrollTop=0
    const children=$('logFrame').children
    if(!stopMotion.matches){
      const objects=$('logFrame').querySelectorAll('li,.candidate,p,blockquote')
      for(const [i,line] of [...(objects.length?objects:children)].entries())
        line.animate([{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'none'}],
          {duration:275,delay:i*170,fill:'backwards',easing:'ease-out'})
    }
    for(const [n,c] of [...cues].entries()){
      c.classList.toggle('done',n<k)
      c.setAttribute('aria-pressed',String(k===n))
    }
    $('content').querySelector('[data-act=back-record]').disabled=k===0
    $('content').querySelector('[data-act=next-record]').disabled=k===8
    ledge.scrollLeft=cues[k].getBoundingClientRect().left-ledge.getBoundingClientRect().left+
      ledge.scrollLeft-ledge.clientWidth/2+22
    const ratio=start?start.start/start.capacity:0
    const narrow=$('stage').clientWidth<851
    if(start)stage.set({A:world(ratio,released,'ai'),shot:'gate',fixed:true,
      camera:{ox:narrow?.10:-.10,oy:narrow?-.32:.09,d:narrow?2.8:3.20},dry:1-ratio})
    else $('land').classList.add('unknown')
  }
  const stop=()=>{
    stage.running=null
    if(state.index===7&&start){
      stage.set({...stage.opts,A:world(start.start/start.capacity,start.applied,'ai')})
    }
    $('logControl').textContent=state.index===8?'再看':'繼續'
  }
  const jump=index=>{
    const position=clamp(index,0,8)
    state.elapsed=ends[position]-spans[position]
    paint(position);stop()
  }
  const play=()=>{
    const base=state.elapsed,total=ends.at(-1)
    $('logControl').textContent='暫停'
    stage.play(Math.max(.01,total-base),p=>{
      state.elapsed=base+(total-base)*p
      const n=ends.findIndex(t=>state.elapsed<t)
      paint(n<0?8:n)
      if(n===7&&stage.opts&&start&&p<1){
        const value=ease((state.elapsed-ends[6])/.8)*start.applied
        stage.set({...stage.opts,A:world(start.start/start.capacity,value,'ai')})
      }
    },stop)
  }
  const restart=()=>{
    state.index=-1;state.elapsed=0
    if(stopMotion.matches)jump(0)
    else play()
  }
  actions['read-input']=()=>{
    stop()
    detail('它讀到的資料',`<p>以原單位和出題時的單位並列。${badge()}</p>${fieldsTable(r)}`)
  }
  actions['choose-record']=()=>{
    if(stage.running)stop()
    app.recFilter='all'
    chooseDecision()
  }
  actions['repeat-record']=restart
  actions['pause-record']=()=>{
    if(stage.running)stop()
    else if(state.index===8)restart()
    else if(stopMotion.matches)jump(state.index+1)
    else play()
  }
  actions['all-record']=()=>{
    stop()
    const details=$('entireLog').querySelector('details')
    details.open=true
    details.querySelector('summary').focus({preventScroll:true})
    details.scrollIntoView()
  }
  actions['next-record']=()=>jump(state.index+1)
  actions['back-record']=()=>jump(state.index-1)
  actions.cue=el=>jump(Number(el.dataset.i))
  if(stopMotion.matches)jump(8)
  else play()
}
actions['record-filter']=el=>{app.recFilter=el.dataset.filter;chooseDecision()}
actions['inspect-record']=el=>{app.recID=el.dataset.key;navigate('log')}
