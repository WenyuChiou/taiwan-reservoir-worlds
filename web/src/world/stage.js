// A single camera, motion clock and context survive page transitions.
function viewFor(shot,aspect) {
  if(shot==='home')return homeCamera(aspect)
  if(shot==='island')return cameraOfIsland(aspect<1)
  const narrow=aspect<.94, small=aspect<.5
  const base={t:narrow?[-.70,.42,-.04]:[-.42,.42,-.12],yaw:small?-1.51:narrow?-1.38:-1.035,
    d:small?8.2:narrow?7.3:6.65,pitch:narrow?.66:.54,fov:narrow?.74:.64,oy:narrow?.035:.055,ox:0}
  const shots={
    ask0:{yaw:narrow?-1.33:-.92,pitch:.59,d:narrow?7.1:6.5,ox:narrow?0:.22},
    ask1:{yaw:narrow?-1.57:-1.29,pitch:.43,d:narrow?7.9:6.93,ox:narrow?0:.16},
    ask2:{yaw:narrow?-1.18:-.77,pitch:.71,d:narrow?7.6:6.1,ox:narrow?0:.23},
    minds:{yaw:narrow?-1.29:-.91,pitch:narrow?.63:.50,d:narrow?7.9:6.95,ox:narrow?0:.28,oy:narrow?.045:.29},
    edge:{t:[-.7,.43,-.02],yaw:-1.42,pitch:.56,d:small?6.4:5,fov:.58},
    gate:{t:[-2.37,.4,-.29],yaw:-2.7,pitch:.62,d:narrow?4.6:3.22},
    island:{t:[0,0,0],yaw:-.38,pitch:.78,d:narrow?625:532,fov:.77,ox:narrow?0:.23,oy:0}
  }
  return {...base,...shots[shot]}
}
function interpolate(a,b,p) {
  const out={}
  for(const name of ['yaw','pitch','d','fov','ox','oy']) out[name]=mix(a[name],b[name],p)
  out.t=a.t.map((n,i)=>mix(n,b.t[i],p))
  return out
}
class Landscape {
  constructor(terrain) {
    this.terrain=terrain
    this.cv=$('view')
    this.fx=$('weather').getContext('2d')
    this.time=0; this.previous=0; this.frames=0; this.lastSample=0
    this.scale=1; this.fps=0; this.slow=0; this.stalls=0; this.yaw=0
    this.visible=true; this.landVisible=true; this.opts=null; this.frame=0
    this.tick=this.tick.bind(this)
    $('fps').hidden=new URLSearchParams(location.search).get('fps')!=='1'
    try {this.scene=makeScene(this.cv,terrain)} catch(error) {
      console.warn('無法啟動立體圖，切換至平面圖。',error.message)
    }
    if (!this.scene) this.useFlat()
    else this.cv.addEventListener('webglcontextlost',e=>{e.preventDefault();this.useFlat()},{once:true})
    this.resize=new ResizeObserver(()=>this.wake())
    this.resize.observe($('land'))
    // The transcript and the water share one clock. On a phone the reader
    // may have scrolled below the water, so skip drawing but keep the cues.
    this.observer=new IntersectionObserver(items=>{
      for(const item of items){
        if(item.target===$('stage'))this.visible=item.isIntersecting
        else this.landVisible=item.isIntersecting
      }
      this.resume()
    })
    this.observer.observe($('stage'))
    this.observer.observe($('land'))
    document.addEventListener('visibilitychange',()=>this.resume())
    stopMotion.addEventListener('change',()=>this.resume())
    addEventListener('pagehide',event=>{
      this.suspend()
      if(!event.persisted){this.scene?.dispose();this.resize.disconnect();this.observer.disconnect()}
    })
    addEventListener('pageshow',()=>this.resume())
    this.bindControl()
  }
  useFlat(){
    if(!this.cv.isConnected)return
    const focused=document.activeElement===this.cv
    this.scene?.dispose()
    this.scene=null
    this.scale=1
    const replacement=this.cv.cloneNode(false)
    this.cv.replaceWith(replacement); this.cv=replacement
    this.ctx=this.cv.getContext('2d')
    $('stage').classList.add('flat')
    if(this.opts){this.bindControl();this.wake()}
    if(focused)this.cv.focus({preventScroll:true})
  }
  bindControl(){
    const c=this.cv
    let drag=null
    c.addEventListener('keydown',event=>{
      if(['ArrowRight','ArrowLeft','Home'].includes(event.key)){
        event.preventDefault()
        this.yaw=event.key==='Home'?0:clamp(this.yaw+(event.key==='ArrowLeft'?-.05:.05),-.57,.57)
        this.wake()
      }
    })
    c.addEventListener('pointerdown',e=>{
      drag={x:e.clientX,yaw:this.yaw};c.setPointerCapture(e.pointerId)
    })
    c.addEventListener('pointermove',e=>{
      if(drag){this.yaw=clamp(drag.yaw+(drag.x-e.clientX)/c.clientWidth,-.57,.57);this.wake()}
    })
    c.addEventListener('lostpointercapture',()=>{drag=null})
  }
  suspend(){cancelAnimationFrame(this.frame);this.frame=0;this.previous=0;this.frames=0;this.lastSample=0}
  resume(){this.suspend();this.wake()}
  wake(){
    if(this.cv.isConnected&&!document.hidden&&this.visible&&!this.frame) this.frame=requestAnimationFrame(this.tick)
  }
  set(opts){
    this.opts=opts
    this.wake()
  }
  reset(){
    this.yaw=0;this.running=null;this.overlay=null;this.opts=null
    $('marks').replaceChildren()
    $('land').style.removeProperty('--wash')
  }
  play(seconds,update,done,pace=null){
    this.running={seconds,update,done,pace,start:this.time}
    if(stopMotion.matches||seconds===0) this.finish()
    else {update(0,0);this.wake()}
  }
  finish(){
    const r=this.running
    if(!r)return
    this.running=null
    r.update(1,r.seconds);r.done?.();this.wake()
  }
  tick(now){
    this.frame=0
    if(!this.cv.isConnected||document.hidden||!this.visible)return
    const dt=this.previous?Math.max(0,(now-this.previous)/1000):0
    this.previous=now
    this.time+=Math.min(.45,dt)
    const task=this.running
    if(task){
      const raw=this.time-task.start
      // A late CSS transition may hold this cue. Discard elapsed time spent
      // waiting, so the next beat cannot catch up by skipping a scene.
      const elapsed=task.pace?clamp(task.pace(raw),0,raw):raw
      task.start+=raw-elapsed
      if(stopMotion.matches||elapsed>=task.seconds)this.finish()
      else task.update(elapsed/task.seconds,elapsed)
    }
    if(this.opts&&this.landVisible)this.paint()
    if(!this.lastSample)this.lastSample=now
    this.frames++
    if(now-this.lastSample>=860){
      this.fps=(this.frames-1)*1000/(now-this.lastSample)
      if(this.scene&&this.landVisible&&!stopMotion.matches){
        this.slow=this.fps<42?this.slow+1:0
        if(this.slow>=2&&this.scale>.58){this.scale=Math.max(.58,this.scale*.82);this.slow=0}
        // A software renderer can expose WebGL but leave the slider stuck.
        // Give a smaller buffer a chance first, then preserve the interaction in 2D.
        this.stalls=this.fps<10?this.stalls+1:0
        if(this.stalls>=3)this.useFlat()
      }
      this.lastSample=now;this.frames=1
      this.metrics()
    }
    if(this.running||(!stopMotion.matches&&this.scene&&this.opts&&this.landVisible))this.wake()
    else {this.previous=0;this.lastSample=0;this.metrics()}
  }
  metrics(){
    const meter=$('fps')
    if(!meter.hidden)meter.textContent=!this.scene?'平面示意':stopMotion.matches?'減少動態':`${Math.round(this.fps)} fps · ${Math.round(100*this.scale)}%`
  }
  paint(){
    const c=this.cv,w=c.clientWidth,h=c.clientHeight
    if(!w||!h||!this.opts)return
    const ratio=Math.min(1.45,devicePixelRatio||1)*this.scale
    for(const el of [c,this.fx.canvas]){
      const factor=el===c?ratio:1
      const width=Math.round(w*factor), height=Math.round(h*factor)
      if(el.width!==width||el.height!==height){el.width=width;el.height=height}
    }
    const opt=this.opts
    const aspect=w/h/(opt.B&&!opt.Q?2:1)
    const t=stopMotion.matches?1:this.time
    const cam={...viewFor(opt.shot,aspect),...opt.camera}
    if(opt.shot==='minds'&&opt.B) {
      // Keep the two outlets above the row of heads. At portrait width
      // each half has less than a third of the scene's height to work with.
      if(aspect<.51)Object.assign(cam,{ox:.36,oy:.04,d:8.9,yaw:-1.5})
      else if(aspect<.94)Object.assign(cam,{ox:.10,oy:.22})
    }
    if(!opt.fixed)cam.yaw+=this.yaw+(stopMotion.matches?0:Math.sin(t*.17)*.019)
    const state={id:'shihmen',rain:0,dry:1,...opt,t,cam,twin:!!opt.B&&!opt.Q}
    let projection=null
    if(this.scene)projection=this.scene.frame(state)
    else flatFrame(this.ctx,this.terrain,c.width,c.height,state)
    const fx=this.fx
    fx.clearRect(0,0,w,h)
    if(state.id==='shihmen') weather(fx,w,h,t,state)
    this.overlay?.(fx,w,h,t,state,projection)
  }
}
function weather(ctx,w,h,t,s){
  const rain=clamp(s.rain)
  ctx.save()
  if(rain>.05){
    ctx.beginPath()
    for(let i=0;i<rain*w*.58;i++){
      const r=(i*197%337)/337
      const y=((i*.7261+t*(1.25+r))%1)*h
      const x=((i*.6173-y*.00027+1)%1)*w
      ctx.moveTo(x,y);ctx.lineTo(x-2-r*4,y+8+r*18)
    }
    ctx.strokeStyle=`rgba(196,236,255,${.23*rain})`;ctx.stroke()
  }else if (s.dry>.4){
    for(let i=0;i<Math.min(63,w*.06);i++){
      const k=i*97%263/263
      const x=((i*.7251+t*(.012+.014*k))%1)*w
      const y=(.19+(i*.3915%1)*.6+.05*Math.sin(t*.51+i))*h
      ctx.fillStyle=`rgba(255,221,154,${k*.57})`
      ctx.beginPath();ctx.arc(x,y,.3+1.18*k,0,2*Math.PI);ctx.fill()
    }
  }
  ctx.restore()
}
