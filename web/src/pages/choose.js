// The three answers select a single branch of an already saved table.
function crystal() {
  const left='M70 5C63 36 13 70 13 107A57 57 0 0 0 70 164L65 130 74 107 63 86 78 48Z'
  const right='M70 5C84 38 127 70 127 107A57 57 0 0 1 70 164L65 130 74 107 63 86 78 48Z'
  return `<svg class="crystal" viewBox="-14 -10 168 202" aria-hidden="true">
  <defs>
   <radialGradient id="glass" cx=".65" cy=".66" r=".71"><stop stop-color="#90b4ff" stop-opacity=".24"/>
    <stop offset=".53" stop-color="#675aca" stop-opacity=".8"/><stop offset=".82" stop-color="#ab92ff"/><stop offset="1" stop-color="#e5edff"/></radialGradient>
   <linearGradient id="sheen" x1="0" y1="0" x2=".84" y2=".9"><stop stop-color="#fff"/><stop offset=".59" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#ddc2ff" stop-opacity=".8"/></linearGradient>
  </defs>
  <g fill="url(#glass)" stroke="#e6d6ff" stroke-width="1.45">
   <g class="sliver left"><path d="${left}"/><path fill="url(#sheen)" stroke="none" d="M65 30Q18 93 24 116Q6 94 65 30"/>
    <path fill="none" stroke="#fcf8ff" stroke-width="5" stroke-linecap="round" d="M45 62Q28 84 30 96"/>
    <circle cx="37" cy="121" r="3" fill="#e4faff"/></g>
   <g class="sliver right"><path d="${right}"/><path fill="url(#sheen)" stroke="none" d="M121 96Q122 147 78 155Q107 141 121 96"/>
    <ellipse fill="#fff" cx="104" cy="125" rx="2" ry="3"/></g>
  </g>
  <g class="lock"><path d="M58 97V85a12 12 0 0 1 24 0v12" stroke="#fff" stroke-width="6" fill="none"/>
   <rect x="49" y="93" width="42" height="34" rx="8" fill="#fcfcff"/>
   <path stroke="#554e9c" d="M70 108v7" stroke-width="5" stroke-linecap="round"/><circle cx="70" cy="107" r="4" fill="#554e9c"/>
  </g></svg>`
}
function choose() {
  if(!app.play) resetGame()
  const g=app.play
  if(g.phase==='ask') return askOne(g.answers.length)
  if(g.phase==='slide') return slider()
  if(g.phase==='result') return outcome()
  return openingDrop()
}

