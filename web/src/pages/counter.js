// Flip one bit against the visitor's original answers, not the previous trial.
// Both columns are cached guesses. The player's chosen release is never edited.
function compareGuesses(g,original,{before,after,row},index){
  const fixed=shortAnswers(g).filter((_,i)=>i!==index)
  const view=(label,reply)=>{
    const amount=reply.amount
    return `<section>
      <div class="paired-choice"><strong>${esc(label)}</strong>
        <span>AI 猜 <b>${guessLabel(amount,g.amount)}</b> ${badge()}</span></div>
      <div class="guess-band" aria-hidden="true"><i style="width:${amount/4}%"></i></div>
      ${guessReason(reply)}
    </section>`
  }
  detail('為什麼這樣猜？',`<div class="guess-pair" style="--pick:${g.amount/4}%">
    <p>金線是你選的 <strong>${g.amount}</strong> 萬 m³／天</p>
    ${view('原本 · '+before,original)}${view('換成 · '+after,row)}
    <p>另兩題沒變 · ${fixed.join('、')}</p>
    <small>${sample?'每組各一份離線樣本。':'每組各一份預存的回答。'}換了一個答案，也無法斷定這就是 AI 改猜的原因。</small>
  </div>`)
}
// Explore every saved combination after the reveal. No new play is recorded.
function eightPaths(g){
  const original=g.answers.join('')
  const items=pathsFor(original).map(({key,match})=>{
    const answers=Array.from(key,Number)
    const labels=answers.map((v,i)=>data.game.questions[i].answers_zh[v])
    const amount=people.items['you'+key]?.amount
    const valid=Number.isFinite(amount)
    const value=valid?guessLabel(amount,g.amount):'缺答'
    const path='M31 2C27 17 5 34 5 52A26 26 0 1 0 57 52C57 34 35 17 31 2Z'
    const height=valid?76*clamp(amount/400):0
    const title=`${match?'你原本的回答，':''}${labels.join('，')}，${valid?'AI 猜 '+value+' 萬立方公尺一天':value}`
    const html=`<button class="possibility${match?' original':''}" data-act="explore" data-path="${key}"
       aria-label="${esc(title)}" aria-pressed="${match}">
       <svg viewBox="0 0 62 82" aria-hidden="true">
        <defs><clipPath id="fill-${key}"><path d="${path}"/></clipPath></defs>
        <path d="${path}" fill="#12273e" stroke="currentColor" stroke-width="2" ${valid?'':'stroke-dasharray="4 4"'}/>
        <g clip-path="url(#fill-${key})">
          <rect y="${78-height}" width="62" height="${height}" fill="url(#tide)"/>
          ${height?`<path d="M0 ${78-height}h62" fill="none" stroke="#eee5ff" stroke-width="2"/>`:''}
        </g>
        <path d="M13 49Q14 42 21 34" stroke="#eff7ff" opacity=".72" stroke-linecap="round" stroke-width="3" fill="none"/>
       </svg>
       <b>${value}</b>${match?'<small>你這組</small>':''}</button>`
    return {key,answers,amount,value,valid,html}
  })
  const switches=g.answers.map((_,i)=>
    `<button type="button" data-act="branch" data-question="${i}"></button>`).join('')
  detail('八個平行的你',`<div class="possibilities">
    <svg width="0" height="0" aria-hidden="true"><defs>
      <linearGradient id="tide" x2="0" y2="1"><stop stop-color="#dfd6ff"/><stop offset="1" stop-color="#7561c4"/></linearGradient>
    </defs></svg>
    <div class="forks" role="group" aria-label="改一個回答">${switches}</div>
    <div class="variant" role="status" id="variant"></div>
    <div class="shelf" role="group" aria-label="八組猜測，每天放水量，萬立方公尺">${items.map(item=>item.html).join('')}</div>
    <small>${sample?'離線樣本':'預存猜測'} · 每滴一組回答 · 滿滴 400 萬 m³／天</small>
  </div>`)
  const buttons=[...$('modal').querySelectorAll('[data-path]')]
  const questions=[...$('modal').querySelectorAll('[data-question]')]
  let current=original
  function visit(key){
    const item=items.find(x=>x.key===key)
    if(!item)return
    current=key
    buttons.forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.path===key)))
    questions.forEach((b,i)=>{
      const q=data.game.questions[i],v=item.answers[i]
      b.setAttribute('aria-label',`${q.answers_zh[v]}，換成${q.answers_zh[1-v]}`)
      b.textContent=shortAnswers(item)[i]+' ↔'
    })
    const rest=item.valid?weekLine(item.amount,true)[6].end:null
    $('variant').innerHTML=item.valid?`<span>AI 猜 <b>${item.value}</b> 萬 m³／天 ${badge()}</span>
      <span>七天沒進水，剩 <strong>${percent(rest/week.capacity)}</strong></span>`:'這組沒有有效的猜測。'
  }
  actions.explore=button=>visit(button.dataset.path)
  actions.branch=button=>{
    const i=Number(button.dataset.question)
    visit(current.slice(0,i)+(1-Number(current[i]))+current.slice(i+1))
  }
  visit(original)
}
actions.parallel=()=>eightPaths(app.play)

