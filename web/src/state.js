// The full game state lives in this module's memory. Hashes contain routes only.
const $ = id => document.getElementById(id)
const clamp = (v, lo=0, hi=1) => Math.max(lo,Math.min(hi,v))
const mix = (a,b,p) => a+(b-a)*p
const ease = v => (v=clamp(v), v*v*(3-2*v))
const esc = value => String(value??'').replace(/[&<>"']/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const fmt = (n, digits=1) => Number.isFinite(n) ? Number(n.toFixed(digits)).toLocaleString('zh-TW',{maximumFractionDigits:digits}) : '？'
const percent = n => fmt(n*100)+'%'
const stopMotion = matchMedia('(prefers-reduced-motion:reduce)')
const actions = Object.create(null)
const app = {route:'', play:null, hot:null, seen:new Set(), pageTime:0}
const ink = {you:'#ffd166',ai:'#e2c4ff',human:'#80d8ff',rule:'#d3d9d9'}
let data, week, people, policy, sample, stage
const badge = (fallback='') => sample ? '<span class="sample">樣本</span>' : fallback
const waterBadge = (fallback='') => week.comparison?fallback:badge(fallback)
const measured = () => '<span class="tag">真的紀錄</span>'
function pill(text, action, primary=false, rest='') {
  return `<button type="button" class="${primary?'primary':'ghost'}" data-act="${action}" ${rest}>${text}</button>`
}
const arrow='<i aria-hidden="true">↗</i>'
const logo=`<svg viewBox="0 0 46 36" class="logo" aria-hidden="true"><path d="M2 20 15 5l8 9L33 2l11 17M4 25q6-4 13 0t13 0t13 0M11 31q5-3 11 0t11 0"/></svg>`
function catalog(title, body, open=false) {
  return `<details class="info" ${open?'open':''}><summary>${title}</summary><div>${body}</div></details>`
}
function rows(labels, entries) {
  return `<div class="tablewrap"><table><thead><tr>${labels.map(t=>`<th scope="col">${esc(t)}</th>`).join('')}</tr></thead>
    <tbody>${entries.map(r=>`<tr>${r.map((x,i)=>`<td data-title="${esc(labels[i])}">${esc(x)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`
}
function say(text) { $('notice').textContent=text }
function detail(title, content) {
  const modal=$('modal')
  modal.innerHTML=`<header><h2 id="modalTitle">${title}</h2>${pill('關閉 ×','close')}</header><div class="inside">${content}</div>`
  modal.setAttribute('aria-labelledby','modalTitle')
  modal.showModal()
}
actions.close=()=>$('modal').close()
function resetGame(skip=false) {
  const actual=week.comparison?.release
  app.play={answers:[],skip,amount:Math.round(actual)===120?137:120, phase:skip?'slide':'ask'}
}
function guess(){
  const g=app.play
  return g?.answers.length===3 && !g.skip ? people.items['you'+g.answers.join('')] : null
}
// Do not round a near miss onto the inclusive limit, or a small gap to zero.
function guessDigits(distance){
  return (distance>0&&distance<.051)||Math.abs(distance-15)<.051?3:1
}
function guessLabel(n,pick){
  if(!Number.isFinite(n)||!Number.isFinite(pick))return fmt(n)
  const digits=guessDigits(Math.abs(n-pick)),rounded=Number(n.toFixed(digits))
  if(n!==rounded&&(rounded===pick||Math.abs(rounded-pick)===15)){
    return (n>rounded?'＞':'＜')+fmt(rounded)
  }
  return fmt(n,digits)
}
function guessGap(distance){
  const value=fmt(distance,guessDigits(distance))
  if(distance>0&&value==='0')return {bound:'不到 ',value:'0.001'}
  if(distance!==15&&value==='15')return {bound:distance>15?'超過 ':'不到 ',value}
  return {bound:'',value}
}
function verdict(q, pick) {
  if(!Number.isFinite(q)) return '這次沒有猜測'
  const distance=Math.abs(q-pick)
  const key=distance<=15?'up_to_15':q>pick?'more':'less'
  const {bound,value}=guessGap(distance)
  if(bound){
    const label=distance<=15?'AI 猜中你了':q>pick?'AI 猜多了':'AI 猜少了'
    return `${label}，差${bound}${value}`
  }
  return data.game.verdict_zh[key].replace('{n}',value)
}
// Daily continuity in units of 10,000 m³. The slider preview assumes zero new water.
function weekLine(request,dry=false) {
  let stock=week.start
  return week.inflows.map((observed,i)=>{
    const inflow=dry?0:observed, correction=dry?0:week.adjustments[i]
    const start=stock, available=Math.max(0,start+inflow+correction)
    const applied=Math.min(request,available)
    const spill=Math.max(0,available-applied-week.capacity)
    stock=Math.max(0,available-applied-spill)
    return {start,end:stock,inflow,applied,spill,capacity:week.capacity,
      demand:week.demand,rain:dry?0:week.rain[i],requested:request}
  })
}
function world(fill,release=0,role='human',supply=release/week.demand) {
  return {fill:[clamp(fill)],out:Math.pow(clamp(release/400),.69),role,supply:clamp(supply)}
}
function lineWorld(line,role,day=7) {
  const k=clamp(Math.ceil(day)-1,0,line.length-1), d=line[k]
  const t=clamp(day-k)
  const delivered=line.slice(0,k).reduce((sum,a)=>sum+Math.min(a.applied,a.demand),0)+Math.min(d.applied,d.demand)*t
  return world(mix(d.start,d.end,t)/d.capacity,d.applied,role,day>0?delivered/(day*d.demand):0)
}
function link(text,url) {
  return `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`
}
// At 257 a day, the dry run ends with 4 units (0.02%). Reserve zero for an empty valley.
function weekStorage(volume){
  const share=volume*100/week.capacity
  if(share>0&&share<.005)return '不到 0.005%'
  return fmt(share,share>0&&share<.05?2:1)+'%'
}
function gameLevel(){
  return percent(week.start/week.capacity)
}
function historicalCapacity(date){
  return data.history.strip.rows[dayNumber(date)]?.[4]??null
}
function sameWeekFacts() {
  return `<p>5 月 25 日上午，遊戲從 ${fmt(week.start)} 萬 m³ ${waterBadge('（前日 17 時）')} 開始，容量約 ${fmt(week.capacity)} 萬 m³ ${waterBadge()}，還有 ${gameLevel()}。每天的計畫用水 ${fmt(week.demand)} 萬 m³ ${waterBadge('（推估）')}。決定前的滑桿假設七天沒有進水。播放時才放入當週每天的進水。</p>
    ${week.comparison?`<p>這是${link('前一天下午五點記下的水量','https://news.ebc.net.tw/news/living/262394')}。到午夜還有七小時，沒有整段的進出水紀錄，就不往前推算。真人水帶從後來的年末數字倒算，5 月 24 日結束時還有 ${fmt(data.history.strip.rows[dayNumber('2021-05-24')][3])} 萬 m³（重建），按 ${fmt(historicalCapacity('2021-05-24'))} 萬 m³ 計算蓄水率。同一天的兩個數字，讀取時間與算法都不同。</p>`:''}
    <p>1 萬 m³ 是一千萬公升。以每人每天 282 公升換算，約是 3.5 萬人用一天的水。${link('水利署的統計說明','https://www.wra.gov.tw/News_Content.aspx?n=2868&s=6999')}</p>`
}
const noOperators='這份示範省略了真人對照。日表仍可到「真人水帶」查閱。'
function footnote(scale=''){
  const note=scale==='week'?(week.comparison?
    '水庫人員的放水量取 5 月 25 日至 31 日的七日平均（推估）。':noOperators):
    scale==='day'?'真人放水採用當天的放水量（推估），包含發電和洪水調節。':''
  return `<p class="limits">${sample?'AI 的數字與說明來自離線樣本，沒有問模型。':'只重播事先存好的回答。'}${note}${week.rule_note?esc(week.rule_note)+'。':''}</p>`
}
