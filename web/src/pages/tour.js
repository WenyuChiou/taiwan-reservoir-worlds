// A route contains only the step. Answers and amounts stay in memory.
const journey=[
  ['island','島上的早晨','轉動台灣，找出石門旁的兩道水柱。','空心圓只標出位置。石門的柱子比較大旱中同一週的兩種情境。沒有最新蓄水資料的地方，不畫水量。'],
  ['method','水庫的三條線','拖過十二個月，看同一桶水何時跌到線下。','每月底的三條線取自 2022 年版規定，日與日之間用直線連接。放水還要考量農業、生活與產業等需求。'],
  ['drought','九月的早晨','回到決定那一刻，找出還不能看的資料。','逐日進水和雨量到前一天為止。題目省去地名與年份、換過水量單位。下方可以對回原數。'],
  ['log','寫下決定','看放水量如何通過檢查，鎖定以後才開閘。','這段重播來自同一筆已存的紀錄。三個選項都先試算，超過限制的決定可能被退回。寫下來的是說明。'],
  ['drought','第一週揭曉','把兩座山谷往前推七天，比較水面。','這是第一個決定的頭七天。真人有預報、調度命令和其他水源。蓄水起點與水量算法也不同。這個差距不能分出好壞。'],
  ['history','把時間拉長','拖動水帶，看看 2015 和 2021 年如何限水。','點記號就能看日期與來源。任一天的蓄水核對不過，該段就留白。進出水仍可查看。'],
  ['drought','湖底露出來','回到大旱那一週，看看真人每天放了多少水。','每一天都以當天結束時為準。真人總出水量是營運紀錄的推估，包含了發電和防洪，不能當成全部送到家戶的自來水。'],
  ['rules','同一場雨','拖動日期，看看只改規則，水位會分開多遠。','四組各有十個決定日。最後兩組先看到相同的題目，只有「有把關」會用程式退回違規的答案。'],
  ['choose','輪到你了','試放一點水，再讓 AI 猜猜你。','這裡先試七天沒有進水。你可以帶著這個數字回答三題，到最後一刻再改。封存的猜測沒有看到你的滑桿。']
]
const tourKey=i=>'tour-'+i
function storyBar(i){
  const [,name,task]=journey[i-1]
  const mode=sample?'AI 樣本':week.rule_verified?'離線重播':'規線待核對'
  return `<button data-act="go-world" class="escape" aria-label="離開導覽，回到開場">×</button>
    <button class="step-menu" data-act="step-menu" aria-haspopup="dialog" aria-label="九步故事，第 ${i} 步，${name}。選擇步驟">
      <b>0${i} <span>/ 09</span><span class="tour-name">　${name}</span> ﹀</b>
      <span class="stepline" aria-hidden="true">${journey.map((_,n)=>`<i class="${n<i?'read':''}"></i>`).join('')}</span>
    </button>
    <p id="stepTask">${task}</p>
    <span class="tour-mode">${mode}</span>
    <button data-act="deeper" aria-haspopup="dialog">深入了解</button>
    <button data-act="turn-back" aria-label="上一步" ${i===1?'disabled':''}>←</button>
    <button data-act="turn-next" aria-label="${i===9?'開始遊戲':'下一步'}" class="continue">${i===9?'開玩':'下一步'} →</button>`
}
actions['step-menu']=()=>{
  const list=journey.map(([,name,task],n)=>`<button data-act="go-${tourKey(n+1)}" ${app.tour===n+1?'aria-current="step"':''}>
     <i>0${n+1}</i><span><strong>${name}</strong><small>${task}</small></span></button>`)
  detail('九步故事',`${shareLink()}<div class="chapter-menu">${list.join('')}</div>`)
}
actions.deeper=()=>{
  const [page,title,,text]=journey[app.tour-1]
  detail(title,`<p>${text}</p>${footnote()}<div class="next">
    ${pill('留在故事裡','close',true)}${pill('開啟「'+pages[page][0]+'」 ↗',app.tour===9?'turn-next':'go-'+page)}</div>`)
}
actions['turn-back']=()=>navigate(tourKey(app.tour-1))
actions['turn-next']=()=>{
  if(app.tour<9){navigate(tourKey(app.tour+1));return}
  resetGame()
  app.play.amount=Number($('trial').value)
  navigate('choose')
}
function tour(i){
  if(i===1)return island()
  if(i===2)return guideCurve()
  const record=policy.arms.gate.records.find(r=>r.period.from==='2020-09-01')
  if(i===3)return guideWeather(record)
  if(i===4){
    if(!record)return missingStory()
    app.recID=record.decision_id
    return decisionLog()
  }
  if(i===5||i===7)return guideWeek(i===7)
  if(i===6){app.historyStart='2015-04-08';return river()}
  if(i===8){
    app.date='2020-09-01'
    four()
    if(!stopMotion.matches)actions['play-calendar']()
    return
  }
  guideTry()
}
function missingStory(){
  mount('absent','<div class="question"><h1>這一次沒有決定。</h1><p>缺少九月初的判斷紀錄。仍可往下看真人紀錄。</p></div>',
    catalog('看數字','沒有可用的回答。')+footnote())
  $('land').classList.add('unknown')
}
function guideCurve(){
  const values=data.history.curve
  const subject=10000,keys=['upper','lower','severe']
  const x=i=>7+i*28,y=value=>129-117*value/21000
  const line=(k,dash,shade)=>`<polyline points="${values.map((v,j)=>x(j)+','+y(v[k])).join(' ')}"
    fill="none" stroke="${shade}" stroke-width="2.2" stroke-dasharray="${dash}"/>`
  mount('guide',`<div class="question">
    <p class="eyebrow">石門 <span>2022 年規線試算</span></p>
    <h1>一樣多的水，<br>夠不夠用？</h1>
    <p class="guide-lead">藍線固定在 10,000 萬 m³。看它在哪幾個月低於下限。</p>
    </div>
    <div class="guide-curve">
      <div><strong id="monthRead"></strong><span>萬 m³</span></div>
      <svg viewBox="0 0 322 144" class="interactive" aria-hidden="true">
       <path stroke="#e5fffd33" d="M7 12H315 M7 70H315 M7 129H315"/>
       ${line('upper','','#91f3e0')}${line('lower','8 4','#deefff')}${line('severe','2 4','#e2c4ff')}
       <path d="M7 ${y(subject)}H315" stroke="#80d8ff" stroke-width="1.5"/>
       <g id="curveFocus"><path d="M0 6V131" stroke="white" opacity=".74"/><circle r="5" cy="${y(subject)}" fill="#80d8ff" stroke="white"/></g>
      </svg>
      <input type="range" min="0" max="11" step="1" value="8" id="monthPick" aria-label="選擇月底，看放水限制">
      <div class="guide-months"><span>1 月</span><span>6 月</span><span>12 月</span></div>
      <p id="curveLabels"></p><p id="farmRatio" aria-live="polite"></p>
      <small>${esc(week.rule_note)}</small>
    </div>`,catalog('看數字',curveChart())+footnote())
  charts($('below'))
  const ranger=$('monthPick')
  const redraw=()=>{
    const i=Number(ranger.value),r=values[i]
    const ratio=subject<r.severe ? .5 : subject<r.lower ? .75 : 1
    $('monthRead').textContent=r.month+' 月底'
    ranger.style.setProperty('--percent',i/11*100+'%')
    ranger.setAttribute('aria-valuetext',r.month+' 月底，農業計畫上限 '+percent(ratio))
    $('curveFocus').setAttribute('transform','translate('+x(i)+' 0)')
    $('curveLabels').innerHTML=keys.map((k,n)=>`<span>${['上限','下限','嚴重下限'][n]}<b>${fmt(r[k])}</b></span>`).join('')
    $('farmRatio').textContent=(ratio===1?'沒有低於下限。':'低於'+(ratio===.5?'嚴重':'')+'下限。')+'農業最多供應計畫的 '+percent(ratio)+'。'
    stage.set({shot:'ask1',A:world(subject/21000,116*ratio,'rule',ratio),dry:.4})
  }
  ranger.oninput=redraw
  $('curveFocus').ownerSVGElement.addEventListener('click',e=>{
    const svg=e.currentTarget
    const pos=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse())
    ranger.value=clamp(Math.round((pos.x-7)/28),0,11)
    redraw()
  })
  redraw()
}
function guideWeather(r){
  if(!r)return missingStory()
  const val=k=>recordInput(r,k)?.value
  const stock=val('storage_now'),cap=val('capacity')
  const rain=val('rain_mm_last_4_weeks'),water=val('inflow_per_day_last_4_weeks')
  if(!Number.isFinite(stock)||!(cap>0)||!Array.isArray(water)||!Array.isArray(rain))return missingStory()
  mount('before',`<div class="question">
      <p class="eyebrow">石門 <span>2020.09.01 上午</span> ${waterBadge('推估')}</p>
      <h1>還有 ${percent(stock/cap)}。<br>接著會下雨嗎？</h1>
    </div>
    <div class="console guide-past">
      <div><div id="beforeText" aria-live="polite"></div><small>給 AI 的資料只到 8 月 31 日。</small></div>
      <div class="weeklist" role="group" aria-label="能看到多遠">
      ${['四週前','三週前','兩週前','上週','明天'].map((v,i)=>`<button data-act="recall-rain" data-rain="${i}">${v}</button>`).join('')}</div>
    </div>`,catalog('看數字',`<p>以下水量換回原單位。下個步驟重播當時看得到的資料。${badge()}</p>`+fieldsTable(r))+footnote())
  actions['recall-rain']=b=>{
    const i=Number(b.dataset.rain)
    for(const but of document.querySelectorAll('[data-rain]'))but.setAttribute('aria-pressed',String(b===but))
    $('beforeText').innerHTML=i===4?'<strong>？ 還不能看</strong><p>決定放多少水時，沒有人知道明天實際下多少雨。</p>':
      `<strong>${fmt(rain[i])} mm ${measured()}</strong><p>日均進水 ${fmt(water[i])} 萬 m³ ${measured()}</p>`
    stage.set({shot:'ask2',A:world(stock/cap,0,'human',0),rain:i===4?0:clamp(rain[i]/140),dry:.3})
  }
  actions['recall-rain'](document.querySelector('[data-rain="3"]'))
}