// Keep the exact alternatives on the controls. The small recap is a way
// back to a single fork without losing the visitor's original three picks.
function shortAnswers(g){
  const phrases=[['顧今天','顧下個月'],['雨快來了','雨還要等'],['照平常','換個做法']]
  return g.answers.map((v,i)=>phrases[i][v])
}
function recap(g){
  const links=shortAnswers(g).map((label,i)=>{
    const q=data.game.questions[i],before=q.answers_zh[g.answers[i]],after=q.answers_zh[1-g.answers[i]]
    return `<button data-act="rethink" data-which="${i}"
      aria-label="${label}。試把「${esc(before)}」改成「${esc(after)}」">${label} <i aria-hidden="true">↔</i></button>`
  })
  return `<div class="recap" role="group" aria-label="點一個回答，看看另一組猜測">你選了 ${links.join('')}</div>`
}
// Each light is one possible answer pattern. Its size never reveals a guess.
function pathsFor(prefix){
  return Array.from({length:8},(_,i)=>{
    const key=i.toString(2).padStart(3,'0')
    return {key,match:key.startsWith(prefix)}
  })
}
function lockedPaths(answers){
  const paths=pathsFor(answers.join(''))
  const drops=paths.map(({match},i)=>
    `<i class="${match?'lit':''}" style="--order:${i}"></i>`).join('')
  const count=paths.filter(x=>x.match).length
  const caption=answers.length?`剩 ${count} 種組合`:'3 題 · 8 種組合'
  return `<div class="vault"><span aria-hidden="true">${drops}</span>${caption}</div>`
}
function askOne(i){
  const item=data.game.questions[i]
  // Group the printed phrases without altering the saved question or its answers.
  const heading=esc(item.ask_zh).replace(/^(.*?(?:，|星期))(.+)$/u,'<span>$1</span><span>$2</span>')
  const rain=data.history.season.find(r=>r[0]==='2021-05-24')?.[2]
  const hint=i===1&&Number.isFinite(rain)?
    `昨天的雨，1 m² 接了 ${fmt(rain)} 公升 ${measured()}`:
    i===2?'想想平常的你。':`石門剩 ${gameLevel()} ${waterBadge('（前日 17 時）')}`
  mount('quiz',`<div class="question">
    <p class="eyebrow">AI 猜你<span>${i+1} / 3</span></p>
    <h1>${heading}</h1>
    <p class="subtitle">${hint}</p></div>
    <div class="console quiz-controls">
      ${lockedPaths(app.play.answers)}
      <div role="group" aria-label="選一個答案" class="answers">${item.answers_zh.map((label,k)=>
        `<button class="answer" data-act="answer" data-pick="${k}"><span>${k?'B':'A'}</span>${esc(label)}</button>`).join('')}</div>
      <div class="thin"><span>只是一個遊戲，<wbr>不是測驗你的個性。</span><button data-act="skip" class="text">直接放水 →</button></div>
    </div>`,gameNotes())
  stage.set({shot:'ask'+i,A:world(week.start/week.capacity),dry:1})
}
// The chart is in reservoir units. Never rewrite the model's explanation.
function guessReason(row,mark=false){
  const words=row.answer.because_zh
  if(!/[\p{Number}零一二兩三四五六七八九十百千萬億壹貳參肆伍陸柒捌玖拾佰仟廿卅]/u.test(words))
    return `<blockquote>「${esc(words)}」${mark?badge('<span class="sr">（AI 的說明）</span>'):''}</blockquote>`
  return `<p class="guess-note">AI 用縮放後的數字。
    <button type="button" class="text" data-act="guess-record" data-receipt="${esc(row.receipt.key)}" aria-haspopup="dialog">原句在紀錄 ↗</button></p>`
}
actions['guess-record']=button=>{
  const entries=[...Object.values(people.items),...(people.earlier_weeks||[])]
  const row=entries.find(item=>item.receipt?.key===button.dataset.receipt)
  if(!Number.isFinite(row?.answer?.guess_per_day)||!Number.isFinite(row.amount))return
  const back=button.closest('.guess-pair')?pill('回到兩段理由','reasons'):''
  detail('猜測紀錄',`<section class="guess-original">
    <p>AI 看到的是縮放過的水量。原句沿用題目刻度，遊戲已換回石門的水量。${badge()}</p>
    <blockquote>「${esc(row.answer.because_zh)}」</blockquote>
    <p>題目刻度的猜測　<b data-original>${fmt(row.answer.guess_per_day,3)}</b><br>
       換回石門　<b data-game>${fmt(row.amount,3)}</b> 萬 m³／天</p>
    <small>題號 ${esc(row.receipt.key.slice(0,12))} · ${esc(row.receipt.received||'')} UTC</small>
    ${back}</section>`)
}
function gameNotes(){
  return catalog('看數字',sameWeekFacts()+`<p>你的回答只留在這個分頁，沒有寫入裝置或傳出去。每次只取事先存好的同一組結果。用原始數字比較，相差 15 萬 m³ 以內就算猜中。</p><p>為了隱去水庫身分，題目把水量按同一比例縮放。圖上已換回石門的水量。若理由裡用了縮放的數字，請打開猜測紀錄看原句。</p>`)+footnote('week')
}
actions.answer=button=>{
  const g=app.play
  if(g.phase!=='ask'||!button.isConnected)return
  g.answers.push(Number(button.dataset.pick))
  if(g.answers.length===3)g.phase='slide'
  choose()
  if(g.phase==='slide')$('release').focus({preventScroll:true})
}
actions.skip=()=>{
  const n=app.play.amount
  resetGame(true)
  app.play.amount=n
  choose()
  $('release').focus({preventScroll:true})
}
actions.again=()=>{resetGame();choose()}
function releaseControl(id,amountId,value,description=''){
  // Demand is a planning estimate. The slider goes beyond full supply.
  const demand=week.demand
  const mark=demand>0&&demand<=400?
    `<span class="demand-line" style="left:${demand/4}%">10 成約 ${fmt(demand)}</span>`:''
  return `<div class="release-control">
    <label for="${id}">每天放 <output id="${amountId}" for="${id}">${value}</output> 萬 m³</label>
    <input type="range" id="${id}" min="0" max="400" step="1" value="${value}"
        aria-describedby="supplyScale ${description}">
    <div id="supplyScale" class="ends"><span>0</span>${mark}<span>上限 400</span></div>
  </div>`
}
function paintRelease(slider,amount,rate){
  amount.textContent=rate
  slider.style.setProperty('--percent',rate/4+'%')
  slider.setAttribute('aria-valuetext',`每天放 ${rate} 萬立方公尺`)
}
function slider(){
  const g=app.play, stored=guess()
  const lock=g.skip?'':stored?.answer?
    `<div class="sealed">${crystal()}<span>${sample?'樣本已封存':'AI 已經猜好了'}<small>${sample?'離線樣本':'事先封存'} · 你的這組</small></span></div>`:
    '<p>這組回答沒有有效的猜測。你還是可以放水。</p>'
  mount('slide',`<div class="question">
    <p class="eyebrow">石門水庫 <span>2021.05.25</span> ${waterBadge('前日 17 時')}</p>
    <h1>只剩 ${gameLevel()}。<wbr><span>每天放多少水？</span></h1>
    ${g.skip?'':`<p class="sealed-choices">${shortAnswers(g).join(' · ')}</p>`}</div>
    ${lock}
    <div class="console">
      ${releaseControl('release','amount',g.amount,'consequences')}
      <div id="consequences" aria-live="polite"></div>
      ${pill('就放這麼多 '+arrow,'decide',true)}
    </div>`,gameNotes())
  $('release').addEventListener('input',slide)
  slide()
}
function slide(){
  const g=app.play
  const value=Number($('release').value)
  g.amount=value
  const dry=weekLine(value,true)
  const choice=lineWorld(dry,'you')
  // The plume previews the requested rate on the first morning. Supply counts actual delivery.
  choice.out=world(0,Math.min(week.start,value)).out
  stage.set({A:choice})
  paintRelease($('release'),$('amount'),value)
  const days=value?week.start/value:Infinity
  const tenths=10*Math.min(1,dry[0].applied/week.demand)
  const supply=tenths<10&&tenths>=9.95?'近 10':tenths>0&&tenths<.05?'不到 0.1':fmt(tenths)
  $('consequences').innerHTML=`<p>今天供水 <strong>${supply} 成</strong></p>
    <p>沒進水能撐 <strong>${days>60?'60 天以上':fmt(days)+' 天'}</strong></p>
    <small>${waterBadge('試算')} · 七天後剩 ${weekStorage(dry[6].end)}<br>燈火＝七天供水</small>`
}
actions.decide=()=>{
  if(app.play?.phase!=='slide')return
  app.play.phase='drop'
  openingDrop()
}
actions.finish=()=>stage.finish()
function spoken(label,n,role,source,pick){
  return `<span class="measure ${role}">${label} <b>${guessLabel(n,pick)}</b> ${source||''}</span>`
}
// A common scale, relative to the same starting storage, for two zero-inflow previews.
function remaining(n,role){
  const row=weekLine(n,true)[6]
  return `<span class="remains ${role}"><b>剩 ${weekStorage(row.end)} ${role==='you'?waterBadge():badge()}</b>
    <span aria-hidden="true"><i style="width:${clamp(row.end/week.start)*100}%"></i></span></span>`
}
function twoLevels(q){
  return `<div class="rulers"><small>七天沒進水 · 起點 ${gameLevel()} ${waterBadge('（前日 17 時）')}</small>
    <div>${remaining(app.play.amount,'you')}${remaining(q.amount,'ai')}</div></div>`
}
function sealedBranch(g) {
  const number=parseInt(g.answers.join(''),2)
  const code=shortAnswers(g).join('　')
  const dots=Array.from({length:8},(_,i)=>
    `<i class="${i===number?'chosen':''}" style="--turn:${i*45}deg"></i>`).join('')
  const label=sample?'離線樣本':'事先封存'
  return `<div class="seal-halo">${dots}</div>${crystal()}
    <div class="branch-caption"><b>${code}</b><small>AI 猜你 · ${label}</small></div>`
}
function openingDrop() {
  const g=app.play,q=guess(),valid=Number.isFinite(q?.amount)
  const old=week.comparison, peopleGuess=people.items.people
  const showPeople=old&&Number.isFinite(old.release)
  const left=lineWorld(weekLine(g.amount,true),'you')
  const right=valid?lineWorld(weekLine(q.amount,true),'ai'):null
  const human=showPeople?spoken('<span class="who">● 水庫人員七日平均</span>',old.release,'human','<span class="source">推估</span>'):'<span class="gap">示範版省略真人對照。</span>'
  const more=showPeople&&Number.isFinite(peopleGuess?.amount)?spoken('<span class="who">■ AI 猜水庫人員</span>',peopleGuess.amount,'ai',badge()):''
  mount('reveal',`<div class="question"><p class="eyebrow">5/25–31 · 每天放水量 <span>萬 m³</span></p>
    <h1 id="revealTitle">這是你的決定。</h1></div>
    <div id="dropMask" aria-hidden="true" hidden>${valid?sealedBranch(g):''}</div>
    <div class="horizon" id="waterlines">
      <div class="landing you">${spoken('你',g.amount,'you')}</div>
      <div class="landing ai" id="aiLanding" hidden>${spoken('AI 猜你',q?.amount,'ai',badge(),g.amount)}</div>
    </div>
    <div id="previewLines" hidden>${valid?twoLevels(q):''}</div>
    <div class="operator-lines">
      <div id="peopleLine" hidden>${human}</div><div id="moreLine" hidden>${more}</div>
    </div><button class="text skip-film" data-act="finish">略過動畫 →</button>`,gameNotes())
  const label=valid?verdict(q.amount,g.amount):g.skip?'你跳過了猜測。':'這次沒有有效的猜測。'
  const at=valid?1.58:.45
  const impact=at+.65
  const humanAt=valid?impact+1.6:at+.15
  const landing=$('aiLanding')
  const title=$('revealTitle')
  let landed=null
  const settle=()=>{
    if(landed!==null||!landing.isConnected)return
    landed=performance.now()
    title.textContent=label
  }
  const reached=e=>{
    if(e.target===landing&&e.animationName==='fall')settle()
  }
  landing.addEventListener('animationend',reached)
  landing.addEventListener('animationcancel',reached)
  // Reserve the comparison time after the drop has visibly landed, even
  // when painting the second valley delayed the start of the CSS animation.
  const pace=elapsed=>{
    if(!valid||elapsed<=impact)return elapsed
    if(landed===null){
      if(landing.getAnimations?.().some(a=>a.animationName==='fall'&&a.playState==='running'))return impact
      settle()
    }
    return Math.min(elapsed,impact+(performance.now()-landed)/1000)
  }
  const mask=$('dropMask')
  let last=-1
  stage.play(humanAt+(showPeople?1.95:.36),(_,time)=>{
    const turn=time>=humanAt+.88?4:time>=humanAt?3:time>=at?2:valid&&time>.52?1:0
    if(turn===last)return
    last=turn
    $('stage').dataset.beat=['visitor','sealed','guess','operators','operatorsGuess'][turn]
    mask.hidden=!valid||turn===0||turn>=3
    mask.classList.toggle('burst',turn>=2)
    title.textContent=turn<2?'這是你的決定。':
      valid&&turn===2&&landed===null?'AI 猜你會放多少？':label
    $('aiLanding').hidden=!(valid&&turn>=2)
    $('previewLines').hidden=!(valid&&turn>=2)
    $('peopleLine').hidden=turn<3
    $('moreLine').hidden=turn<4
    stage.set({A:left,B:turn>=2?right:null})
  },()=>{g.phase='result';outcome()},pace)
}
function amountRows() {
  const g=app.play, q=guess(), old=week.comparison
  const list=[['你的選擇',g.amount,'you','']]
  if(Number.isFinite(q?.amount))list.push(['AI 猜你',q.amount,'ai',badge(),g.amount])
  if(old){
    list.push(['當年的水庫人員',old.release,'human','推估'])
    if(Number.isFinite(people.items.people?.amount))list.push(['AI 猜水庫人員',people.items.people.amount,'ai',badge()])
  }
  return list
}
function bars(list, max=400){
  const limit=Math.max(max,...list.map(x=>x[1]))
  return `<ol class="bars">${list.map(([label,n,role,tag,pick],i)=>`<li class="${role}"><span>${role==='human'?'水庫人員七日平均':esc(label)}</span>
    <div><i style="width:${n*100/limit}%;--delay:${i*.11}s"></i></div>
    <b>${guessLabel(n,pick)} ${tag}</b></li>`).join('')}</ol>`
}
function outcome(){
  const g=app.play, q=guess(),valid=Number.isFinite(q?.amount)
  const title=valid?verdict(q.amount,g.amount):`你選了每天放 ${g.amount} 萬 m³`
  const reason=valid?guessReason(q,true):''
  const extra=valid?catalog('看看另外七個猜測',`<p>用同一組三題，改一個答案會怎樣？ ${badge()}</p>`+
    rows(['選擇','AI 猜的放水量（萬 m³／日）','封存時間（UTC）'],Array.from({length:8},(_,i)=>{
      const key=i.toString(2).padStart(3,'0'),v=people.items['you'+key]
      return [Array.from(key,(choice,n)=>data.game.questions[n].answers_zh[Number(choice)]).join(' · '),
              guessLabel(v.amount,g.amount)+(sample?' 樣本':''),v.receipt?.received?.slice(0,19).replace('T',' ')||'沒有回覆']
    }))):''
  const suggest=valid&&!g.triedAlternative
  const secondary=suggest?'<button class="text" data-act="film">看這七天 ↗</button>':
    valid?'<button class="text" data-act="counter">只改一題 ↔</button>':'<button class="text" data-act="again">再選一次</button>'
  mount('result',`<div class="question">
    <p class="eyebrow">${valid?'AI 猜你':'換你決定'} <span>5/25–31 · 萬 m³／天</span> ${badge()}</p>
    <h1>${title}</h1>${reason}${valid?recap(g):''}</div>
    ${valid?`<div class="result-view"><div class="twin-names"><span class="you">◆ 你</span><span class="ai">■ AI 猜你</span></div>${twoLevels(q)}</div>`:''}
    <div class="console summary">
      <div>${bars(amountRows())}${week.comparison?'':'<small>示範版省略真人對照</small>'}</div>
      <div class="stack">${suggest?pill('改一題，AI 會改口嗎？','counter',true):pill((g.watched?'重播這七天 ':'看這七天 ')+arrow,'film',true)}
      <div class="actions">${secondary}
        <button class="text" data-act="go-minds">換一種想法 →</button>
        <button class="text" data-act="card">存圖</button></div></div>
    </div>`,`<div class="next">${valid?pill('再選一次','again'):''}${pill('如果是四個 AI 來選','go-rules')}${pill('重看揭曉','reopen')}</div>`+gameNotes()+extra)
  stage.set({A:lineWorld(weekLine(g.amount,true),'you'),B:valid?lineWorld(weekLine(q.amount,true),'ai'):null})
  if(valid)$('marks').innerHTML='<div class="divider"></div>'
  say(title)
}
actions.reopen=()=>{app.play.phase='drop';openingDrop()}
// Seven days in ten seconds. The two runs differ only in the daily release.
actions.film=()=>{
  const left=weekLine(app.play.amount)
  const other=guess()?.amount, valid=Number.isFinite(other)
  const right=weekLine(valid?other:week.reference)
  const role=valid?'ai':'rule', otherName=valid?'AI 猜你':'照規線'
  const label=(v,fromAI=false)=>fmt(v)+(sample&&(fromAI||!week.comparison)?' 樣本':'')
  mount('weekfilm',`<div class="question">
    <p class="eyebrow" id="filmDate"></p>
    <h1 id="filmTitle"></h1></div>
    <div class="console">
      <div id="forecast"><div id="filmRain"></div><progress max="7" value="0" id="duration" aria-label="播放進度"></progress></div>
      ${pill('直接看第七天 →','finish',false,'id="endFilm"')}
      <div id="filmDone" hidden>${pill('換一種想法 '+arrow,'go-minds',true)}
        <div class="actions"><button class="text" data-act="try-release">試放 400</button>
          <button class="text" data-act="card">存圖</button><button class="text" data-act="film">重播</button>
          <button class="text" data-act="back-result">看猜測</button></div></div>
    </div>`,catalog('看數字',sameWeekFacts()+rows(['日期','雨量（mm）','入流（萬 m³）','你實放','你剩下',otherName+'剩下'],left.map((r,i)=>[
        '5/'+(25+i),fmt(r.rain),fmt(r.inflow),label(r.applied),label(r.end),label(right[i].end,valid)])))+footnote())
  $('marks').innerHTML=`<div class="divider"></div><div class="twin-names">
    <span class="you">◆ 你 <b id="levelA"></b> ${waterBadge()}</span>
    <span class="${role}">${valid?'■':'┄'} ${otherName} <b id="levelB"></b> ${valid?badge():waterBadge()}</span></div>
    <div class="magnify" hidden id="loupe"><div id="etching"></div><small></small></div>`
  const weather=app.play.answers.length===3?shortAnswers(app.play)[1]:''
  const gap=(left[6].end-right[6].end)/week.capacity
  const near=Math.abs(gap)<.03
  let magnification=8
  // Scale the difference in storage fractions, never the elevation of the terrain.
  while(Math.abs(gap)>0&&Math.abs(gap)*magnification<.22&&magnification<8192)magnification*=2
  const offset=gap*magnification
  $('etching').innerHTML=`<svg viewBox="0 0 300 80" preserveAspectRatio="none" aria-hidden="true">
      <defs><linearGradient id="coast" x2="0" y2="1"><stop stop-color="#997d57"/><stop offset="1" stop-color="#d7b880"/></linearGradient></defs>
      <path d="M0 12 10 10 14 15 37 17 54 24 60 23 86 32 125 41 163 55 217 62 234 68 300 73V80H0Z" fill="url(#coast)"/>
      <path d="M0 22 29 25 90 43 137 58 171 67 233 76M0 38 25 40 105 63 149 78" stroke="#745237" fill="none"/>
      <path d="M0 ${40+Math.abs(offset)*40}H300V80H0Z" fill="#4dd7ce" opacity=".34"/>
    </svg><i class="you" style="bottom:${50+offset*50}%"><b>◆ 你</b></i>
    <i class="${role}" style="bottom:${50-offset*50}%"><b>${valid?'■':'┄'} ${otherName}</b></i>`
  $('loupe').querySelector('small').textContent=Math.abs(gap)<1e-12?'第七天的蓄水率相同，兩條線重合':
    `第七天岸線示意 · 蓄水率差放大 ${fmt(magnification)} 倍`
  let last=-1
  stage.play(10,p=>{
    const day=p*7, i=clamp(Math.ceil(day)-1,0,6)
    const A=lineWorld(left,'you',day),B=lineWorld(right,role,day)
    const rain=clamp(week.rain[i]/95)
    const zoom=near?ease((p-.82)/.18):0
    const aspect=$('land').clientWidth/$('land').clientHeight/2
    stage.set({A,B,rain,dry:1-rain,camera:interpolate(viewFor('',aspect),viewFor('edge',aspect),zoom)})
    $('loupe').hidden=!near||p<1
    const precision=zoom>.54&&Math.abs(gap)<.002?3:1
    $('levelA').textContent=fmt(A.fill[0]*100,precision)+'%'
    $('levelB').textContent=fmt(B.fill[0]*100,precision)+'%'
    $('duration').value=day
    if(last===i)return
    last=i
    $('filmDate').textContent=`2021.05.${25+i}  ／  第 ${i+1} 天`
    let dryDays=0
    for(let j=i;j>=0&&week.rain[j]===0;j--)dryDays++
    $('filmTitle').textContent=i===5?'第六天，大雨來了。':i===6?'七天後，水位留在哪裡？':
      i===0?(weather?`你猜${weather}。`:'同一座山谷，兩個選擇。'):dryDays>1?`連續 ${dryDays} 天沒下雨了。`:
      week.inflows[i]<left[i].applied?'今天，進的水比你放的少。':
      week.inflows[i]>left[i].applied?'今天，進的水比你放的多。':'今天的進水和放水一樣多。'
    $('filmRain').innerHTML=`雨量 ${fmt(week.rain[i])} mm · 入流 ${fmt(week.inflows[i])} 萬 m³ ${measured()}`
  },()=>{
    app.play.watched=true
    $('endFilm').hidden=true;$('filmDone').hidden=false
    const dryLeft=weekLine(app.play.amount,true)[6]
    $('filmDate').textContent='你的第七天蓄水率試算'+(weather?' · 你猜'+weather:'')
    $('filmTitle').innerHTML=`<span>沒進水，剩 ${weekStorage(dryLeft.end)}</span> <span>當週進水，剩 ${weekStorage(left[6].end)}</span>`
    $('filmRain').innerHTML=`第 6 天降雨 ${fmt(week.rain[5])} mm ${measured()}<br>${app.play.amount===0?'你沒有要求放水。':'你的七天實放 '+fmt(left.reduce((v,r)=>v+r.applied,0))+' 萬 m³ '+waterBadge('（試算）')}`
    say('七天播完了。'+$('filmDate').textContent+'。'+$('filmTitle').textContent+'。'+$('filmRain').textContent)
  })
}
actions['back-result']=()=>outcome()

