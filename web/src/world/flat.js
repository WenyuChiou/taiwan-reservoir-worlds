// An illustrated elevation view for 2D-only devices. The same state drives each view.
function atlas(ctx, coast, width, height) {
  const scale=Math.min(width/2.6,height/4.3)
  ctx.save()
  ctx.translate(width*.54,height*.52)
  ctx.scale(scale,scale)
  const sea=ctx.createLinearGradient(0,-2.5,0,2.5)
  sea.addColorStop(0,'#718a81'); sea.addColorStop(1,'#062331')
  ctx.fillStyle=sea
  ctx.fillRect(-width/scale,-height/scale,width*2/scale,height*2/scale)
  const shore=new Path2D()
  for (const ring of coast) {
    ring.forEach(([x,y],i)=>shore[i?'lineTo':'moveTo']((x-121)*.91,23.65-y))
    shore.closePath()
  }
  for (const radius of [.24,.17,.09,.04,.014]) {
    ctx.lineWidth=radius
    ctx.strokeStyle=radius>.04?'#92f3e320':'#92f3e394'
    ctx.stroke(shore)
  }
  ctx.clip(shore)
  ctx.fillStyle='#55978c';ctx.fill(shore)
  ctx.rotate(.38)
  for(let i=0;i<27;i++) {
    ctx.fillStyle=`hsl(${168+i},${35+i}%,${25+i*.65}%)`
    ctx.beginPath()
    ctx.moveTo(1.6,-2.25)
    for(let j=0;j<140;j++){
      ctx.lineTo(-.82+i*.049+.07*Math.sin(j*.35+.26*i)+.055*Math.cos(.9*j-.13*i)+.034*Math.sin(j*2),j*.032-2.3)
    }
    ctx.lineTo(1.6,2.25);ctx.fill()
  }
  ctx.restore()
}

function flatValley(ctx, bounds, side, rain=0, angle=0) {
  const [x,y,width,height]=bounds
  ctx.save()
  ctx.beginPath();ctx.rect(x,y,width,height);ctx.clip()
  ctx.translate(x,y)
  ctx.scale(width/640,height/640)
  const dawn=ctx.createLinearGradient(0,0,360,640)
  dawn.addColorStop(0,rain>.35?'#83919b':'#ecae7a')
  dawn.addColorStop(.42,'#517566');dawn.addColorStop(1,'#082c35')
  ctx.fillStyle=dawn;ctx.fillRect(0,0,640,640)
  for(let k=0;k<9;k++){
    const ridge=new Path2D()
    ridge.moveTo(0,650)
    for(let i=0;i<=80;i++){
      const r=i*.16+angle*(k+1)*.45
      ridge.lineTo(i*8,70+k*44+25*Math.sin(r+k)+15*Math.cos(r*2.9-k)+5*Math.cos(r*7))
    }
    ridge.lineTo(640,650)
    ctx.fillStyle=`hsl(${150+k*5},${18+k*5}%,${53-k*5}%)`
    ctx.fill(ridge)
    ctx.strokeStyle='#d7f2be4d';ctx.lineWidth=1.4;ctx.stroke(ridge)
  }
  const lake=new Path2D('M700 120 Q485 129 446 192 C380 250 251 176 248 238 C245 292 481 260 444 332 S151 328 162 438')
  const river=new Path2D('M162 438 Q176 501 278 492 C450 475 304 600 670 552')
  const trace=(path,thick,color)=>{
    if(thick>0){ctx.strokeStyle=color;ctx.lineWidth=thick;ctx.stroke(path)}
  }
  ctx.lineCap='round'
  for(let i=0;i<12;i++) trace(lake,108-i*8,i%2?'#af7853':'#ce9868')
  const amount=side.fill[0]
  if(amount>0){
    const w=101*Math.sqrt(amount)
    trace(lake,w+5,ink[side.role]);trace(lake,w,'#179aab');trace(lake,w*.58,'#107583')
  }
  if(side.out>0) {
    trace(river,5+side.out*49,'#a5f9ee');trace(river,3+side.out*44,'#38b2bd')
  }
  ctx.fillStyle='#d9c9a8';ctx.fillRect(108,429,116,15)
  for(let i=0;i<7;i++){ctx.fillStyle='#947e67';ctx.fillRect(112+16*i,430,4,16)}
  ctx.fillStyle='#ffd994'
  for(let i=0;i<Math.round(side.supply*77);i++){
    ctx.fillRect(291+i*119%167,403+Math.floor(i/12)*8+Math.cos(i*3)*4,4,4)
  }
  ctx.restore()
}

function flatFrame(ctx,terrain,width,height,options) {
  if(options.id==='taiwan') return atlas(ctx,terrain.coast,width,height)
  const {Q,A,B,rain,cam}=options
  const sides=Q|| (B?[A,B]:[A])
  const w=sides.length===1?width:width/2, h=Q?height/2:height
  sides.forEach((side,i)=>flatValley(ctx,[i%2*w,Math.floor(i/2)*h,w,h],side,rain,cam.yaw))
}
