// Only known codes appear on screen. Provider error messages can contain arbitrary text.
function failureReason(record){
  const code=record.failure
  if(code==='no complete answer')return '模型沒有答完'
  if(code==='refused')return '模型拒答'
  if(code==='timeout')return '連線逾時'
  if(code==='invalid format'||code==='invalid_format')return '格式錯誤'
  if(typeof code==='string'&&code.includes('429'))return '服務暫停接收'
  return '沒有可用的模型回答'
}
function decisionStatus(record){
  if(record.status==='model_failed')return failureReason(record)+'。這次沒有有效答案。先沿用前一期，沒有前一期就用計畫量。有把關時另守上限。這段不列入比較。'
  if(record.rule_check?.decided_by==='code_no_calls_left'){
    const fallback=Number.isFinite(record.rule_check.limit_per_day)?'規線上限':'計畫量'
    return '發問額度已用完，程式採用'+fallback+'。沒有再問 AI。'
  }
  if(record.rule_check?.decided_by?.startsWith('code'))return '這次由程式代為決定。'
  return ''
}

// Validate immutable replay inputs before the first draw, including the calendar shape.
// Nulls in the historical strip can be correct. A missing day in the game cannot be.
function replayProblem(){
  data=JSON.parse($('replay').textContent)
  ;({week,people,policy}=data)
  const {history,info,reservoirs,game,minds}=data
  sample=info.sample
  if(typeof sample!=='boolean'||[week,people,policy,reservoirs].some(o=>o.sample!==sample)||
     people.track!=='check'||week.track!=='policy'||policy.track!=='policy'||
     info.track!=='index'||reservoirs.track!=='index')return '檔案來源或資料類型不一致。'
  if(!(week.capacity>0&&Number.isFinite(week.start)&&week.demand>0)||
    [week.rain,week.inflows,week.adjustments].some(a=>a.length!==7||!a.every(Number.isFinite)))return '石門遊戲那週的進水、雨量、修正量或起點不完整。'
  if(minds.length!==4||game.questions.length!==3||!minds.every(m=>people.items['mind_'+m.id])||
     !Array.from({length:8},(_,k)=>people.items['you'+k.toString(2).padStart(3,'0')]).every(Boolean))return '問題和回答的清單不完整。'
  if(history.curve.length!==12||history.season.length!==308||
     [policy.capacity,policy.demand,policy.baselines.full,policy.baselines.rule].some(a=>a.length!==308))return '日表和決定的日期對不上。'
  if(history.strip.rows.length!==dayNumber(history.strip.last)+1||
     !history.strip.rows.every(row=>Array.isArray(row)&&row.length===5))return '日表和決定的日期對不上。'
  const {readings,first,last,events,picks,coverage,rows}=history.strip
  const supported=d=>typeof d==='string'&&Number.isInteger(dayNumber(d))&&
    rows[dayNumber(d)]&&dayISO(dayNumber(d))===d
  if(first!=='2015-01-01'||!supported(last)||!coverage||'bounds' in history.strip||
     !Array.isArray(events)||events.length!==10||events.some(e=>!supported(e.date)||
       ['announced','pause','end'].some(key=>key in e&&!supported(e[key])))||
     !Array.isArray(picks)||picks.length!==2||picks[0].date!=='2015-03-23'||
     picks[1].date!=='2021-05-25'||picks.some(p=>p.year!==+p.date.slice(0,4)))return '歷史日期或選週不一致。'
  if(!Array.isArray(readings)||!readings.length||
    readings.some(r=>!supported(r.day)||!Number.isFinite(r.volume)||r.volume<=0||
      (r.time!==null&&!/^([01]\d|2[0-3]):[0-5]\d$/.test(r.time))||
      typeof r.source!=='string'||!r.source.startsWith('https://')))return '缺少蓄水查核紀錄。'
  // A daily water level is admissible only within a checked segment.
  const backed=new Set()
  for(const [year,spans] of Object.entries(coverage)){
    if(year==='2018'||!Array.isArray(spans))return '蓄水與可核對時段不一致。'
    for(const span of spans){
      if(!supported(span.first)||!supported(span.last)||span.first>span.last||
         !span.first.startsWith(year+'-')||!span.last.startsWith(year+'-')||
         !Number.isInteger(span.count)||span.count<1)return '蓄水與可核對時段不一致。'
      for(let i=dayNumber(span.first);i<=dayNumber(span.last);i++)backed.add(i)
    }
  }
  if(rows.some((r,i)=>backed.has(i)?
      !Number.isFinite(r[3])||!Number.isFinite(r[4])||r[4]<=0||r[3]<0||r[3]>1.05*r[4]:
      r[3]!==null||r[4]!==null))return '蓄水與可核對時段不一致。'
  if(!Array.isArray(reservoirs.items))return '水庫清單不完整。'
  for(const branch of [week,policy]){
    for(const [key] of arms){
      const arm=branch.arms[key]
      if(!Array.isArray(arm.days)||!Array.isArray(arm.records)||!arm.stats||
          arm.records.some(r=>r.sample!==sample||r.track!=='policy'||r.scenario?.arm!==key||
            !Array.isArray(r.rejected)||!r.period?.from||!r.period.to||!r.rule_check?.decided_by||
            !Array.isArray(r.input?.fields)||!Array.isArray(r.model?.receipts)||
            !Array.isArray(r.steps)||!r.record_sha256))return '放水紀錄不完整。'
      const at=i=>branch===week?dayISO(dayNumber('2021-05-25')+i):history.season[i]?.[0]
      const n=arm.days.length,limit=branch===week?7:308
      if(n>limit||arm.days.some((r,i)=>r.date!==at(i))||
         (n===limit?!!arm.stopped:arm.stopped!==at(n)))return '日表和決定的日期對不上。'
    }
  }
  return ''
}
function loadLandscape(){
  const map=JSON.parse($('terrain').textContent)
  const vector=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(Number.isFinite)
  const point=v=>vector(v,2)
  const path=v=>Array.isArray(v)&&v.length>=2&&v.every(point)
  const dim=n=>Number.isInteger(n)&&n>1
  const grid=g=>dim(g.w)&&dim(g.h)&&vector(g.z,g.w*g.h)&&vector(g.bbox,4)
  const {shihmen:d,taiwan,coast}=map
  if(!grid(d)||!grid(taiwan)||!Array.isArray(coast)||!coast.length||!coast.every(path)||
     !point(d.lip)||!point(d.toe)||!path(d.up)||!path(d.down)||!(d.cell>0&&d.cx>0)||
     !Array.isArray(d.lakes)||d.lakes.length!==1)throw Error('Incomplete terrain')
  const {full,c,lv,rle}=d.lakes[0]
  if(!Number.isFinite(full)||!point(c)||!vector(lv,21)||lv.some((z,i)=>i&&z<=lv[i-1])||
     !Array.isArray(rle)||rle.length<2||rle.some((n,i)=>!Number.isSafeInteger(n)||n<(i?1:0))||
     rle.reduce((total,n)=>total+n,0)>d.z.length)throw Error('Incomplete lake')
  return map
}
