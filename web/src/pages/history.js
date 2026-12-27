// Daily indices never depend on the visitor's timezone.
const millisDay=86400000
const dayNumber=iso=>Math.round((Date.parse(iso)-Date.parse(data.history.strip.first))/millisDay)
const dayISO=i=>new Date(Date.parse(data.history.strip.first)+i*millisDay).toISOString().slice(0,10)
function spanOf(i,scale) {
  const date=new Date(dayISO(i))
  const y=date.getUTCFullYear(),m=date.getUTCMonth()
  let a=i,b=i
  if(scale==='week') {
    a-=(date.getUTCDay()+6)%7
    b=a+6
  }
  if(scale==='month') {
    a-=date.getUTCDate()-1
    b=a+new Date(Date.UTC(y,m+1,0)).getUTCDate()-1
  }
  const last=data.history.strip.rows.length-1
  return {a:clamp(a,0,last),b:clamp(b,0,last),partial:a<0||b>last}
}
function sumMeasured(rows,k) {
  return rows.every(row=>Number.isFinite(row[k]))?rows.reduce((sum,row)=>sum+row[k],0):null
}
function periodData(i,scale){
  const {a,b,partial}=spanOf(i,scale)
  const records=data.history.strip.rows.slice(a,b+1)
  const [,,,stock,capacity]=records.at(-1)
  return {a,b,partial,records,stock,capacity,rain:sumMeasured(records,0),
    inflow:sumMeasured(records,1),release:sumMeasured(records,2)}
}
function gapWhy(year) {
  const y=Number(year)
  if(y===2002)return '2 月 23 日到 5 月 19 日只能重建範圍，其餘日期缺日界'
  if(y===2003)return '只有後來的同期比較，缺當年公布的起點'
  if(y===2004)return '缺有確切日期的有效蓄水，無法把年表和水情對到同一把尺'
  const faults={
    uncertain_early_curve:'無法把年表存量和當時的水情對到同一把尺',
    unconfirmed_operating_pool:'缺當時採用的滿庫量',
    missing_pool_reference:'缺可對照的滿庫紀錄',
    unverified_curve:'還不能確認當時的滿庫量',
    curve_change_without_boundary:'更換水位換算表的日期不清楚',
    stock_bounds:'重建量低於零或高於有效容量的 105%',
    annual_power:'發電放水年量差超過 0.5%',annual_inflow:'進水年量差超過 0.5%',
    missing_anchor:'缺年初或年末水量',worksheet_conflict:'兩份年表互相矛盾',
    missing_annual_power:'年表沒有發電放水量',no_checkpoint:'缺獨立水情紀錄',
    unpublished:'完整年表尚未公布',partial:'只有部分日紀錄',missing_flow:'有缺測日',
    residual:'年底差額超過容量的 5%',holdout:'和同日水情對不上'}
  const reasons=data.history.strip.errors[year]||[]
  if(reasons.includes('unpublished'))return '完整年表尚未公布'
  return reasons.length?reasons.map(c=>faults[c]||'核對資料不足').join('、'):'不能確認何時換了水位換算表'
}
const histKind={farm:'停灌',city:'民生用水',storm:'颱洪'}
function markTime(e) {
  return e.date.length===7?e.date.replace('-',' 年 ')+' 月':dated(e.date)
}
function eventFacts(e){
  return e.kind==='storm'?
    `這場颱風的總雨量 ${fmt(e.rain)} mm。最大入流 ${fmt(e.peakIn)}、最大放流 ${fmt(e.peakOut)} m³/s，兩個峰值未必同時出現。`:
    esc(e.fact)
}
function showEvent(e) {
  const label=e.kind==='storm'?markTime(e)+' — '+dated(e.end):markTime(e)+' '+(e.milestone||'實施')
  return `<div class="event-body"><p class="event-meta">${label}　${histKind[e.kind]}</p>
    <h2>${esc(e.title)}</h2><p>${eventFacts(e)}</p>
    <div class="references">${e.sources.map(([label,url])=>link(label,url)).join('　')}</div></div>`
}
function eventList(){
  return data.history.strip.events.map((e,n)=>
    `<div class="event-row"><button data-act="open-event" data-n="${n}">${markTime(e)} ↗</button>
     <div>${esc(e.title)}<small>${eventFacts(e)}</small></div>
     <div>${e.sources.map(([l,u])=>link(l,u)).join('　')}</div></div>`).join('')
}
function sevenDayRelease(index){
  const days=data.history.strip.rows.slice(index,index+7)
  const total=days.length===7?sumMeasured(days,2):null
  return total===null?null:total/7
}
function operatorDelta(amount,actual){
  if(fmt(amount)===fmt(actual))return '四捨五入到小數一位相同'
  const delta=amount-actual,diff=Math.abs(delta)
  return (delta>0?'多猜了':'少猜了')+(diff<.05?'不到 0.05':' '+fmt(diff))
}
function historicWeeks(){
  const strip=data.history.strip
  const claims=strip.picks.map(({date,year})=>{
    const q=year===2021?people.items.people:people.earlier_weeks?.find(r=>r.year===year)
    const real=q?.receipt&&!q.receipt.test_only&&q.receipt.source==='outbox'&&!sample
    if(!date)return {text:`<div><b>${year} 年</b><p>${gapWhy(year)}。沒有足夠的日初水量來選週。</p></div>`}
    const avg=sevenDayRelease(dayNumber(date))
    if(avg===null)return {real,text:`<div><b>${year} 年</b><p>七天放水紀錄不完整，無法比較。</p></div>`}
    const number=real&&Number.isFinite(q.amount)
    const msg=number?`AI 猜 ${fmt(q.amount)}，${operatorDelta(q.amount,avg)}。`:
      sample?'此處不把樣本算成 AI 猜測。':q?.status==='budget'?'保留其他題的額度，這週沒問。':'沒有可用的猜測。'
    return {real,number,text:`<div><button data-act="visit-week" data-date="${date}">${dated(date)} 起 ↗</button>
       <p>真人（推估）${fmt(avg)}。${msg}</p>
       <small>${year!==2021?'若有出題，只給月份時段與前四週水情。':'遊戲指定的那週，另有決定前已知的水量與用水計畫。'}</small></div>`}
  })
  const n=claims.filter(x=>x.number).length
  return `<section class="human-weeks"><h2>那四次缺水，AI 猜了幾次？</h2>
    <p>${sample?'目前只展示資料和選週，沒有使用真正的 AI 回答。':`送出 ${claims.filter(c=>c.real).length} 次，有 ${n} 次可比較。`}
    每日平均放水量以萬 m³ 計，含發電和洪水調節。次數太少，看不出預測能力。</p>
    <div class="week-notes">${claims.map(c=>c.text).join('')}</div>
    <p>先固定週別再出題。2002 年看 3 到 7 月、2004 年看 1 到 6 月、2015 年看 2 到 6 月。只選星期一日初重建蓄水最少的那週，同量取較早。2021 年沿用遊戲指定日。年帳不合就不猜。</p></section>`
}
// A day is smaller than one pixel in the long view. Keep each pixel's peaks,
// use the last reconstructed stock, and never join across audit gaps.
function drawBand() {
  const canvas=$('band')
  if(!canvas)return
  const {rows,events,bounds}=data.history.strip
  const w=canvas.clientWidth,h=canvas.clientHeight
  if(w<20||h<20)return
  const ratio=Math.min(2,devicePixelRatio||1),cx=canvas.getContext('2d')
  canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio)
  cx.scale(ratio,ratio)
  const X=i=>i*(w-1)/(rows.length-1)
  const v=[null,0,0],peaks=[600,42000,42000]
  const stride=Math.max(1,Math.floor(rows.length/(w*ratio)))
  const high=h*.72
  const grad=cx.createLinearGradient(0,h*.26,0,high)
  grad.addColorStop(0,'#8ae3dc');grad.addColorStop(1,'#0a6b78')
  for(let i=0;i<rows.length;i+=stride){
    const segment=rows.slice(i,i+stride),wid=X(i+stride)-X(i)+.25
    const x=X(i)
    if(segment.every(r=>Number.isFinite(r[3]))){
      const row=segment.at(-1)
      const dy=h*.47*row[3]/row[4]
      cx.fillStyle=grad;cx.fillRect(x,high-dy,wid,dy)
      cx.fillStyle='#cbf2df';cx.fillRect(x,high-dy,wid,1.2)
    }
    // A thin stroke for the interval only. No invented shoreline or midpoint.
    if(segment.every(r=>r[3]===null)&&segment.every((_,j)=>bounds[dayISO(i+j)])){
      const [lo,hi,cap]=bounds[dayISO(i+segment.length-1)]
      cx.fillStyle='#91ebd4'
      cx.fillRect(x,high-h*.47*hi/cap,wid,Math.max(1,h*.47*(hi-lo)/cap))
    }
    for(let k=0;k<3;k++) {
      const vals=segment.map(r=>r[k]).filter(Number.isFinite)
      v[k]=vals.length?Math.max(...vals):null
      if(v[k]===null||v[k]===0)continue
      const y=k===0?0:k===1?.86:.87, sign=k===1?-1:1
      const base=k===0?.215:.13
      cx.fillStyle=['#89c8ee','#a0ecbd','#ffc480'][k]
      cx.fillRect(x,y*h,wid,sign*h*base*Math.sqrt(v[k]/peaks[k]))
    }
  }
  cx.fillStyle='#a9dfd944'
  for(const y of [high,.86*h])cx.fillRect(0,y,w,1)
  for(let y=2001;y<=2026;y++) {
    const x=X(dayNumber(y+'-01-01'))
    cx.fillStyle='#e4f8ef28';cx.fillRect(x,0,1,h)
  }
  for(const event of events) {
    const month=event.date.length===7, x=X(dayNumber(month?event.date+'-15':event.date))
    const y=h*({city:.57,farm:.37,storm:.17})[event.kind]
    cx.fillStyle=event.kind==='storm'?'#c9e6ff':'#ffcc71'
    cx.strokeStyle='#0a2d38';cx.lineWidth=1.4
    cx.beginPath()
    if(month)cx.rect(x-4,y-2,8,4)
    else if(event.kind==='storm'){cx.moveTo(x,y-6);cx.lineTo(x+5,y+3);cx.lineTo(x-5,y+3);cx.closePath()}
    else cx.arc(x,y,4,0,Math.PI*2)
    cx.fill();cx.stroke()
  }
}
function bandLabels(){
  return [2001,2005,2010,2015,2020,2026].map(year=>{
    const pos=(year===2026?1:dayNumber(year+'-01-01')/(data.history.strip.rows.length-1))*100
    return `<span style="left:${pos}%">${year}</span>`
  }).join('')
}
function stripControls(){
  return `<div class="river-options">
    <button data-act="old-event" aria-label="上個事件">←</button>
    <button data-act="open-events">16 件事 ▾</button>
    <button data-act="new-event" aria-label="下個事件">→</button>
    <span></span>
    ${[['day','日'],['week','週'],['month','月']].map(([key,label])=>
      `<button data-act="interval" data-k="${key}" aria-pressed="${key==='day'}">${label}</button>`).join('')}
   </div>
   <div class="band-panel">
    <canvas id="band" aria-hidden="true"></canvas>
    <div id="cursor"><i></i></div>
    <input id="historySlider" aria-label="拖動石門歷史，方向鍵逐日移動" type="range" min="0" max="${data.history.strip.rows.length-1}" step="1">
    <div class="yearmarks" aria-hidden="true">${bandLabels()}</div>
   </div>`
}
function stripDetail(strip){
  return `<p>日曆從 ${dated(strip.first)} 至 ${dated(strip.last)}。週一至週日算一週，月依曆月。期間加總有一天缺值就留白。期末水量取最後一晚。按箭頭或鍵盤可逐日看。</p>
   <p>資料對不上的日子只畫地形輪廓。長圖從上往下畫雨量、重建蓄水率、進水和放水。放大細小變化時，雨量和流量採平方根比例，窄螢幕每一欄保留最高值。蓄水率取每欄末日，2002 年春天的淺色帶畫上下界，日期旁的小圖放大這一段。相鄰缺口不連線，長圖中的短橫記號代表只知道月份，所有事件日期和來源可在下方查閱。</p>
   <div id="viewDays"></div>
   <p>${link('石門水庫營運統計','https://web.wra.gov.tw/shihmen/cl.aspx?n=7471')} 的排洪排砂、發電、庫區直接供水相加推估真人放水。這個合計包含發電和洪水調節，無法推論每戶拿到多少水。</p>
   <p>用 ${link('營運概況','https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7396')} 及 ${link('水庫概況','https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7395')} 與公開水情核對。進水、發電放水年差各須在 0.5% 內，年底差額不超過容量 5%。先核對當時公布的有效蓄水，兩個日界都在同一張庫容表才均分小差額。只有一端時從那端按日進出水推算，遇到換算表不明的日子就停。高於滿庫仍保留，超過 105% 或低於零就撤下該段。年表用後來的修正版。詳見 ${link('逐年查核與原件','https://github.com/WenyuChiou/taiwan-reservoir-worlds/blob/main/docs/stock.md')}。</p>
   <p>只看真人紀錄，沒有套用現行規線判斷當年是否違規。${esc(week.rule_note)}。</p>`
}
function eventsWithin(a,b) {
  const first=dayISO(a),last=dayISO(b)
  return data.history.strip.events.filter(e=>{
    if(e.date.length===7)return e.date>=first.slice(0,7)&&e.date<=last.slice(0,7)
    return (e.date<=last&&(e.end||e.date)>=first)||(e.announced>=first&&e.announced<=last)
  })
}
function openHistoric(index,scale='day'){
  if($('modal').open)$('modal').close()
  if(app.route!=='history')return
  app.historical.scale=scale
  app.historical.move(index)
  $('historySlider').focus({preventScroll:true})
  window.scrollTo(0,0)
}
function currentEvent(n){
  const e=data.history.strip.events[n]
  const month=e.date.length===7
  openHistoric(dayNumber(month?e.date+'-01':e.date),month?'month':'day')
}
actions['open-event']=el=>currentEvent(+el.dataset.n)
actions['visit-week']=el=>openHistoric(dayNumber(el.dataset.date))
actions['open-events']=()=>detail('16 件事，選一個日子',eventList())
actions.interval=el=>{
  const c=app.historical
  c.scale=el.dataset.k;c.move(c.i)
}
function stepThroughEvents(direction) {
  const events=data.history.strip.events
  const selected=dayISO(app.historical.i)
  const prev=direction<0, ord=events.map((e,n)=>n)
  const match=(prev?ord.reverse():ord).find(n=>{
    const date=events[n].date
    return prev?date<selected.slice(0,date.length):date>selected.slice(0,date.length)
  })
  currentEvent(match??(prev?events.length-1:0))
}
actions['new-event']=()=>stepThroughEvents(1)
actions['old-event']=()=>stepThroughEvents(-1)
actions['river-step']=el=>{
  const c=app.historical,{a,b}=spanOf(c.i,c.scale)
  c.move(el.dataset.dir==='1'?b+1:a-1)
}
actions['river-go']=el=>{
  const date=el.dataset.date
  openHistoric(dayNumber(date))
}
function boundedGraph(bounds,day) {
  // Only draw observed coverage. Each vertex is a day boundary, with no midpoint line.
  const keys=Object.keys(bounds).sort(),pos=keys.indexOf(day)
  const ceiling=Math.max(...keys.map(k=>bounds[k][1]))
  const x=i=>43+205*i/Math.max(1,keys.length-1)
  const y=v=>60-56*v/ceiling
  const side=n=>keys.map((k,i)=>x(i).toFixed(2)+','+y(bounds[k][n]).toFixed(2))
  const path=side(1).concat(side(0).reverse()).join(' ')
  return `<span class="range-zoom"><svg viewBox="0 0 252 64" aria-hidden="true">
    <path d="M43 4V60H248" fill="none" stroke="#c6e9e54d"/>
    <g fill="#c6e9e5" font-size="11" text-anchor="end">
      <text x="39" y="11">${fmt(ceiling,0)}</text><text x="39" y="62">0</text>
    </g>
    <polygon points="${path}" fill="#83e1d3" stroke="#89e2dc" stroke-width=".8"/>
    <path d="M${x(pos)} 3V61" stroke="#ffde94" stroke-width="1.25"/>
    ${[0,1].map(k=>`<circle cx="${x(pos)}" cy="${y(bounds[day][k])}" r="1.8" fill="#fff2cc"/>`).join('')}
  </svg><small>${keys[0].slice(5).replace('-','/')}　萬 m³　${keys.at(-1).slice(5).replace('-','/')}</small></span>`
}

