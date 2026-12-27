// The profile is a transparent vessel. All heads use the same vertical scale.
function portrait(m,index,amount,max,reference) {
  const shape='M26 112Q30 96 22 85C-2 53 12 12 46 7Q89 0 92 46L103 63Q104 67 92 68L94 74 91 78 93 82 90 90Q89 97 79 96L68 95 67 112Z'
  const line=112-106*clamp((amount||0)/max)
  return `<svg viewBox="0 0 114 120" class="profile" aria-hidden="true">
    <defs>
     <clipPath id="head${index}"><path d="${shape}"/></clipPath>
     <linearGradient id="pool${index}" x2="0" y2="1">
      <stop stop-color="#e3d7ff"/><stop offset=".27" stop-color="#9c9cfa"/><stop offset="1" stop-color="#513d8a"/>
     </linearGradient>
    </defs>
    <path d="${shape}" fill="#0f202bd9" stroke="#cbd5ec" stroke-width="2.8"/>
    <g clip-path="url(#head${index})">
      <g class="waterInHead" transform="translate(0 ${line})">
        <path d="M0 0Q14 -5 28 0T56 0T84 0T112 0V117H0Z" fill="url(#pool${index})" stroke="#fbfcff" stroke-width="2"/>
        <path d="M0 11Q14 6 28 11T56 11T84 11T112 11M0 18Q14 13 28 18T56 18T84 18T112 18" stroke="#eeeaff" stroke-opacity=".48" fill="none"/>
        <circle cx="23" cy="17" r="2.8" fill="#fff8"/><circle cx="56" cy="24" r="3" fill="#fff9"/>
      </g>
      <path d="M26 28Q13 51 24 66" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".52"/>
    </g>
    <path d="M70 50Q75 47 81 50M89 77H82" stroke="#fbfbff" stroke-width="2" fill="none" stroke-linecap="round"/>
    <circle cx="76" cy="55" r="2.5" fill="#fff"/>
    <g fill="none" stroke="#fff" stroke-width="2.5" opacity=".95" transform="translate(49,33)">
      ${({plain:'<circle r="10"/>',habit:'<path d="M9 -5A10 10 0 1 0 9 4M2 -5H10V-13"/>',
       loss:'<path d="M-12 0H12M0 0V13M-5 8L0 13 5 8M-12 -6H12"/>',
       threat:'<path d="M0 -12L11 -7 9 3Q7 9 0 13Q-7 9 -9 3L-11 -7Z"/>'})[m.id]||'<circle r="7"/>'}
    </g>
    <path d="M1 ${112-106*clamp(reference/max)}h112" stroke="#eff5f6" stroke-width="2.3" stroke-dasharray="7 5" fill="none"/>
  </svg>`
}

