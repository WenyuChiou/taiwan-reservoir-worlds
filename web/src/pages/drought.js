// The history replay never uses an AI decision to supply a historical value.
function indexOfDay(date,defaultIndex=0){
  const i=data.history.season.findIndex(r=>r[0]===date)
  return i<0?defaultIndex:i
}
function dateBar(label){
  return `<div class="strip">
    <div class="track">
     <input id="calendar" type="range" aria-label="${label}" min="0" max="${data.history.season.length-1}" value="0" step="1">
     <div class="months"><span>2020.09</span><span>12 月</span><span>2021.03</span><span>07.05</span></div>
    </div>
    <div class="time-tools">
     <button data-act="prev-day" aria-label="前一天">‹</button>
     <button data-act="play-calendar" id="playCalendar">▶ 播放</button>
     <button data-act="next-day" aria-label="後一天">›</button>
    </div>
  </div>`
}
function clockDays(update,start){
  const slider=$('calendar'),play=$('playCalendar'),last=Number(slider.max)
  let at=-1
  function draw(i){
    i=clamp(i,0,last)
    if(at===i)return
    at=i
    const date=data.history.season[i][0]
    slider.value=i
    slider.setAttribute('aria-valuetext',date)
    slider.style.setProperty('--percent',i/last*100+'%')
    $('focusDay').textContent=dated(date)
    $('focusDay').dateTime=date
    $('dayN').textContent='第 '+(i+1)+' 天'
    update(i)
    if(i===last)play.textContent='↺ 重播'
  }
  const pause=()=>{
    stage.running=null
    play.textContent=at===last?'↺ 重播':'▶ 播放'
  }
  const select=i=>{pause();draw(i);pause()}
  actions['next-day']=()=>select(at+1)
  actions['prev-day']=()=>select(at-1)
  slider.addEventListener('input',()=>select(Number(slider.value)))
  actions['play-calendar']=()=>{
    if(stage.running){pause();return}
    if(at===last)draw(0)
    const first=at
    play.textContent='Ⅱ 暫停'
    stage.play((last-first)*.092,p=>draw(first+Math.floor(p*(last-first))),pause)
  }
  app.seek=select
  select(indexOfDay(app.date,start));app.date=null
}
actions.seek=button=>app.seek(indexOfDay(button.dataset.date))
function keyDay(text,date){
  return pill(text,'seek',false,`data-date="${date}"`)
}
function calendarTitle(){
  return '<time id="focusDay"></time><span id="dayN"></span>'
}
function chronology(){
  return `<div class="time-jump">${keyDay('第一天','2020-09-01')}${keyDay('遊戲那天','2021-05-25')}${keyDay('雨來了','2021-05-30')}</div>`
}
function observed(value,unit=' 萬 m³'){
  return Number.isFinite(value)?markNumber(value,unit,measured()):'沒有資料'
}
function dateSource(){
  return link('石門水庫營運統計','https://web.wra.gov.tw/shihmen/cl.aspx?n=7471')
}
function reporters(){
  return policy.comparison?`真人知道更多。2020 年 10 月 14 日就${link('宣布部分地區停灌','https://ec.ltn.com.tw/article/breakingnews/3321015')}。`:noOperators
}
function drought(){
  const waterQty=v=>markNumber(v,' 萬 m³',waterBadge())
  const real=policy.comparison
  const iMay=indexOfDay('2021-05-25')
  const initial=policy.baselines.rule[iMay].start
  const explanation=`<p>${dateSource()}提供每日進水與雨量。${reporters()}這裡的規線情境從 2020 年 9 月 1 日算起，逐日帶入實際進水。每七天依當天的規線與計畫重新決定，和另外四個 AI 的做法不同。</p>
    <p>同樣是 5 月 25 日，這條規線從前一年九月走到那天早上，剩 ${waterQty(initial)}。遊戲另從 ${waterQty(week.start)} 出發。${!real?'兩個起點、容量、用水計畫和水量修正都用示範設定。情境見底不代表當年真的放乾。':''}</p>
    <p>${esc(week.rule_note)}。2022 年的規線是這次試算的共同條件，當時適用的版本不同。這段歷史不用 AI。${real?'滿庫量、計畫和起點都按當時可得資料試算，詳見方法。':''}</p>`
  mount('drought',`<div class="question season-title">
    <p class="eyebrow">石門 <span>2021 年大旱</span> ${waterBadge()}</p>
    <h1>那一年，雨都去哪了？</h1>
    <div class="date-stamp">${calendarTitle()}</div>
   </div>
   <div class="console timeline">
     <div class="daily">
       <div class="level-now" id="levelNow"></div>
       <div class="weather-now" id="dailyWeather"></div>
     </div>
     ${dateBar('沿著大旱一天一天看')}
     ${chronology()}
   </div>`,
   `<div class="next">${pill('如果讓四個 AI 來放 '+arrow,'go-rules',true)}${pill('拖動真人水帶','go-history')}${pill('換你決定','start-game')}</div>
    ${explanation}
    ${catalog('看數字','<div id="todayReport"></div>'+historicalCharts())}${footnote(real?'day':'')}`)
  clockDays(i=>{
    const [date,inflow,rain]=data.history.season[i]
    const day=policy.baselines.rule[i],plan=policy.baselines.full[i]
    const cap=policy.capacity[i],demand=policy.demand[i]
    const rate=day.end/cap, wet=clamp(rain/36)
    const observedCap=historicalCapacity(date)
    const logged=Number.isFinite(real?.[i]?.release)?real[i]:null
    const operator=observedCap>0&&Number.isFinite(logged?.storage)?logged:null
    const program=world(rate,day.applied,'rule',demand>0?day.applied/demand:1)
    const historic=operator?world(operator.storage/observedCap,operator.release,'human',demand>0?operator.release/demand:1):null
    const aspect=$('land').clientWidth/$('land').clientHeight
    const camera=viewFor('minds',aspect/(historic?2:1))
    camera.ox=historic?0:aspect<1?.02:.19
    camera.oy=aspect<1?-.06:.06
    camera.yaw+=.44*(i/307-.5)
    stage.set({A:historic||program,B:historic?program:null,rain:wet,dry:clamp(1-rate-wet),camera})
    $('levelNow').innerHTML=historic?
      `<div class="reservoir-pair">
        <div><small>● 真人（重建）</small><b>${percent(operator.storage/observedCap)}</b></div>
        <div><small>┄ 照規線 ${waterBadge()}</small><b>${percent(rate)}</b></div>
       </div><small>兩邊都看日末蓄水率。右邊是試算。</small>`:
      `┄ 照規線 <b>${percent(rate)}</b> ${waterBadge()}<small>${logged?'真人蓄水留白 · 只看試算':'一天結束時的蓄水率 · 試算'}</small>`
    $('dailyWeather').innerHTML=`<div>當天雨量 ${observed(rain,' mm')}</div><div>流進水庫 ${observed(inflow)}</div>`
    $('todayReport').innerHTML=`<h3>${dated(date)}，照規線的那一天</h3>
      <p>早上 ${waterQty(day.start)}，流進 ${observed(inflow)}，水量修正 ${waterQty(day.adjustment)}，實際可放 ${waterQty(day.applied)}，溢出 ${waterQty(day.spill)}，晚上剩 ${waterQty(day.end)}。${day.underflow?'未能扣除 '+qty(day.underflow)+'。':''}</p>
      ${operator?`<p>左邊是事後重建。真人這天放 ${fmt(operator.release)} 萬 m³（推估），日末 ${fmt(operator.storage)} 萬 m³（重建），當日參考容量 ${fmt(observedCap)} 萬 m³。右邊依當時公布資料試算，容量約 ${fmt(cap)} 萬 m³ ${waterBadge()}。</p>`:logged?`<p>真人這天放 ${fmt(logged.release)} 萬 m³（推估）。水位換算表的切換日期不明，當天蓄水留白。</p>`:''}
      <p>計畫 ${waterQty(demand)}，少供 ${waterQty(day.shortage)}。若每週按第一天的計畫要求供水，這個晚上剩 ${waterQty(plan.end)}。</p>`
  },iMay)
  charts($('below'))
}