function readingLabel(r) {
  if(r.kind==='difference')return '事後同日差額換算'
  if(r.kind==='dated'&&r.method==='unresolved'&&
     data.history.strip.readings.filter(x=>x.day.slice(0,4)===r.day.slice(0,4)).length===1)return '僅核一點，無鐘點'
  if(r.kind==='weekly')return '週報截止日'
  return r.time||'原件未列鐘點'
}
function listedVolume(r) {
  return (r.kind==='approximate'?'約 ':'')+fmt(r.volume,2)+' 萬 m³'
}
function stockNotes(day) {
  const strip=data.history.strip
  const readings=strip.readings.filter(r=>r.day===day)
  const range=strip.bounds[day]
  const references=readings.map(r=>link(readingLabel(r)+'　'+listedVolume(r),r.source))
  if(range)references.push('<button data-act="check-levels">三筆原件與算法 ↗</button>')
  return references.length?`<span class="stock-references">${references.join('')}</span>`:''
}
function stockSources() {
  const {readings,bounds}=data.history.strip
  return `<p>點日期回到當天。原件記下的是某一刻的水量，和重建的日末不同。週報只知道統計截止日。差額換算只供比對。</p>
   ${Object.keys(bounds).length?`<p>2002 年春天，水利署的${link('當年報表','https://www.wra.gov.tw/News_Content_Table.aspx?n=5037&s=12952')}列出滿庫有效容量 23,574 萬 m³。2 月 23 日、5 月 18 日及 20 日都有蓄水紀錄，但沒有鐘點。用當天讀值減去全日進水得到日初下界，另用讀值加上全日放水得到上界。兩端之間再用每日進出水重建上下界，淺色帶只畫這個範圍。</p>`:''}
   <p>逐次拿掉一整天的查核值，看它離其他資料推得的範圍有多遠。距離為零只表示相容。破折號表示缺少能比對的日界或同表資料。單位為萬 m³。</p>
   <div class="source-rows">${readings.map(r=>`<div>
    <button data-act="read-stock" data-date="${r.day}">${dated(r.day)}</button>
    <span>${esc(readingLabel(r))}${r.published?`<small>刊出或更新　${esc(r.published.slice(0,16).replace('T',' '))}</small>`:''}</span>
    <span>${link(listedVolume(r),r.source)}</span>
    <small>最小差　${r.min_error===null?'—':fmt(r.min_error,2)}</small>
    </div>`).join('')}</div>`
}
actions['check-levels']=()=>detail('查核當天的蓄水',stockSources())
actions['read-stock']=el=>openHistoric(dayNumber(el.dataset.date))