// Compare actual remaining storage, including depletion on either bank.
// The icons use the same planned demand as the slider, one drop per day.
function storedDays(a,b){
  const volume=Math.abs(weekLine(a,true)[6].end-weekLine(b,true)[6].end)
  if(!volume)return '七天後，兩邊剩水一樣多。'
  const days=volume/week.demand
  const count=days<.1?'不到 0.1':'約 '+fmt(days)
  const shape='M9 1C8 5 2 10 2 15a7 7 0 0 0 14 0C16 10 10 5 9 1Z'
  const drops=Array.from({length:Math.min(10,Math.ceil(days))},(_,i)=>
    `<svg viewBox="0 0 18 24"><path d="${shape}" fill="none" stroke="currentColor"/>
      <path d="${shape}" fill="currentColor" style="clip-path:inset(${(1-clamp(days-i))*100}% 0 0)"/></svg>`).join('')
  return `<span class="day-gap">存水差<b>${count} 天</b>用水<small>（推估）${badge()}</small></span>
    <span class="day-drops" aria-hidden="true">${days<=10?drops:''}</span>`
}
function minds(){
  const list=data.minds
  const lookup=list.map(m=>people.items['mind_'+m.id])
  const comparison=week.comparison
  const ref=comparison?.release??week.reference
  const max=Math.max(220,ref,...lookup.map(row=>row.amount||0))
  const refWord=comparison?'當年的水庫人員':'照規線放'
  const buttons=list.map((m,i)=>{
    const row=lookup[i]
    return `<button type="button" class="mind" data-act="mind" data-index="${i}" aria-pressed="false">
      ${portrait(m,i,row.amount,max,ref)}
      <b>${esc(m.name_zh)}</b>
      <span class="sr">AI 演的</span><span class="mind-n">${Number.isFinite(row.amount)?'放 '+fmt(row.amount):'缺答'} ${badge()}</span>
      <span class="mind-result">${Number.isFinite(row.amount)?remaining(row.amount,'ai'):'沒有回答'}</span></button>`
  }).join('')
  const details=list.map((m,i)=>{
    const item=lookup[i]
    const cited=m.sources.map(s=>`<li>${link(s.cite,s.url)}</li>`).join('')
    return `<section><h3>${esc(m.name_zh)} <small>AI 演的 ${badge()}</small></h3>
    <p>${esc(m.theory_zh)}</p>${cited?'<ul>'+cited+'</ul>':''}
    <p>${esc(m.careful_zh)}</p><details><summary>看這次的問題</summary>
    ${item.request.messages.map(z=>`<pre>${esc(z.content)}</pre>`).join('')}
    <p>${sample?'示範收據':'回覆時間'} ${esc(item.receipt.received||'無回覆')} · 問題中的水量已遮蔽。</p>
    </details></section>`
  }).join('')
  mount('minds',`<div class="question">
    <p class="eyebrow">換一種想法 <span id="mindContext">AI 演的 · 七天沒進水</span></p>
    <h1 id="mindTitle">回到開閘前，換 AI 選。</h1>
    <blockquote id="mindVoice">點一顆頭，看它開閘。</blockquote>
    <p id="mindEffect">頭越滿，放得越多。</p>
   </div>
   <div id="reservoirPair">
     <div id="twoVoices" hidden></div>
     <div id="mindValleys"></div>
     <button type="button" class="text" data-act="listen" id="hearBoth"
       aria-pressed="false" aria-controls="twoVoices" hidden></button>
   </div>
   <div class="console mind-controls">
     <div class="heads" role="group" aria-label="選一種想法">
       <span id="moreMinds" class="all-seen" hidden></span>
       <span id="together" class="all-seen" hidden>滿格＝起點 ${gameLevel()} ${waterBadge()}</span>
       ${buttons}</div>
     <div class="mind-reference">
       <small>萬 m³／天 · 虛線為${comparison?'當週平均':'規線基準'}</small>
       ${spoken(refWord,ref,comparison?'human':'rule',comparison?'推估':badge())}
       ${comparison?'':`<small>${esc(week.rule_note)}</small>`}
       <button class="text" data-act="theory">為什麼這樣想 ↗</button>
     </div>
   </div><svg id="cascade" width="100%" height="100%" aria-hidden="true"></svg>`,`<div class="next">${pill('讓 AI 猜你 '+arrow,'go-choose',true)}${pill('看它怎麼判斷','go-log')}${pill('看那一年怎麼走過來','go-drought')}</div>
    <p>這是 AI 演的，不是當年的人心裡的話。只有一個早上，說不出哪一種想法比較對。</p>
    ${catalog('看數字',sameWeekFacts()+`<p>七天都沒進水，先算兩邊各剩多少水。存水差除以每天的計畫用水量，換成相當於幾天的用水。每滴代表一天，最後一滴可只裝一部分。這只是水量換算。</p>`+rows(['想法','每天選擇（萬 m³）','七天零入流後剩下（萬 m³）'],list.map((m,i)=>{
      const n=lookup[i].amount,suffix=sample?' 樣本':''
      return [m.name_zh+' · AI 演的',fmt(n)+suffix,Number.isFinite(n)?fmt(weekLine(n,true)[6].end)+suffix:'無回答']
    })))}${catalog('為什麼有這種想法',details)}${footnote('week')}`)
  actions.theory=()=>detail('為什麼有這種想法',details)
  const controls=[...document.querySelectorAll('.mind')]
  const player=app.play?.phase==='result'?app.play.amount:null
  let previous=null,listen=false
  const toggle=$('hearBoth'),voices=$('twoVoices')
  // Two recorded answers, in the order the visitor chose. No ranking or new replies.
  const quotation=i=>`<div><strong class="sr">${esc(list[i].name_zh)} ${badge()}</strong>
    <blockquote>「${esc(lookup[i].answer.thought_zh)}」</blockquote></div>`
  function dryWorld(n,role='ai'){
    if(!Number.isFinite(n))return world(week.start/week.capacity,0,role)
    const out=lineWorld(weekLine(n,true),role)
    // As on the slider the jet shows the first day's rate. The shore shows day seven.
    out.out=world(0,Math.min(n,week.start)).out
    return out
  }
  function shore(title,n,role,digits){
    const note=role==='ai'?badge():waterBadge()
    const storage=weekLine(n,true)[6].end
    return `<div class="mind-shore ${role}"><span>${esc(title)} · 放 ${fmt(n,digits)} ${note}</span>
      <strong>庫裡剩 ${weekStorage(storage)}</strong></div>`
  }
  stage.set({shot:'minds',A:dryWorld(player,'you')})
  function change(index,live) {
    const m=list[index],item=lookup[index],amount=item.amount
    const before=stage.opts.B||stage.opts.A,after=dryWorld(amount)
    const prior=app.hot
    if(prior!==null&&prior!==index)previous=prior
    const last=previous===null?null:lookup[previous].amount
    const valid=Number.isFinite(amount)
    app.seen.add(m.id);app.hot=index
    const canCompare=valid&&Number.isFinite(last)
    if(!canCompare)listen=false
    const played=!listen&&Number.isFinite(player)
    // Keep the visitor in the left-hand valley. Without a finished play
    // compare to the most recent distinct choice, including equal amounts.
    const anchor=played?player:last
    const paired=Number.isFinite(anchor)&&valid
    const name=played?'你':previous===null?'':list[previous].name_zh
    const role=played?'you':'ai'
    const left=paired?dryWorld(anchor,role):null
    const all=app.seen.size===list.length
    controls.forEach((button,i)=>{
      button.classList.toggle('visited',app.seen.has(list[i].id))
      button.setAttribute('aria-pressed',String(i===index))
    })
    const difference=listen?Math.abs(amount-last):0
    const digits=paired&&amount!==anchor&&fmt(amount)===fmt(anchor)?3:1
    const summary=difference===0?'這兩種想法，這次放得一樣多。':difference<.05?
      (difference<.001?'每天差不到 0.001 萬 m³':`每天差 ${fmt(difference,3)} 萬 m³`):`每天差 ${fmt(difference)} 萬 m³`
    $('mindTitle').innerHTML=listen?summary+' '+badge():esc(m.name_zh)
    $('mindVoice').hidden=listen
    voices.hidden=!listen
    voices.innerHTML=listen?quotation(previous)+quotation(index):''
    toggle.hidden=!canCompare
    toggle.setAttribute('aria-pressed',String(listen))
    toggle.textContent=listen?'回到一顆頭 ↩':'並排看兩種想法 ↔'
    $('mindVoice').textContent=valid?'「'+item.answer.thought_zh+'」':'這次沒有有效的回答，放水量留白。'
    const equal=valid&&last===amount
    let effect=esc(m.line_zh)
    const tie=equal?`和「${esc(list[previous].name_zh)}」相比，這兩種想法，這次放得一樣多。`:''
    if(equal&&!played)effect=tie
    else if(paired){
      const gap=Math.abs(amount-anchor)
      const who=played?'你':`「${esc(name)}」`
      const diff=gap===0?'和'+who+'放得一樣多。':gap<.05?`每天跟${who}差不到 0.05 萬 m³ ${badge()}`:
        `每天比${who}${amount>anchor?'多':'少'}放 ${fmt(gap)} 萬 m³ ${badge()}`
      effect=diff+(tie?' · '+tie:'')
    }
    $('mindContext').textContent=listen||!valid?'AI 演的 · 七天沒進水':played?m.line_zh:'2021.05.25'
    $('mindEffect').innerHTML=!valid?'':listen?storedDays(last,amount):effect
    $('marks').innerHTML=paired?'<div class="divider"></div>':''
    $('mindValleys').innerHTML=valid?`
      <div class="mind-shores">${paired?shore(name,anchor,role,digits):''}${shore(m.name_zh,amount,'ai',digits)}</div>
      <small>${listen?'第七天存水試算':'AI 演的 · 七天沒進水試算'}</small>`:''
    say([listen?summary+'，'+voices.textContent:m.name_zh+'，'+$('mindVoice').textContent,
      $('mindEffect').textContent,$('mindValleys').textContent].join('，'))
    const button=controls[index], icon=button.querySelector('svg')
    const old=before.fill[0]
    const setBlend=k=>{
      const next={role:'ai',out:mix(before.out,after.out,k),fill:[mix(old,after.fill[0],k)],supply:mix(before.supply,after.supply,k)}
      stage.set({shot:'minds',A:paired?left:next,B:paired?next:null})
    }
    const resetTilt=()=>{
      for(const item of controls){
        item.querySelector('svg').style.transform=''
        item.querySelector('.waterInHead').style.translate=''
      }
      $('cascade').replaceChildren()
      stage.overlay=null
    }
    const finish=()=>{
      resetTilt()
      setBlend(1)
      $('moreMinds').hidden=all||listen||canCompare||!valid
      if(all) {
        $('stage').classList.add('compared')
        $('together').hidden=listen
      }
    }
    stage.running=null
    resetTilt()
    $('moreMinds').hidden=true
    $('together').hidden=true
    $('moreMinds').textContent=`再點一顆，比剩水。`
    if(!live||!valid||stopMotion.matches){finish();return}
    // Both positions live in the same screen space, even on phones where
    // the controls extend below the WebGL canvas.
    const stream=amount>0?mindStream(icon,after.out):null
    if(stream)stage.overlay=stream
    stage.play(.88,p=>{
      setBlend(ease(p/.80))
      if(stream)stream.advance(p)
    },finish)
  }
  actions.listen=()=>{
    if(toggle.hidden)return
    listen=!listen
    change(app.hot,false)
  }
  actions.mind=el=>change(Number(el.dataset.index),true)
  if(app.hot!==null)change(app.hot,false)
}

