// Injected only into a temporary copy of the validated game on a rendering runner.
// The clock is the frame index, independent of browser paint or network timing.
;(() => {
  const fps=24, cuts=[0,3,8,14,20,26,30], answers=[1,0,1], pick=159
  const smooth=x=>x<=0?0:x>=1?1:x*x*(3-2*x)
  const ramp=(x,a,b)=>smooth((x-a)/(b-a))
  const clampTime=t=>Math.min(1,Math.round(t*fps)/(5*fps-1))
  function plan(i,may) {
    if(!Number.isInteger(i)||i<0||i>=30*fps)throw Error('Frame outside film')
    if(!Number.isInteger(may)||may<0||may>=308)throw Error('May 25 not found')
    const t=i/fps, shot=cuts.findIndex(s=>t<s)-1, time=t-cuts[shot]
    const end=shot===4&&time>=5
    // Cross all 44 weeks in five seconds, then return to May 25 for one second.
    return {t,shot,time,pick,answers,
      amount:Math.round(120+132*ramp(time,.35,2.25)-(252-pick)*ramp(time,2.3,4)),
      reveal:[0,1.3,3.2].map(a=>ramp(time,a,a+.66)),
      weekDay:Math.min(6,Math.floor(time*7/4.75)),
      day:end?may:Math.round(307*clampTime(time)),end}
  }

  function entry(arm,day) {
    const row=arm.days[day]
    if(!row)return {state:'停止推演',row:null}
    const r=arm.records.find(x=>x.period.from<=row.date&&row.date<=x.period.to)
    if(!r||!Number.isFinite(row.end)||!(row.capacity>0))throw Error('Invalid day')
    const by=r.rule_check.decided_by
    if(!['model','failed','code_after_rejection','code_no_calls_left'].includes(by))throw Error('Unknown decision source')
    return {state:row.failed||by==='failed'?'失敗・程式接手':by==='model'?'AI 決定':'程式代決',row}
  }
  const titleFor=views=>views.some(v=>v.state==='AI 決定')?'同一個 AI，四種規則。':'四種規則・本日無 AI 決定'
  if(typeof window==='undefined'){
    module.exports={plan,entry,cuts,fps,titleFor}
    return
  }

  if(sample!==false||!stage?.scene||!week.comparison?.estimated||!Number.isFinite(week.comparison.release))
    throw Error('A recorded run, a documented operator week and WebGL are required')
  stage.suspend()
  stage.resize.disconnect()
  stage.observer.disconnect()
  stage.wake=()=>{}
  const cv=document.createElement('canvas')
  const w=cv.width=stage.cv.width=innerWidth, h=cv.height=stage.cv.height=innerHeight
  const ctx=cv.getContext('2d',{alpha:false}), tall=h>w, mid=w/2, pad=tall?42:60
  const may=data.history.season.findIndex(d=>d[0]==='2021-05-25')
  const estimate=people.items['you'+answers.join('')].amount
  const valid=Number.isFinite(estimate)
  const white='#fff9e9', dark='#051722', blue='#92e6fd', violet='#eacaff'
  const question=shortAnswers({answers}).join('・')
  const notice=data.info.rule_verified?'重播已保存的決定':data.info.rule_note
  const base={...homeCamera(w/h),ox:tall?0:.26,oy:tall?.02:0}
  const font='"Noto Sans CJK TC","Noto Sans TC",sans-serif'
  const text=(s,x,y,n,color=white,align='left',max=w-2*pad,weight=700)=>{
    ctx.save()
    ctx.font=weight+' '+n+'px '+font
    ctx.textAlign=align
    ctx.textBaseline='middle'
    ctx.fillStyle=color
    ctx.shadowColor='#00111ee6'
    ctx.shadowBlur=7
    ctx.lineJoin='round'
    ctx.lineWidth=Math.max(n*.06,1.8)
    ctx.strokeStyle='#001923ac'
    const width=ctx.measureText(s).width
    if(width>max*1.22)throw Error('Film text too wide: '+s)
    ctx.strokeText(s,x,y,max)
    ctx.fillText(s,x,y,max)
    ctx.restore()
  }
  const center=(s,y,n,c,max)=>text(s,mid,y,n,c,'center',max)
  const box=(x,y,b,a,color,r=0)=>{
    ctx.fillStyle=color
    ctx.beginPath()
    ctx.roundRect(x,y,b,a,r)
    ctx.fill()
  }
  function shade(x,y,X,Y,color){
    const g=ctx.createLinearGradient(x,y,X,Y)
    g.addColorStop(0,color);g.addColorStop(1,'#06142100')
    box(0,0,w,h,g)
  }
  function finger(x,y){
    ctx.save()
    ctx.translate(x,y+6)
    ctx.rotate(-.27)
    const outline=new Path2D('M-7 34V5C-7-4 7-4 7 5V22C8 15 19 16 20 23C23 18 32 20 33 26C37 23 46 25 46 32V51Q46 58 37 69H3L-21 41C-26 34-18 28-7 37Z')
    ctx.lineWidth=4;ctx.strokeStyle=dark;ctx.fillStyle=white
    ctx.stroke(outline);ctx.fill(outline)
    ctx.restore()
  }
  function drawGlass(x,y,z){
    ctx.save()
    ctx.translate(x,y)
    ctx.scale(z,z)
    const glass=ctx.createRadialGradient(15,12,6,0,0,60)
    glass.addColorStop(0,'#c0e5ff70')
    glass.addColorStop(.6,'#8559cfc9')
    glass.addColorStop(1,'#f6defd')
    const drop=new Path2D('M0-80C-3-55-48-13-48 9A48 48 0 1 0 48 9C48-13 3-55 0-80Z')
    ctx.fillStyle=glass;ctx.fill(drop)
    ctx.strokeStyle=white;ctx.lineWidth=2;ctx.stroke(drop)
    ctx.lineWidth=5;ctx.beginPath();ctx.arc(0,0,10,Math.PI,2*Math.PI);ctx.stroke()
    box(-17,0,34,25,white,5)
    box(-2,7,4,10,'#6c50a9',2)
    ctx.restore()
  }
  function scene(t,opt){
    const state={t,id:'shihmen',cam:base,rain:0,dry:1,twin:!!opt.B,...opt}
    const projection=stage.scene.frame(state)
    if(stage.scene.gl.getError()!==0||stage.scene.gl.isContextLost())throw Error('WebGL frame failed')
    // Keep this copy synchronous with WebGL, before its back buffer is discarded.
    ctx.drawImage(stage.cv,0,0)
    if(state.id==='taiwan')pillars(ctx,w,h,t,state,projection)
    else weather(ctx,w,h,t,state)
  }
  function filmTitle(title,kicker){
    if(tall)shade(0,0,0,h*.36,'#041422fa')
    else shade(0,0,w*.70,0,'#041422ea')
    text(kicker,pad,tall?126:103,tall?28:25,blue)
    text(title,pad,tall?202:166,tall?52:51)
  }
  function baseline(stock){
    return {...world(stock/week.capacity,0,'human',0),reference:1}
  }
  function opening({time,t}){
    const near={...base,pitch:.32,d:tall?4.9:4.45,ox:0,yaw:-1.34,oy:.05}
    const cam=interpolate(near,base,ramp(time,0,3))
    scene(t,{A:baseline(week.start),cam})
    filmTitle('水庫只剩一成。','2021.05.25　石門水庫')
    const y=tall?h-245:h-166
    text('換你接班。',pad,y,45)
    text('起點 '+gameLevel()+' ・ 前日 17 時',pad,y+62,tall?26:22,blue)
  }
  function sliderShot({time,t,amount}){
    const line=weekLine(amount,true), A=lineWorld(line,'you')
    A.out=world(0,Math.min(week.start,amount)).out
    scene(t,{A})
    filmTitle('每天放多少水？','示範作答　'+question)
    const x=pad, y=tall?h-312:h-190, length=tall?w-2*pad:w*.46
    const pos=x+length*amount/400
    shade(0,h,0,y-172,'#03131efc')
    text(amount+' 萬 m³',x,y-83,53,ink.you)
    box(x,y-5,length,10,'#cbe9f685',5)
    box(x,y-5,pos-x,10,ink.you,5)
    ctx.fillStyle=ink.you
    ctx.beginPath();ctx.arc(pos,y,19,0,Math.PI*2);ctx.fill()
    if(time<4.33)finger(pos,y)
    drawGlass(tall?w-116:x+length-38,y-92,.77+Math.sin(t*3)*.032)
    const days=week.start/amount
    text('沒有進水能撐 '+fmt(days)+' 天',tall?x:w*.57,tall?y+99:y-30,31)
    text('零入流試算・七天後剩 '+percent(A.fill[0]),tall?x:w*.57,tall?y+151:y+26,25,blue)
  }

  function revealShot({t,time,reveal}){
    const human=week.comparison.release
    const options=[['你選的',pick,ink.you],['AI 猜你',estimate,ink.ai],['水庫人員・七日平均推估',human,ink.human]]
    // Each row previews a constant daily amount without new inflow, not observed storage.
    const k=reveal[2]>0?2:reveal[1]>0?1:0
    const rate=options[k][1]
    const toWorld=v=>lineWorld(weekLine(v,true),['you','ai','human'][k])
    const has=Number.isFinite(rate)
    if(has){
      const A=toWorld(rate)
      const prev=options[(k===2&&valid)?1:0][1]
      A.fill[0]=mix(toWorld(prev).fill[0],A.fill[0],reveal[k])
      scene(t,{A})
    }else box(0,0,w,h,dark)
    filmTitle('AI 猜到你了嗎？','5 月 25 日至 31 日・萬 m³／日')
    const y=tall?h-577:242, length=tall?w-pad*2:w*.43
    const ceiling=Math.max(400,human,pick,valid?estimate:0)
    options.forEach(([name,value,color],j)=>{
      if(!reveal[j])return
      const lineY=y+j*(tall?122:94)
      text(name,pad,lineY,tall?27:23,color)
      text(Number.isFinite(value)?fmt(value):'沒有猜測',pad+length,lineY,33,color,'right',length*.36)
      if(Number.isFinite(value)){
        box(pad,lineY+29,length,13,'#e8feff40',6)
        if(value>0)box(pad,lineY+29,length*value/ceiling*reveal[j],13,color,6)
      }
    })
    if(reveal[1]===0)drawGlass(tall?w-125:w*.73,tall?h*.41:h*.46,1+ramp(time,.95,1.30)*.38)
    text(has?'山谷按當列日量試算七天，假設沒有進水':'沒有有效的猜測，山谷留白',
      pad,tall?h-144:h-110,tall?25:22,white)
    text('當年人員掌握的資訊不同',pad,tall?h-102:h-77,tall?23:20,blue)
  }
  function mark(point,x,y,b,a){
    // Never turn a missing observation into a zero-height reservoir in a comparison.
    if(!point.row)box(x,y,b,a,dark)
  }
  function simView(point,rain=0){
    const row=point.row
    if(!row)return {...world(0,0,'ai',0),rain:0}
    return {...world(row.end/row.capacity,row.applied,'ai',row.demand?row.applied/row.demand:1),rain}
  }
  function fourShot({t,weekDay:i}){
    const rain=clamp(week.rain[i]/50)
    const views=arms.map(([key])=>entry(week.arms[key],i))
    const cam={...viewFor('',tall?.66:1.4),oy:-.06,yaw:-1.043+t*.004,d:tall?8:6.7}
    scene(t,{cam,Q:views.map(v=>simView(v,rain)),rain,dry:0})
    views.forEach((v,j)=>{
      const x=j%2*mid,y=j<2?0:h/2
      mark(v,x,y,mid,h/2)
      const line=y+(j<2?(tall?196:132):(tall?70:46))
      text(arms[j][1],x+32,line,tall?35:32,white)
      const level=v.row?' ・ '+percent(v.row.end/v.row.capacity):''
      text(v.state+level,x+32,line+(tall?50:40),tall?24:23,v.state==='AI 決定'?violet:blue,'left',mid-55)
    })
    box(mid-2,0,4,h,dark);box(0,h/2-2,w,4,dark)
    shade(0,0,0,tall?190:120,'#041722ff')
    center(titleFor(views),tall?67:49,tall?45:38)
    center('2021.05.'+(25+i)+'　日末蓄水率',tall?126:92,tall?27:22,blue)
  }
  function droughtShot({t,day:i,end}){
    const [day,,mm]=data.history.season[i]
    const baseDay=policy.baselines.rule[i], cap=policy.capacity[i]
    const limit=policy.demand[i], point=entry(policy.arms.gate,i)
    const A=world(baseDay.end/cap,baseDay.applied,'rule',limit?baseDay.applied/limit:1)
    const rain=clamp(mm/50), B=simView(point,rain)
    const cam={...viewFor('',w/h/2),ox:tall?.21:0,d:tall?9.2:7.4,oy:.03}
    scene(t,{A,B,cam,rain,dry:clamp(.85-rain)})
    mark(point,mid,0,mid,h)
    box(mid-2,0,4,h,dark)
    shade(0,0,0,h*.36,'#031320ff')
    center(end?'回看 5 月 25 日':'快轉 44 週',tall?106:70,tall?52:45)
    center(day.replaceAll('-','.')+'　日末蓄水率',tall?179:127,tall?26:24,blue)
    const y=tall?h-268:h-179
    const lines=[['照規線',percent(baseDay.end/cap),'程式試算'],['有把關',point.row?percent(B.fill[0]):'—',point.state]]
    for(let j=0;j<2;j++){
      const x=mid*(j+.5),[label,value,source]=lines[j]
      text(label,x,y,32,white,'center')
      text(value,x,y+53,46,j?violet:blue,'center')
      text(source,x,y+102,tall?26:22,white,'center')
    }
    box(pad,h-54,w-2*pad,4,'#ace8ff33',2)
    box(pad,h-54,(w-2*pad)*(i+1)/308,4,blue,2)
  }
  function closing({t,time}){
    const wide=cameraOfIsland(tall)
    const near={...wide,t:islandPoint('shihmen'),d:142,yaw:-.52,pitch:.63,ox:0,oy:0}
    const cam=interpolate(near,{...wide,oy:tall?0:.09},ramp(time,0,1.85))
    scene(t,{id:'taiwan',A:{fill:[]},dry:0,cam,growth:ramp(time,1.05,2.1)})
    const x=pad, y=tall?116:109
    if(tall)shade(0,0,0,h*.29,'#031924e6')
    else shade(0,0,w*.58,0,'#031924e6')
    shade(0,h,0,h-(tall?405:245),'#041825ff')
    text('台灣水庫平行世界',x,y,29,blue)
    text('AI 猜得到人會',x,y+78,tall?57:58)
    text('怎麼決定嗎？',x,y+152,tall?57:58)
    const right=entry(week.arms.gate,6)
    const line=tall?h-312:h-305
    text('石門 5.31　真人重建',x,line,25,ink.human)
    text('有把關・'+right.state,x,line+43,25,ink.ai)
    text('Wenyu Chiou',x,line+107,32,white)
    text('github.com/WenyuChiou/taiwan-reservoir-worlds',x,line+154,tall?25:24,blue)
    const legal=['Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014',
      'and © Airbus Defence and Space GmbH 2014-2018 provided under',
      'COPERNICUS by the European Union and ESA; all rights reserved.']
    legal.forEach((s,i)=>text(s,x,h-112+i*22,tall?18:16,white,'left',w-pad*2,500))
    if(!tall)text('水文　經濟部水利署北區水資源分署',w-pad,h-74,19,white,'right')
    else text('水文　經濟部水利署北區水資源分署',pad,47,21,white)
  }
  const draw=[opening,sliderShot,revealShot,fourShot,droughtShot,closing]
  window.filmFrame=i=>{
    const f=plan(i,may)
    ctx.save()
    draw[f.shot](f)
    box(0,h-46,w,46,'#041522e8')
    center('模擬・AI 可能看過史料　'+notice,h-23,tall?22:19,white)
    ctx.restore()
    return cv.toDataURL('image/jpeg',.965)
  }
})()