function renderedDays(result) {
  const range=i=>dated(dayISO(result.a+i))
  const cells=result.records.map(([rain,inflow,release,stock,capacity],i)=>{
    const bound=data.history.strip.bounds[dayISO(result.a+i)]
    const f=v=>Number.isFinite(v)?fmt(v,2):'—'
    return [range(i),f(rain),f(inflow),f(release),bound?f(bound[0])+' 至 '+f(bound[1]):f(stock),f(bound?.[2]??capacity)]
  })
  return `<h3>本期逐日記錄</h3>
    <p>雨量為 mm，其餘為萬 m³。破折號表示該天缺資料或不能重建。</p>`+
      rows(['日期','雨量','進水','放水（推估）','日末（重建）','有效容量'],cells)
}
function eventAt(a,b,i) {
  const hits=eventsWithin(a,b)
  if(!hits.length){
    const picked=data.history.strip.picks.find(w=>w.date&&dayNumber(w.date)<=b&&dayNumber(w.date)+6>=a)
    if(picked){
      const start=dayNumber(picked.date)
      const mean=sevenDayRelease(start)
      if(mean===null)return '<h2>七天放水紀錄不完整</h2><p>無法計算每日平均放水量。</p>'
      return `<p class="event-meta">${dated(picked.date)} 起七天</p><h2>這週讓 AI 猜水庫人員會放多少水</h2>
        <p>真人每天平均放 ${fmt(mean)} 萬 m³（推估）。用前四週的水情，看能不能猜到這個選擇。</p>
        <button class="text" data-act="week-results">看選週方式與猜測 ↓</button>`
    }
    const events=data.history.strip.events
    const n=events.findIndex(e=>e.date>dayISO(b))
    const dest=n<0?events.length-1:n
    return `<p class="event-meta">這段時間未標註事件</p><h2>${n<0?'最近一次':'下一次'}的紀錄</h2>
      <button class="text" data-act="open-event" data-n="${dest}">${markTime(events[dest])}　${esc(events[dest].title)} ↗</button>`
  }
  const selected=hits.find(e=>e.date===dayISO(i))||hits[0]
  const others=hits.filter(e=>e!==selected)
  let text=showEvent(selected)
  if(others.length)text+=`<button class="text" data-act="period-events">另外還有 ${others.length} 件宣布或實施的事 ↗</button>`
  return text
}
actions['period-events']=()=>{
  const c=app.historical,{a,b}=spanOf(c.i,c.scale)
  detail('這段日子發生的事',eventsWithin(a,b).map(e=>showEvent(e)).join(''))
}
// For disputed years draw only ridgelines from the same elevation grid.
// The background deliberately contains no lake level, release stream or city lights.
function unfilledLandscape() {
  const c=$('highland'),d=stage.terrain.shihmen
  if(!c||!c.clientWidth||!d)return
  const w=c.width=Math.round(c.clientWidth*1.2),h=c.height=Math.round(c.clientHeight*1.2)
  const ctx=c.getContext('2d')
  const fade=ctx.createLinearGradient(0,0,0,h)
  fade.addColorStop(0,'#071e28');fade.addColorStop(.52,'#0c3741');fade.addColorStop(1,'#061e26')
  ctx.fillStyle=fade;ctx.fillRect(0,0,w,h)
  let start=0
  for(let y=0;y<d.h;y++){
    start+=d.z[y*d.w]
    if(y%4)continue
    ctx.beginPath()
    let z=start
    for(let x=0;x<d.w;x++){
      if(x)z+=d.z[y*d.w+x]
      const v=x/(d.w-1),height=z*(d.q||1)
      const vertical=h*(.25+.55*y/d.h-.00025*height)
      ctx.lineTo(v*w,vertical)
    }
    ctx.lineTo(w,h);ctx.lineTo(0,h);ctx.closePath()
    ctx.fillStyle=fade;ctx.fill()
    ctx.strokeStyle=y%12?'#79d7cf2e':'#9acccb42';ctx.lineWidth=1;ctx.stroke()
  }
}
function river(){
  const strip=data.history.strip,end=strip.rows.length-1
  const links=[['2002','2002-05-13'],['2004','2004-01-07'],['2015','2015-04-08'],['2021','2021-05-21']]
  mount('river',`<canvas id="highland" aria-hidden="true"></canvas><div class="river-top">
    <div class="river-clock">
      <p class="eyebrow">石門 · 真人水帶 <span class="tag">歷史紀錄</span></p>
      <h1 id="spanDate"></h1>
      <p class="end-stock" id="stock"></p>
      <div class="quick-years"><span>四次缺水</span>${links.map(([y,k])=>
        `<button data-act="river-go" data-date="${k}">${y}</button>`).join('')}</div>
    </div>
    <section class="river-event" id="riverEvent"></section>
   </div>
   <div class="river-deck">
     <div class="volume-row" id="historicalNumbers"></div>
     <div class="band-note"><span>拖動水帶</span><span>點 ● 看抗旱　▲ 看颱洪</span><span>蓄水缺資料就留白</span></div>
     ${stripControls()}
     <div class="river-select">
       <div class="date-pick">
         <button data-act="river-step" data-dir="-1" aria-label="上一期">−</button>
         <input id="historyDate" aria-label="跳到指定日" type="date" min="${strip.first}" max="${strip.last}">
         <button data-act="river-step" data-dir="1" aria-label="下一期">＋</button>
       </div>
       <button class="text" data-act="week-results">AI 猜水庫人員 ↓</button>
     </div>
   </div>`,
   `<p>每天的蓄水是用官方進出水重建的。水帶上的細線標示 2002 年春天的可能範圍，資料對不上的日子留白。真人放水量包含發電與洪水調節。</p>
    <button class="text" data-act="check-levels">對照原件與核對誤差 ↗</button>
    ${catalog('看數字',stripDetail(strip))}
    ${catalog('每一件事的日期與出處',eventList())}
    ${historicWeeks()}
    <div class="next">${pill('換你決定 '+arrow,'start-game',true)}${pill('看 2021 年大旱','go-drought')}</div>`)
  const view=app.historical={scale:'day',i:0}
  const pick=$('historyDate'),slider=$('historySlider')
  const details=$('viewDays').closest('details')
  const number=x=>Number.isFinite(x)?fmt(x):'—'
  const paint=i=>{
    const result=periodData(i,view.scale)
    const {a,b,partial,rain,inflow,release,stock,capacity}=result
    const from=dayISO(a),to=dayISO(b)
    const span=a===b?dated(to):dated(from)+' — '+dated(to).slice(from.slice(0,4)===to.slice(0,4)?5:0)
    const rate=stock===null?null:stock/capacity
    $('spanDate').textContent=span
    $('spanDate').classList.toggle('multi',a!==b)
    const intervals=strip.coverage[to.slice(0,4)]
    const bound=strip.bounds[to]
    const support=intervals?.find(x=>x.first<=to&&to<=x.last)
    const one=support?.count===1?' · 僅核一點':''
    const precise=stock===null?
      `<b>${to.startsWith('2026')?'年表還沒公布':intervals||to.startsWith('2002')?'這段對不上':'這一年對不上'}</b><small>${gapWhy(to.slice(0,4))}。蓄水留白。</small>`:
      `<b>${percent(rate)}</b> ${a===b?'日末':'期末'}蓄水率（重建）<small>剩 ${number(stock)} 萬 m³ · ${rate>1?'超過參考容量，保留原值':'有效容量 '+number(capacity)+' 萬 m³'}${one}</small>`
    const label=bound?`<b>${number(bound[0])} 至 ${number(bound[1])} 萬 m³</b>
      <small>${a===b?'日末':'期末'}可能範圍</small>${boundedGraph(strip.bounds,to)}`:precise
    $('stock').innerHTML=label+stockNotes(to)
    $('stage').classList.toggle('has-bounds',!!bound)
    $('riverEvent').innerHTML=eventAt(a,b,i)
    $('historicalNumbers').innerHTML=[
      ['雨量','mm',rain],['進水','萬 m³',inflow],['放水（推估）','萬 m³',release]
    ].map(([label,u,v])=>`<div><small>${label} · ${u}</small><b>${number(v)}</b></div>`).join('')+
      `<small>${partial?'這期尚未完整，只計所列日期':a===b?'當天紀錄':(b-a+1)+' 天合計'}${rain===null||inflow===null?'，缺值不加總':''}</small>`
    const blocked=stock===null
    $('stage').classList.toggle('no-level',blocked)
    if(blocked){
      stage.opts=null
      if(!$('highland').dataset.painted){
        unfilledLandscape()
        $('highland').dataset.painted='yes'
      }
    }
    else{
      const daily=strip.rows[b]
      stage.set({A:world(rate,daily[2],'human',1),rain:clamp(daily[0]/66),dry:clamp(1-rate),
        camera:{yaw:-.9,pitch:.56,d:6.5,oy:-.12,ox:0}})
    }
    $('cursor').style.left=(i/end*100)+'%'
    slider.value=String(i)
    slider.setAttribute('aria-valuetext',span)
    pick.value=dayISO(i)
    for(const e of $('content').querySelectorAll('[data-act="interval"]'))e.setAttribute('aria-pressed',String(view.scale===e.dataset.k))
    for(const e of $('content').querySelectorAll('[data-act="river-step"]'))e.disabled=e.dataset.dir==='1'?b===end:a===0
    if(details.open)$('viewDays').innerHTML=renderedDays(result)
  }
  view.move=i=>{
    view.i=clamp(Math.round(i),0,end)
    paint(view.i)
  }
  slider.oninput=()=>view.move(+slider.value)
  // A tap near a dot selects the event. A drag keeps continuous daily resolution.
  let tap=null
  slider.addEventListener('pointerdown',e=>{tap={x:e.clientX,y:e.clientY}})
  slider.addEventListener('pointercancel',()=>{tap=null})
  slider.addEventListener('pointerup',e=>{
    if(!tap||Math.hypot(e.clientX-tap.x,e.clientY-tap.y)>6)return
    tap=null
    const bounds=$('band').getBoundingClientRect()
    const closest=strip.events.map((entry,n)=>{
      const date=entry.date.length===7?entry.date+'-15':entry.date
      const x=dayNumber(date)/end*bounds.width,y=({city:.57,farm:.37,storm:.17})[entry.kind]*bounds.height
      return {distance:Math.hypot(e.clientX-bounds.x-x,e.clientY-bounds.y-y),n}
    }).sort((a,b)=>a.distance-b.distance)[0]
    if(closest.distance<15)currentEvent(closest.n)
  })
  pick.onchange=()=>{if(pick.value&&pick.validity.valid)view.move(dayNumber(pick.value));else pick.value=dayISO(view.i)}
  details.ontoggle=()=>{if(details.open)paint(view.i)}
  view.move(dayNumber(app.historyStart||'2021-05-21'))
  delete app.historyStart
  drawBand()
}
window.addEventListener('resize',()=>{if(app.route==='history'){drawBand();unfilledLandscape()}})
actions['week-results']=()=>{
  const heading=document.querySelector('.human-weeks h2')
  heading.tabIndex=-1
  heading.focus({preventScroll:true})
  heading.scrollIntoView({block:'start'})
}
