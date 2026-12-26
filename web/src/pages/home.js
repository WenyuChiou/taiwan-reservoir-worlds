// Coordinates are approximate waypoints for the camera, not gauge locations.
const reservoirPoints=[
  ['shihmen','石門',24.81,121.25],['bs2','寶山第二',24.71,121.04],['yhs','永和山',24.66,120.93],
  ['lyt','鯉魚潭',24.34,120.78],['tk','德基',24.26,121.17],['sml','日月潭',23.86,120.91],
  ['ws','霧社',24.03,121.14],['hs','湖山',23.69,120.61],['tsengwen','曾文',23.25,120.54],
  ['wst','烏山頭',23.20,120.36],['nh','南化',23.08,120.54],['agd','阿公店',22.80,120.36],
  ['md','牡丹',22.13,120.78]
]
const spot=reservoirPoints[0]
function islandPoint(id){
  const r=reservoirPoints.find(item=>item[0]===id)
  if(!stage.scene)return [0,0,0]
  const g=stage.scene.load('taiwan'),[x,z]=g.ll(r[2],r[3])
  return [x,g.hAt(x,z)*g.ex,z]
}
function cameraOfIsland(narrow){
  return {t:[0,0,0],fov:.77,yaw:.025,d:narrow?720:578,pitch:.94,
    ox:narrow?0:.33,oy:narrow?-.15:0}
}
function makeCoast(){
  return stage.terrain.coast.map(ring=>ring.map(([x,y],i)=>
    (i?'L':'M')+((x-119.9)*54).toFixed(1)+' '+((25.45-y)*59).toFixed(1)).join('')+'Z').join('')
}
function islandKey(){
  const x=(spot[3]-119.9)*54,y=(25.45-spot[2])*59
  return `<svg class="island-key" viewBox="-8 -7 144 230" aria-hidden="true">
    <defs><linearGradient id="tw" x1=".3" x2=".7" y2="1"><stop stop-color="#2e6f70"/><stop offset="1" stop-color="#0a2730"/></linearGradient></defs>
    <path d="${makeCoast()}" stroke="#9bded7" stroke-width="1.8" fill="url(#tw)"/>
    <g transform="translate(${x},${y})"><circle r="6" fill="#ffdc9e"/>
    <circle class="locate" r="14" stroke="#ffdc9e" fill="none" stroke-width="2"/></g>
  </svg>`
}
function waterKey(){
  return `<button type="button" class="atlas-key" data-act="island">
    ${islandKey()}<span>石門<small>看台灣 ↗</small></span></button>`
}
function aboutData(){
  const now=data.reservoirs.items.filter(item=>item.public&&item.latest!=null)
  return `<p>地圖標記為約略位置。${now.length?'有資料的水庫才會升起白色水柱。':'最新水情尚未取得。空心標記只顯示位置，不表示水庫沒有水。'}</p>`
}
function home(){
  const short=app.opened||stopMotion.matches
  const firstView=!app.flightSeen
  app.flightSeen=true
  app.opened=true
  mount('home',`<div class="question front">
    <p class="eyebrow">石門水庫 <span>2021 年大旱</span> ${waterBadge('前日 17 時')}</p>
    <h1>AI 猜得到人會<br>怎麼決定嗎？</h1>
    <p class="subtitle">早上接班，水庫只剩 ${gameLevel()}。<br>先別說你會放多少水。讓 AI 猜。</p>
   </div>
   ${waterKey()}
   <div class="console home-controls">
    <div class="launch">
      ${pill('先讓 AI 猜猜你 '+arrow,'start-game',true)}
      <button class="text" data-act="quick">跳過猜測，直接放水 →</button>
    </div>
    <button class="story-link" data-act="go-tour-1"><span class="play-mark" aria-hidden="true">▶</span>從頭說給我聽</button>
   </div>
   <button class="text skip-flight" data-act="finish" id="skipFlight">略過開場 →</button>`,
    `<div class="next">${pill('重播開場','restart-flight')}${pill('換一種想法 '+arrow,'go-minds')}</div>
     ${catalog('看數字',sameWeekFacts()+aboutData())}${footnote()}`)
  const hero=$('stage'),body=$('land'),skip=$('skipFlight')
  const dryStart={...world(week.start/week.capacity,0,'human',0),reference:1}
  const fly=(progress,t)=>{
    const narrow=body.clientWidth/body.clientHeight<1
    const archipelago=cameraOfIsland(narrow)
    const sea={...archipelago,t:[-18,2,0],yaw:-1.84,pitch:.055,d:215,fov:.73,ox:0,oy:.04}
    const marker=islandPoint(spot[0])
    const shot={...archipelago,t:marker,yaw:-1.15,pitch:.67,d:52,ox:narrow?0:.24}
    // Shorten only the initial approach if startup consumed most of the first three seconds.
    if(firstView&&!short)t=Math.max(t,Math.min(3.2,performance.now()/1000*1.16))
    const top=t<2.33
    stage.overlay=top&&t>1.13?pillars:null
    const segment=top?(t<.79?'sea':'taiwan'):(t<3.45?'dive':'valley')
    if(hero.dataset.beat!==segment)hero.dataset.beat=segment
    if(top){
      const camera=t<1.76?interpolate(sea,archipelago,ease((t-.22)/1.35)):
        interpolate(archipelago,shot,ease((t-1.76)/.8))
      stage.set({id:'taiwan',A:{fill:[]},camera,growth:ease((t-1.13)/.43),light:.19+.81*ease(t/1.5),fog:2.5-1.5*ease(t/1.45),dry:0})
    }else{
      const aspect=body.clientWidth/body.clientHeight
      const final=homeCamera(aspect)
      const high={...final,pitch:.91,d:narrow?10.7:10.2,yaw:-1.23}
      stage.set({shot:'home',A:dryStart,camera:interpolate(high,final,ease((t-2.33)/3.65)),dry:1})
    }
    body.style.setProperty('--wash',String(.77*(1-ease(Math.abs(2.33-t)/.26))))
  }
  const land=()=>{
    skip.hidden=true
    body.style.removeProperty('--wash')
    stage.overlay=null
    stage.set({shot:'home',A:dryStart,dry:1})
  }
  stage.play(short?0:7.5,(p,t)=>fly(p,short?7.5:t),land)
}
function homeCamera(aspect){
  const narrow=aspect<1
  return {...viewFor('minds',aspect),t:[-.68,.43,-.04],yaw:narrow?-1.16:-.91,
    pitch:narrow?.65:.55,d:narrow?7.7:6.61,ox:narrow?.04:.37,oy:narrow?-.16:-.04}
}
actions['restart-flight']=()=>{app.opened=false;navigate('world')}
actions.quick=()=>{resetGame(true);navigate('choose')}
actions['start-game']=()=>{resetGame();navigate('choose')}
actions.island=()=>navigate('island')