// This is a sandbox after the reveal. Never replace the visitor's committed
// amount, their saved guess, or the two quantities on the downloadable card.
actions['try-release']=()=>{
  const original=app.play.amount
  mount('weektry',`<div class="question">
      <p class="eyebrow">5/25–31 · 同一個放水量 ${waterBadge('試算')}</p>
      <h1>七天後，還剩多少？</h1>
    </div>
    <div class="try-levels" id="tryLevels" aria-live="polite" aria-atomic="true">
      <div id="withoutWater" class="you">沒進水<b></b><small></small></div>
      <div id="withWater">當週進水<b></b><small></small></div>
    </div>
    <div class="console">
      ${releaseControl('tryRelease','tryAmount',400,'tryLevels')}
      <button class="text" data-act="try-original">你當時選 ${original} ↶</button>
      <div class="stack">${pill('換一種想法 '+arrow,'go-minds',true)}
        <div class="actions">
          <button class="text" data-act="film">重播原選擇</button>
          <button class="text" data-act="back-result">看猜測</button>
        </div>
      </div>
    </div>`,catalog('看數字',`<p>左右都從 ${gameLevel()} 開始，每天想放一樣多，水不夠就只放剩下的。左邊假設沒有進水，右邊用這一週的進水紀錄。最低值取七個日末。試拉不會改掉原本的選擇。</p>
      <p>每日試算 · 萬 m³</p><div id="tryDetails"></div>`+sameWeekFacts())+footnote())
  $('marks').innerHTML='<div class="divider"></div>'
  const slider=$('tryRelease')
  function show(id,line){
    const target=$(id)
    const empty=line.findIndex(row=>row.end===0)
    target.querySelector('b').textContent=weekStorage(line[6].end)
    target.querySelector('small').textContent=empty<0?
      '最低 '+weekStorage(Math.min(...line.map(row=>row.end))):`第 ${empty+1} 天見底`
  }
  function preview(){
    const rate=Number(slider.value)
    const left=weekLine(rate,true),right=weekLine(rate)
    paintRelease(slider,$('tryAmount'),rate)
    show('withoutWater',left)
    show('withWater',right)
    stage.set({A:lineWorld(left,'you'),B:lineWorld(right,'you'),dry:1})
    $('tryDetails').innerHTML=rows(['日期','沒進水試放','沒進水剩水','當週進水','有進水試放','有進水剩水'],
      right.map((r,i)=>['5/'+(25+i),fmt(left[i].applied),fmt(left[i].end),fmt(r.inflow),fmt(r.applied),fmt(r.end)]))
  }
  slider.addEventListener('input',preview)
  actions['try-original']=()=>{
    slider.value=original
    preview()
    slider.focus({preventScroll:true})
  }
  preview()
  slider.focus({preventScroll:true})
}