// Hold one observed or simulated day for each click. Never interpolate a missing value.
function guideWeek(historic){
  const start=dayNumber(historic?'2021-05-25':'2020-09-01')
  const seven=data.history.strip.rows.slice(start,start+7)
  const days=policy.arms.gate.days
  const matching=i=>days.find(d=>d.date===dayISO(start+i))
  const valid=r=>r&&!r.failed&&Number.isFinite(r.end)&&r.capacity>0
  const facts=seven.map(([rain,,out,stock,cap],i)=>{
    const row=matching(i)
    const values=[dated(dayISO(start+i)),fmt(rain),fmt(out),fmt(stock),fmt(cap)]
    if(!historic)values.push(sample?'？ 示意':valid(row)?fmt(row.end):'無有效決定')
    return values
  })
  const headers=['日期','降雨（mm）','真人放水（推估）','日末蓄水（重建）','有效容量']
  if(!historic)headers.push('有把關 · 日末蓄水')
  const intro=historic?'真人放水量含發電與防洪，不能當供水量。':'九月初的第一筆決定管 42 天。這裡只揭曉頭七天，兩邊使用不同的起點與水量算法。'
  mount('guideWeek',`<div class="question">
     <p class="eyebrow">石門 <span>${historic?'大旱那一週':'大旱的第一週'}</span> <time id="guideDate"></time></p>
     <h1 id="guideTop"></h1>
     <p class="guide-lead">${historic?'每天放水量 · 萬 m³（推估）':'每日結束時的蓄水率'}</p>
    </div>
    <div class="console guide-time">
      <div id="dailyGuide" aria-live="polite"></div>
      <div class="weeklist" role="group" aria-label="選一天">${seven.map((_,n)=>
        `<button data-act="open-guide-day" data-index="${n}" aria-label="${dayISO(start+n)}">${Number(dayISO(start+n).slice(-2))}</button>`).join('')}</div>
    </div>`,`<p>${intro}</p>${catalog('看數字',`<p>水量以萬 m³ 計。${dateSource()}。${historic?'':badge()}</p>`+rows(headers,facts))}`+footnote('day'))
  const controls=[...document.querySelectorAll('[data-act="open-guide-day"]')]
  actions['open-guide-day']=el=>{
    const i=Number(el.dataset.index)
    controls.forEach(b=>b.setAttribute('aria-pressed',String(b===el)))
    const [rain,,release,stock,cap]=seven[i],row=matching(i)
    const human=Number.isFinite(stock)&&cap>0?stock/cap:null
    const trial=!historic&&valid(row)?row.end/row.capacity:null
    const actual=Number.isFinite(release)?fmt(release):'？'
    const ratio=human===null?'沒有資料':percent(human)
    const delta=trial===null||human===null||sample?null:trial-human
    const gap=delta===null?'':Math.abs(delta*100)<.05?'差不到 0.05 個百分點':
      `${delta>0?'高':'低'} ${fmt(Math.abs(delta)*100)} 個百分點`
    const state=row?.failed?'模型失敗，無法比較':!row?'缺少這天的決定':sample?'？ 示意':trial===null?'沒有資料':percent(trial)
    const record=row&&policy.arms.gate.records.find(r=>r.period.from<=row.date&&row.date<=r.period.to)
    const who=record&&record.rule_check.decided_by!=='model'?'程式代決':'AI'
    $('guideDate').textContent=dated(dayISO(start+i))
    $('guideDate').dateTime=dayISO(start+i)
    $('guideTop').textContent=historic?'真人放了 '+actual:gap?who+' 這邊'+gap:'同一場雨，兩種決定。'
    $('dailyGuide').innerHTML=`<span class="human">● 真人蓄水率（重建）<b>${ratio}</b></span>`+
      (historic?`<span>當天雨量<b>${fmt(rain)} mm</b></span>`:
      `<span class="ai">■ 有把關 · ${who}<b>${state}</b></span>`)
    $('land').classList.toggle('unknown',human===null)
    if(human===null)return
    const A=world(human,release??0,'human',0)
    const B=trial===null?null:world(trial,row.applied,'ai',0)
    const camera=viewFor('minds',$('land').clientWidth/$('land').clientHeight/(B?2:1))
    camera.ox=B?0:.08
    camera.oy=-.04
    stage.set({A,B,camera,rain:clamp(rain/50),dry:clamp(1-human-rain/50)})
  }
  actions['open-guide-day'](controls[0])
}
function guideTry(){
  mount('trial',`<div class="question">
     <p class="eyebrow">石門 <span>2021.05.25 上午</span> ${waterBadge('前日 17 時')}</p>
     <h1>還有 ${gameLevel()}。<br>你的決定呢？</h1></div>
    <div class="console guide-trial">
      <div class="release-control">
       <label for="trial">每天試放 <output id="trialValue" for="trial"></output> 萬 m³</label>
       <input type="range" id="trial" min="0" max="400" step="1" value="120">
       <div class="ends"><span>0</span><span>400</span></div>
      </div>
      <div><p id="sevenLater" aria-live="polite"></p><small>帶著這個數字答三題，還能再改。</small></div>
      ${pill('讓 AI 先猜 '+arrow,'turn-next',true)}
    </div>`,catalog('看數字',sameWeekFacts())+footnote())
  const slider=$('trial')
  const change=()=>{
    const n=Number(slider.value)
    slider.style.setProperty('--percent',n/4+'%')
    slider.setAttribute('aria-valuetext',`每天試放 ${n} 萬立方公尺`)
    const simulated=lineWorld(weekLine(n,true),'you')
    simulated.out=world(0,Math.min(n,week.start)).out
    $('trialValue').textContent=n
    $('sevenLater').innerHTML=`若沒有進水，七天後剩 <b>${percent(simulated.fill[0])}</b> ${waterBadge('（試算）')}`
    stage.set({A:simulated,dry:1})
  }
  slider.oninput=change
  change()
}
