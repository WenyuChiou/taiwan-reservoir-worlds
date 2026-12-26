// Flip one bit against the visitor's original answers, not the previous trial.
// Both columns are cached guesses. The player's chosen release is never edited.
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
  const buttons=choices.map(({before,after},i)=>`<button class="switch-answer"
    data-act="flip" data-which="${i}" aria-pressed="false">
    <span>${i+1} · ${esc(before)}</span><strong>↳ ${esc(after)}</strong></button>`).join('')
  mount('counter',`<div class="question">
      <p class="eyebrow">只改一題<span>萬 m³／天</span> ${badge()}</p>
      <h1 id="changeTitle"></h1><blockquote id="whyOther"></blockquote>
    </div>
    <div class="trial-zone" id="duel"></div><div class="console trials">
      <div><p id="trade">挑一題換答案，另兩題保留。</p>
        <div class="switches" role="group" aria-labelledby="trade">${buttons}</div></div>
      <div class="restore"><small>原本的結果會留著</small>
      ${pill('回到我的結果 '+arrow,'keep',true)}</div>
    </div>`,`<p>三種試法都從原本的回答出發。水面是七天沒有進水的試算。每組${sample?'只有一份離線樣本':'事先問過一次'}，從這裡看不出哪個答案讓 AI 改了主意。</p>`+gameNotes())
  const controls=[...document.querySelectorAll('[data-act=flip]')]
  // Keep the real decision fixed on both sides of the fork.
  const relative=n=>{
    const diff=n-g.amount
    if(diff===0)return '跟你一樣'
    if(Math.abs(diff)<.05)return '跟你差不到 0.05'
    return `比你${diff>0?'多':'少'} ${fmt(Math.abs(diff))}`
  }
  const first=lineWorld(weekLine(original.amount,true),'ai')
  function show(i){
    const {before,after,row}=choices[i]
    const valid=Number.isFinite(row?.amount)
    const delta=valid?row.amount-original.amount:0
    const change=delta===0?'兩個猜測一樣多。':Math.abs(delta)<.05?'兩個猜測相差不到 0.05。':
      `這次，AI 猜的量${delta>0?'多':'少'}了 ${fmt(Math.abs(delta))}。`
    $('changeTitle').textContent=valid?change:'這組沒有有效的猜測。'
    $('whyOther').textContent=valid?'「'+row.answer.because_zh+'」':'少了這一組，不能比較。'
    controls.forEach((button,n)=>button.setAttribute('aria-pressed',String(i===n)))
    const label=(id,text,n)=>`<div id="${id}">
      <span>${esc(text)}</span><b>${fmt(n)}</b> ${badge()}<em>${relative(n)}</em></div>`
    $('marks').innerHTML=valid?'<div class="divider"></div>':''
    $('duel').innerHTML=`<div class="trial-centre"><div class="trial-labels">
          ${label('firstGuess','原本 · '+before,original.amount)}
          ${valid?label('secondGuess','換成 · '+after,row.amount):''}
        </div><small class="trial-water">你選 ${g.amount} · 水面為七天零入流試算</small></div>`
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