// One column per verified observation. No observation gets an empty circle.
function drawTubes(ctx,x,y,length,fraction,color) {
  if(!Number.isFinite(fraction))return
  const h=length*clamp(fraction)
  ctx.save();ctx.translate(x,y)
  ctx.strokeStyle=color;ctx.lineWidth=1;ctx.globalAlpha=.57
  ctx.strokeRect(-4,-length,8,length)
  ctx.fillStyle=color;ctx.globalAlpha=.95;ctx.fillRect(-4,-h,8,h)
  ctx.beginPath();ctx.ellipse(0,-h,4,2,0,0,Math.PI*2)
  ctx.fillStyle='#defdfa';ctx.fill()
  ctx.restore()
}
function pillars(ctx,w,h,t,state,projection){
  const progress=state.growth??1
  const {x,y,scale}=islandFrame(w,h)
  for(const [id,label,lat,lng] of reservoirPoints){
    const position=projection?stage.scene.project(projection,islandPoint(id)):null
    if(projection&&!position)continue
    const [u,v]=position?[position[0]*w,position[1]*h]:
      [x+(lng-121)*.91*scale,y+(23.65-lat)*scale]
    const item=data.reservoirs.items.find(q=>q.id===id&&q.public)
    const hot=id===spot[0]
    const level=item?.latest?.storage_fraction
    ctx.save()
    ctx.translate(u,v)
    ctx.globalAlpha=.2+.8*progress
    ctx.beginPath();ctx.ellipse(0,0,hot?12:4,hot?7:3,0,0,Math.PI*2)
    ctx.strokeStyle=hot?'#bdfbf8':'#ffffff';ctx.lineWidth=hot?3:1.5
    ctx.fillStyle='#06151e88';ctx.fill();ctx.stroke()
    if(hot){
      const daily=week.arms.gate?.days[6]
      const basis=week.comparison?week.comparison.days[6]?.storage:weekLine(week.reference)[6].end
      const height=clamp(h*(w<660?.085:.126),42,109)*progress
      const refColor=week.comparison?ink.human:ink.rule
      const basisCapacity=week.comparison?historicalCapacity('2021-05-31'):week.capacity
      if(Number.isFinite(basis)&&basisCapacity>0)drawTubes(ctx,-6,0,height,basis/basisCapacity,refColor)
      if(daily)drawTubes(ctx,6,0,height,daily.end/daily.capacity,ink.ai)
      ctx.fillStyle='#fff9df'
      ctx.font='bold 17px "Noto Sans TC",sans-serif';ctx.shadowColor='#061e26';ctx.shadowBlur=4
      if(!projection){
        ctx.strokeStyle='#041a23'
        ctx.lineWidth=3;ctx.lineJoin='round'
        ctx.strokeText(label,17,6)
      }
      ctx.fillText(label,17,6)
    }else if(Number.isFinite(level))drawTubes(ctx,0,0,47*progress,level,'#fff')
    ctx.restore()
  }
}
function island(){
  mount('island',`<div class="question">
    <p class="eyebrow">台灣 <span>2021 年大旱 · 5/25 起七天</span></p>
    <h1>每天早上，<br>都有人決定放多少水。</h1></div>
    <div class="console">
     <div class="map-explain"><b>石門 · 第七天蓄水率 ${waterBadge()}</b>
      <p>${week.comparison?'● 水庫人員（重建）':'┄ 照規線放水'}　<span class="island-legend">■ 有把關的 AI ${!week.arms.gate?.days[6]?'第七天沒有資料':sample?'樣本':''}</span></p>
      <small>空心圓是位置，沒有最新水情。</small>
     </div>
     ${app.tour?pill('看三條線 '+arrow,'turn-next',true):pill('先讓 AI 猜猜你 '+arrow,'start-game',true)}
    </div>`, catalog('看數字',aboutData()+sameWeekFacts()+rows(['水庫','最新水情'],reservoirPoints.map(([id,label])=>
       [label,data.reservoirs.items.find(item=>item.id===id)?.status||'沒有資料'])))+footnote())
  stage.overlay=pillars
  stage.play(1.7,p=>stage.set({id:'taiwan',shot:'island',A:{fill:[]},dry:0,growth:ease(p)}))
}
