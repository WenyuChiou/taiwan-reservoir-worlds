// Hand-drawn charts are an optional second layer. They also work without a canvas.
const arms=[
  ['none','沒有規則','不給規線','10 6'],
  ['reference','當參考','可以不照做','2 6'],
  ['must','要遵守','題目要求遵守',''],
  ['gate','有把關','違規會退回','']
]
const zoneNames={above_upper:'超過上限',upper_to_lower:'上下限之間',
  lower_to_severe:'下限到嚴重下限',below_severe:'低於嚴重下限'}
function armName(key){return arms.find(r=>r[0]===key)?.[1]||'未知'}
function dated(value){return value?.replaceAll('-','.')||'日期未提供'}
function markNumber(value,unit='',source=badge(),precision=1){
  return Number.isFinite(value)?`<strong>${fmt(value,precision)}</strong>${unit} ${source}`:'沒有資料'
}
function qty(value,precision=1){return markNumber(value,' 萬 m³',badge(),precision)}
const shown=(value,d=1)=>Number.isFinite(value)?fmt(value,d)+(sample?' 樣本':''):'沒有資料'
const chartData=new Map()
function chart(id,title,unit,dates,lines,options={}){
  const {rain=false,bands=false,month=false,action='',limit=null}=options
  const W=786,H=214,x0=71,y0=16
  const min=Math.min(0,...lines.flatMap(l=>l.values).filter(Number.isFinite))
  const top=limit||Math.max(1,...lines.flatMap(l=>l.values).filter(Number.isFinite))
  const x=i=>x0+W*i/Math.max(1,dates.length-1)
  const y=v=>y0+H*(rain?(v-min)/(top-min):1-(v-min)/(top-min))
  const linePath=values=>values.map((v,i)=>!Number.isFinite(v)?'':
    (Number.isFinite(values[i-1])?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)).join('')
  const trace=lines.map((l,j)=>{
    let path=linePath(l.values)
    if(rain)path=l.values.map((v,i)=>Number.isFinite(v)?`M${x(i).toFixed(2)} ${y0}V${y(v).toFixed(2)}`:'').join('')
    return `<path d="${path}" stroke="${l.color}" fill="none" stroke-width="${l.bold?4:2.3}" stroke-dasharray="${l.dash||''}" stroke-linejoin="round"/>`
  }).join('')
  const fills=bands?[0,1,2].map(i=>`<path d="${linePath(lines[i].values)}L${x(dates.length-1)} ${y0+H}H${x0}Z" fill="${['#23464d','#3a4255','#643f49'][i]}"/>`).join(''):''
  const ticks=Array.from({length:4},(_,i)=>{
    const v=min+(top-min)*i/3,at=y(v)
    return `<path d="M${x0} ${at}h${W}" stroke="#b7e8ec2b"/><text x="62" y="${at+6}" text-anchor="end">${fmt(v,0)}</text>`
  }).join('')
  const indices=month?dates.map((_,i)=>i):Array.from({length:6},(_,i)=>Math.round((dates.length-1)*i/5))
  const along=indices.map((i,k)=>`<text x="${x(i)}" y="263" text-anchor="${k===0?'start':k===indices.length-1?'end':'middle'}">${esc(month?dates[i]:dates[i].slice(5).replace('-','/'))}</text>`).join('')
  const legend=lines.map(l=>`<span><svg aria-hidden="true" viewBox="0 0 33 10"><path stroke-width="${l.bold?4:2.3}" stroke="${l.color}" stroke-dasharray="${l.dash||''}" d="M1 5H32"/></svg>${esc(l.name)} ${l.tag||''}</span>`).join('')
  const table=()=>rows([month?'月底':'日期',...lines.map(l=>l.name+'（'+unit+'）')],dates.map((date,i)=>[date,...lines.map(l=>
    Number.isFinite(l.values[i])?fmt(l.values[i])+(l.sample&&sample?' 樣本':''):'沒有資料')]))
  chartData.set(id,{lines,dates,action,unit,table})
  return `<figure class="chart" data-chart="${id}">
   <figcaption>${esc(title)}<span>${esc(unit)}</span></figcaption>
   <div class="legend">${legend}</div><div class="scroll-graph">
   <svg role="img" aria-label="${esc(title)}" viewBox="0 0 890 275" class="plot" data-trace="${id}">
    ${fills}${ticks}${trace}${along}
    <path class="pin" d="M0 10V232" transform="translate(71 0)" stroke="#eaf9f3" stroke-width="1.7"/>
    <rect fill="transparent" x="${x0}" y="${y0}" width="${W}" height="${H}"/>
   </svg></div>
   <div class="inspect"><input type="range" aria-label="${esc(title)}，移動讀值" min="0" max="${dates.length-1}" value="0" step="1">
   <output></output></div>
   <div class="actions">${action?pill('到這一天','open-day'):''}<button type="button" class="text" data-act="enlarge">放大圖表 ↗</button></div>
   <details><summary>看表格</summary><div class="sheet"></div></details></figure>`
}
function chartValue(container,index){
  const info=chartData.get(container.dataset.chart)
  if(!info)return
  const {lines,dates,unit}=info,i=clamp(index,0,dates.length-1)
  const input=container.querySelector('input')
  input.value=i
  const p=i/Math.max(1,dates.length-1)
  input.style.setProperty('--percent',p*100+'%')
  input.setAttribute('aria-valuetext',dates[i])
  container.querySelector('.pin').setAttribute('transform',`translate(${71+786*p} 0)`)
  const read=lines.map(l=>l.name+' '+(Number.isFinite(l.values[i])?
    fmt(l.values[i])+' '+unit+(l.sample&&sample?' 樣本':''):'沒有資料')).join('　')
  container.querySelector('output').textContent=dates[i]+'　'+read
}
function charts(root){
  root.querySelectorAll('.chart').forEach(figure=>{
    const svg=figure.querySelector('.plot')
    const input=figure.querySelector('input')
    const expand=figure.querySelector('details')
    expand.addEventListener('toggle',()=>{
      if(expand.open&&!expand.querySelector('table')){
        expand.querySelector('.sheet').innerHTML=chartData.get(figure.dataset.chart).table()
      }
    })
    const set=e=>{
      const pos=svg.getBoundingClientRect()
      chartValue(figure,Math.round(((e.clientX-pos.left)*890/pos.width-71)/786*Number(input.max)))
    }
    svg.addEventListener('pointermove',e=>{if(e.pointerType==='mouse')set(e)})
    input.addEventListener('change',()=>{
      const scroll=figure.querySelector('.scroll-graph')
      if(scroll.scrollWidth>scroll.clientWidth)
        scroll.scrollLeft=(71+786*Number(input.value)/Number(input.max))*svg.clientWidth/890-scroll.clientWidth/2
    })
    svg.addEventListener('click',e=>{
      set(e)
      if(chartData.get(figure.dataset.chart).action)jumpDay(figure)
    })
    input.addEventListener('input',()=>chartValue(figure,Number(input.value)))
    chartValue(figure,Number(input.value))
  })
}
function jumpDay(figure){
  const info=chartData.get(figure.dataset.chart)
  app.date=info.dates[Number(figure.querySelector('input').value)]
  navigate(info.action)
}
actions['open-day']=el=>jumpDay(el.closest('figure'))
actions.enlarge=el=>{
  const f=el.closest('figure')
  const i=Number(f.querySelector('input').value)
  const copy=f.cloneNode(true)
  copy.querySelector('[data-act=enlarge]').remove()
  copy.querySelector('details').open=false
  copy.querySelector('.sheet').replaceChildren()
  detail('放大圖表',copy.outerHTML)
  charts($('modal'));chartValue($('modal').querySelector('figure'),i)
}
function curveChart(){
  const rows=data.history.curve
  const lines=[['upper','上限','#a7e8dd',''],['lower','下限','#dae9ee','9 5'],['severe','嚴重下限','#e2bffd','3 5']]
  return `<p>水越少，能放的水也越少。這個情境一律用 2022 年規線。${esc(week.rule_note)}。</p>`+
    chart('curves','石門水庫每月底的蓄水規線','萬 m³',rows.map(r=>r.month+'月'),
    lines.map(([k,name,color,dash])=>({name,color,dash,values:rows.map(r=>r[k])})),{month:true,bands:true,limit:21000})
}
function comparisonCharts(){
  const axis=data.history.season.map(r=>r[0])
  const groups=arms.map(([key,name,tip,dash])=>({
    name,color:ink.ai,values:axis.map((_,i)=>!sample?policy.arms[key].days[i]?.end:null),dash,bold:key==='gate'
  }))
  if(sample)return '<p>四條線尚無正式決定。示意圖不顯示模型數字。</p>'
  return chart('four-history','四種管法的每日蓄水','萬 m³',axis,groups,{action:'rules'})
}
function historicalCharts(){
  const dates=data.history.season.map(r=>r[0]),base=policy.baselines.rule
  const opts={action:'drought'}
  const human=policy.comparison
  const value=(key,measuredKey)=>[
    ...(human&&measuredKey?[{name:measuredKey==='storage'?'真人（重建）':'真人（推估）',color:ink.human,values:human.map(d=>d[measuredKey])}]:[]),
    {name:'照規線',color:ink.rule,dash:'10 6',values:base.map(d=>d[key]),sample:!human,tag:waterBadge('試算')}
  ]
  let html=curveChart()
  html+=chart('storage','每天夜裡還有多少水','萬 m³',dates,value('end','storage'),opts)
  html+=chart('rain','集水區雨量','mm',dates,[{name:'雨量',values:data.history.season.map(r=>r[2]),color:'#abe1ff',tag:measured()}],{...opts,rain:true})
  html+=chart('inflow','每天流進水庫的水','萬 m³',dates,[{name:'進水',values:data.history.season.map(r=>r[1]),color:'#86e7db',tag:measured()}],opts)
  html+=chart('release','每天實際能放的水','萬 m³',dates,value('applied','release'),opts)
  html+=chart('shortage','比計畫少供多少','萬 m³',dates,value('shortage'),opts)
  if(base.some(r=>r.spill>0))html+=chart('overflow','滿出來的水','萬 m³',dates,value('spill'),opts)
  return html+`<p>沒有可核對的水位庫容表，不用公尺換算蓄水量。${human?'真人採官網可再利用的三項出流，蓄水分段重建。4 月 15 日到 5 月 4 日缺換表時間，藍線在這裡斷開。':'這份遊戲示範省略了真人對照。'}歷史圖只放觀測與程式對照，四條 AI 情境另外看。</p>`
}