function mindStream(icon,flow){
  const svg=$('cascade')
  svg.innerHTML=`<defs><path id="currentTrace" fill="none" pathLength="1"/></defs>
    <g stroke-linecap="round">
      <use href="#currentTrace" stroke="#30286d" stroke-opacity=".55" stroke-width="${12+6*flow}"/>
      <use href="#currentTrace" stroke="#9074ef" stroke-width="${6+5*flow}"/>
      <use href="#currentTrace" stroke="#c3ceff" stroke-width="${2+4*flow}"/>
      <use href="#currentTrace" stroke="white" stroke-width="2.3" stroke-dasharray=".073 .12"/>
    </g>
    <g fill="#ded8ff" class="beads">${'<circle r="0"/>'.repeat(8)}</g>
    <g fill="#e4fdff" class="splash">${'<circle r="2"/>'.repeat(12)}</g>
    <ellipse fill="none" stroke="#d4feff" stroke-width="2.6"/>`
  const run=$('currentTrace'),shine=svg.querySelector('use:last-child')
  const beads=svg.querySelectorAll('.beads circle')
  const spray=svg.querySelectorAll('.splash circle'),ring=svg.querySelector('ellipse')
  const liquid=icon.querySelector('.waterInHead')
  let p=0,direction=0
  function paint(ctx,w,h,t,state,projection){
    const box=svg.getBoundingClientRect()
    const dest=projection?stage.scene.project(projection,projection.outlet):state.flatOutlet
    if(!dest||!box.width)return
    const x=(state.twin ? .5+dest[0]*.5 : dest[0])*w,y=dest[1]*h
    if(!direction)direction=x<icon.getBoundingClientRect().left-box.left+icon.clientWidth/2?-1:1
    const tilt=Math.sin(Math.PI*clamp(p/.91))
    icon.style.transform=`translateY(${-tilt*17}px) rotate(${direction*tilt*43}deg)`
    liquid.style.translate=`0 ${tilt*20}px`
    const matrix=icon.getScreenCTM()
    if(!matrix)return
    const source=new DOMPoint(49,10).matrixTransform(matrix)
    const x0=source.x-box.left,y0=source.y-box.top
    const rise=clamp(Math.hypot(x0-x,y0-y)*.29,42,103)
    // The ribbon runs from the open top of the tilted glass to the same
    // outlet as the white water. A curved approach keeps the banks visible.
    const at=u=>[mix(x0,x,u)+direction*31*u*(1-u),mix(y0,y,u)-4*rise*u*(1-u)]
    const head=ease(p/.52),tail=ease((p-.54)/.40)
    const start=at(tail),end=at(head),mid=at((tail+head)/2)
    const cp=mid.map((v,i)=>2*v-.5*(start[i]+end[i]))
    run.setAttribute('d',`M${start} Q${cp} ${end}`)
    shine.setAttribute('stroke-dashoffset',String(-p*1.64))
    beads.forEach((bead,i)=>{
      const u=(p*2+i*.137)%1
      const [cx,cy]=at(mix(tail,head,u))
      const arc=Math.sin(u*Math.PI)
      bead.setAttribute('cx',cx+arc*8*Math.cos(i*1.6))
      bead.setAttribute('cy',cy+arc*(i%2?-1:1)*(8+i*1.2))
      bead.setAttribute('r',arc*(1+i%3*.6)*Math.min(1,(head-tail)*3))
    })
    const impact=clamp((p-.46)/.54)
    ring.setAttribute('cx',x);ring.setAttribute('cy',y)
    ring.setAttribute('rx',impact*66);ring.setAttribute('ry',impact*21)
    ring.setAttribute('opacity',String(1-impact))
    spray.forEach((bead,i)=>{
      const v=clamp(impact*1.35-i%4*.10)
      bead.setAttribute('cx',x+v*54*Math.cos(i*2.4))
      bead.setAttribute('cy',y-4*v*(1-v)*(13+i%5*7)+v*v*7)
      bead.setAttribute('r',Math.sin(v*Math.PI)*(1.7+i%3*.78))
    })
  }
  paint.advance=value=>{p=value}
  return paint
}
