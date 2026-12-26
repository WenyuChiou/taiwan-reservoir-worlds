// The profile is a transparent vessel. All heads use the same vertical scale.
function portrait(m,index,amount,max) {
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
    </g></svg>`
}

function minds(){
  const list=data.minds
  const lookup=list.map(m=>people.items['mind_'+m.id])
  const max=Math.max(220,...lookup.map(row=>row.amount||0))
  const comparison=week.comparison
  const ref=comparison?.release??week.reference
  const refWord=comparison?'當年的水庫人員':'照規線放水'
  const buttons=list.map((m,i)=>{
    const row=lookup[i]
    return `<button type="button" class="mind" data-act="mind" data-index="${i}" aria-pressed="false">
      ${portrait(m,i,row.amount,max)}
      <b>${esc(m.name_zh)}</b>
      <span class="ai attribution">AI 演的</span><span class="mind-n">${fmt(row.amount)} ${badge()}</span></button>`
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
    <p class="eyebrow">換一種想法 <span>2021.05.25</span></p>
    <h1 id="mindTitle">同一個早上，換個腦袋。</h1>
    <blockquote id="mindVoice">點一顆頭，看它會怎麼放水。</blockquote>
    <p id="mindEffect"></p>
   </div>
   <div class="console mind-controls">
     <div class="heads" role="group" aria-label="選一種想法">${buttons}</div>
     <div class="mind-reference"><p>頭裡的水就是每天的放水量（萬 m³）</p>
       ${spoken(refWord,ref,comparison?'human':'rule',comparison?'推估':badge())}
       <small>${comparison?'平均每天的放水量':esc(week.rule_note)}</small>
       <button class="text" data-act="theory">為什麼有這種想法？ ↗</button>
     </div>
   </div>`,`<div class="next">${pill('讓 AI 猜你 '+arrow,'go-choose',true)}</div>
    <p>這是 AI 演的，不是當年的人心裡的話。只有一個早上，說不出哪一種想法比較對。</p>
    ${catalog('看數字',sameWeekFacts()+rows(['想法','每天選擇（萬 m³）','七天零入流後剩下（萬 m³）'],list.map((m,i)=>{
      const n=lookup[i].amount,suffix=sample?' 樣本':''
      return [m.name_zh+' · AI 演的',fmt(n)+suffix,Number.isFinite(n)?fmt(weekLine(n,true)[6].end)+suffix:'無回答']
    })))}${catalog('為什麼有這種想法',details)}${footnote()}`)
  actions.theory=()=>detail('為什麼有這種想法',details)
  const controls=[...document.querySelectorAll('.mind')]
  const dryWorld=n=>{
    if(!Number.isFinite(n))return world(week.start/week.capacity,0,'ai')
    const out=lineWorld(weekLine(n,true),'ai')
    out.out=world(0,Math.min(n,week.start)).out
    return out
  }
  stage.set({shot:'minds',A:app.hot===null?world(week.start/week.capacity):dryWorld(lookup[app.hot].amount)})
  function change(index,live) {
    const m=list[index],item=lookup[index], amount=item.amount
    const before=stage.opts.A, after=dryWorld(amount)
    const last=app.hot===null?null:lookup[app.hot].amount
    app.seen.add(m.id);app.hot=index
    const all=app.seen.size===list.length
    controls.forEach((button,i)=>{
      button.classList.toggle('visited',app.seen.has(list[i].id))
      button.setAttribute('aria-pressed',String(i===index))
    })
    const valid=Number.isFinite(amount)
    $('mindTitle').textContent=m.name_zh
    $('mindVoice').textContent=valid?'「'+item.answer.thought_zh+'」':'這次沒有有效的回答，放水量留白。'
    const equal=valid&&lookup.some((q,k)=>k!==index&&app.seen.has(list[k].id)&&q.amount===amount)
    const delta=last!==null&&last!==amount&&valid? `比剛才${amount>last?'多':'少'}放 ${fmt(Math.abs(last-amount))} 萬 m³。`:''
    $('mindEffect').innerHTML=valid?`每天放 <b>${fmt(amount)}</b> 萬 m³ ${badge()}<br>${equal?'這兩種想法，這次放得一樣多。':delta||esc(m.line_zh)}`:''
    say(m.name_zh+'，'+$('mindVoice').textContent)
    const button=controls[index], icon=button.querySelector('svg')
    const old=before.fill[0]
    const setBlend=k=>stage.set({shot:'minds',A:{role:'ai',out:mix(before.out,after.out,k),fill:[mix(old,after.fill[0],k)],supply:mix(before.supply,after.supply,k)}})
    const finish=()=>{
      icon.style.transform=''
      icon.querySelector('.waterInHead').style.translate=''
      stage.overlay=null
      setBlend(1)
      if(all) {
        $('stage').classList.add('compared')
        $('marks').innerHTML='<div class="all-seen">四種想法都試過了 · 再點一顆來比較</div>'
      }
    }
    stage.running=null
    for(const ctrl of controls){
      ctrl.querySelector('svg').style.transform=''
      ctrl.querySelector('.waterInHead').style.translate=''
    }
    if(!live||!valid||stopMotion.matches){finish();return}
    const land=$('land').getBoundingClientRect(),box=icon.getBoundingClientRect()
    const start=[box.left+box.width*.76-land.x,box.top+box.height*.54-land.y]
    stage.play(.91,(p)=>{
      const turn=Math.sin(Math.PI*p)
      icon.style.transform=`translateY(${-turn*11}px) rotate(${turn*37}deg)`
      icon.querySelector('.waterInHead').style.translate=`0 ${turn*31}px`
      setBlend(ease(p/.82))
      stage.overlay=(ctx,w,h,t,s,projection)=>{
        const dam=projection?stage.scene.project(projection,[-2.38,.45,-.36]):[.25,.69]
        if(!dam)return
        pour(ctx,start,[dam[0]*w,dam[1]*h],p)
      }
    },finish)
  }
  actions.mind=el=>change(Number(el.dataset.index),true)
  if(app.hot!==null)change(app.hot,false)
}
function pour(ctx,from,to,p){
  ctx.save()
  const tx=to[0]-from[0],ty=to[1]-from[1]
  const height=Math.min(240,Math.abs(ty)*.57+100)
  ctx.globalCompositeOperation='lighter'
  for(let i=0;i<75;i++){
    const v=(p-i/200)/.57
    if(v<0||v>1)continue
    const spread=(i%7-3)*(1-v)
    const x=from[0]+tx*v+spread, y=from[1]+ty*v-4*height*v*(1-v)
    ctx.beginPath()
    ctx.arc(x,y,1+i%5,0,Math.PI*2)
    ctx.fillStyle=i%3?'#71f0ff9c':'#ceacffab';ctx.fill()
  }
  if(p>.56){
    ctx.strokeStyle=`rgba(210,205,255,${1-p})`
    ctx.lineWidth=3;ctx.beginPath()
    ctx.ellipse(...to,(p-.56)*140,(p-.56)*48,.1,0,Math.PI*2); ctx.stroke()
  }
  ctx.restore()
}