function tryOneAnswer(initial=0) {
  const g=app.play,original=guess()
  if(!Number.isFinite(original?.amount)||g.phase!=='result')return
  const choices=data.game.questions.map((item,i)=>{
    const pick=g.answers[i], changed=g.answers.slice()
    changed[i]=1-pick
    return {
      before:item.answers_zh[pick], after:item.answers_zh[1-pick],
      row:people.items['you'+changed.join('')]
    }
  })
  const names=shortAnswers(g)
  const opposites=shortAnswers({answers:g.answers.map(x=>1-x)})
  const buttons=choices.map(({before,after},i)=>`<button class="switch-answer"
    data-act="flip" data-which="${i}" aria-pressed="false" aria-label="${esc(before)}，換成${esc(after)}">
    <span>${i+1} · ${names[i]}</span><strong>↳ ${opposites[i]}</strong></button>`).join('')
  mount('counter',`<div class="question">
      <p class="eyebrow">只改一題<span>萬 m³／天</span> ${badge()}</p>
      <h1 id="changeTitle"></h1><div id="whyOther"></div>
    </div>
    <div class="trial-zone" id="duel"></div><div class="console trials">
      <div><div class="fork-link"><p id="trade">換哪一題？</p>
          <button class="text" data-act="parallel" aria-haspopup="dialog">八個平行的你 ↗</button></div>
        <div class="switches" role="group" aria-labelledby="trade">${buttons}</div></div>
      <div class="restore">
        <button class="text" data-act="reasons" aria-haspopup="dialog">比理由</button>
        <small id="noPair" hidden>原本的結果會留著</small>
      ${pill('回看結果 '+arrow,'keep',true)}</div>
    </div>`,`<p>三種試法都從原本的回答出發。水面是七天沒有進水的試算。每組${sample?'只有一份離線樣本':'事先問過一次'}，從這裡看不出哪個答案讓 AI 改了主意。</p>`+gameNotes())
  const controls=[...document.querySelectorAll('[data-act=flip]')]
  // Keep the real decision fixed on both sides of the fork.
  const relative=n=>{
    const diff=n-g.amount
    if(diff===0)return '跟你一樣'
    const {bound,value}=guessGap(Math.abs(diff))
    return `比你${diff>0?'多':'少'}${bound||' '}${value}`
  }
  const first=lineWorld(weekLine(original.amount,true),'ai')
  function show(i){
    const {before,after,row}=choices[i]
    const valid=Number.isFinite(row?.amount)
    const compare=document.querySelector('[data-act=reasons]')
    compare.hidden=!valid
    $('noPair').hidden=valid
    actions.reasons=()=>{if(valid)compareGuesses(g,original,choices[i],i)}
    const delta=valid?row.amount-original.amount:0
    const change=delta===0?'兩個猜測一樣多。':Math.abs(delta)<.05?'兩個猜測相差不到 0.05。':
      `AI 的猜測${delta>0?'多':'少'}了 ${fmt(Math.abs(delta))}`
    $('changeTitle').textContent=valid?change:'這組沒有有效的猜測。'
    $('whyOther').innerHTML=valid?guessReason(row):'少了這一組，不能比較。'
    controls.forEach((button,n)=>button.setAttribute('aria-pressed',String(i===n)))
    const label=(id,text,n)=>`<div id="${id}">
      <span>${esc(text)}</span><b>${guessLabel(n,g.amount)}</b> ${badge()}<em>${relative(n)}</em></div>`
    $('marks').innerHTML=valid?'<div class="divider"></div>':''
    $('duel').innerHTML=`<div class="trial-centre"><div class="trial-labels">
          ${label('firstGuess','原本 · '+before,original.amount)}
          ${valid?label('secondGuess','換成 · '+after,row.amount):''}
        </div><small class="trial-water">你選 ${g.amount} · 七天沒進水試算</small></div>`
    say(before+'換成'+after+'。'+$('changeTitle').textContent)
    const previous=stage.opts?.B||first
    stage.running=null
    if(!valid){stage.set({A:first});return}
    const target=lineWorld(weekLine(row.amount,true),'ai')
    stage.play(.52,p=>{
      const w=ease(p)
      stage.set({A:first,B:{role:'ai',out:mix(previous.out,target.out,w),
        fill:[mix(previous.fill[0],target.fill[0],w)],supply:mix(previous.supply,target.supply,w)}})
    })
  }
  actions.flip=button=>show(Number(button.dataset.which))
  show(initial)
}
actions.counter=()=>tryOneAnswer()
actions.rethink=button=>tryOneAnswer(Number(button.dataset.which))
actions.keep=()=>{
  app.play.triedAlternative=true
  outcome()
  const next=document.querySelector('.summary .primary')
  next.focus()
  next.scrollIntoView({block:'nearest',behavior:'instant'})
}
