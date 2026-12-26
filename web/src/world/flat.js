// Shaded maps use the same reservoirs and the same seven-day calculation as WebGL.
function islandFrame(w,h){
  if(w<h) return {x:w*.52,y:h*.59,scale:Math.min(w/2.6,h/(w<h*.67?6.55:5.7))}
  return {x:w*.65,y:h*.51,scale:Math.min(w/3.4,h/4.45)}
}
function atlas(ctx,terrain,width,height) {
  const {taiwan:d,coast}=terrain
  const {x,y,scale}=islandFrame(width,height)
  ctx.save()
  ctx.fillStyle='#092b39';ctx.fillRect(0,0,width,height)
  ctx.translate(x,y)
  ctx.scale(scale,scale)
  const sea=ctx.createRadialGradient(.65,-1.8,.2,0,-.85,2.9)
  sea.addColorStop(0,'#698980');sea.addColorStop(.67,'#174253');sea.addColorStop(1,'#052534')
  ctx.fillStyle=sea
  ctx.fillRect(-width/scale,-height/scale,width*2/scale,height*2/scale)
  const shore=new Path2D()
  for (const ring of coast) {
    ring.forEach(([x,y],i)=>shore[i?'lineTo':'moveTo']((x-121)*.91,23.65-y))
    shore.closePath()
  }
  ctx.lineJoin='round'
  for (const radius of [.24,.17,.09,.04,.014]) {
    ctx.lineWidth=radius
    ctx.strokeStyle=radius>.04?'#92f3e320':'#92f3e394'
    ctx.stroke(shore)
  }
  ctx.clip(shore)
  const [south,north,west,east]=d.bbox
  ctx.fillStyle='#567f72';ctx.fill(shore)
  ctx.drawImage(reliefMap(d).land,(west-121)*.91,23.65-north,(east-west)*.91,north-south)
  ctx.restore()
}

// Screen position in fractions of one panel. The pouring arc uses this same outlet.
function mapCamera(w,h,state) {
  const wide=w>h*1.23,narrow=w<h*.65
  const homeside=wide&&state.shot==='home'
  const close=state.shot==='gate'
  const pair=state.shot==='minds'&&state.B
  const u=close?.60:homeside?.48:narrow?.32:.29
  const v=close?.675:pair?(narrow?.70:.58):state.Q?.67:narrow?.615:.67
  const offset=clamp((state.cam.yaw+1.15)*.38,-.5,.5)
  const angle=(close?-.85:-Math.atan2(h*.48,w*(.85-u)))+offset
  const dx=Math.cos(angle),dy=Math.sin(angle)
  const scale=close?Math.hypot(w,h)/70:Math.hypot(w*(.86-u),h*.49)/(state.Q?126:98)
  return {u,v,dx,dy,scale}
}
function mapChannel(ctx,d,side) {
  // Dots are illustrative demand lights, drawn away from the water.
  ctx.lineCap='round';ctx.lineJoin='round'
  const path=new Path2D()
  const [x,y]=d.toe
  path.moveTo(x,y+3)
  for(const point of d.down)path.lineTo(...point)
  function line(p,size,color) {
    ctx.strokeStyle=color;ctx.lineWidth=size;ctx.stroke(p)
  }
  line(path,4.1,'#45372755')
  line(path,3.4,'#96785b77')
  line(path,1.8,'#5b554866')
  if(side.out>0){
    line(path,.45+4*side.out,'#c4f6ef')
    line(path,.25+3.5*side.out,'#53b3ba')
    ctx.fillStyle='#d6fff7a6'
    for(let j=1;j<d.down.length-1;j+=2){
      const [a,b]=d.down[j],spread=side.out*1.15
      const size=.12+side.out*(.1+(j%5)*.07)
      ctx.beginPath()
      ctx.arc(a+Math.cos(2*j)*spread,b+Math.sin(j*5)*spread,size,0,2*Math.PI)
      ctx.fill()
    }
  }
  for(let i=0;i<Math.round(side.supply*77);i++){
    const row=i%8,col=(i*7)%11
    const lx=x+col*.97+4+(i%5)*.13,ly=y-14-row*1.55+col*.44
    ctx.fillStyle='#ffc65b49';ctx.fillRect(lx-.29,ly-.29,1,1)
    ctx.fillStyle='#ffde86';ctx.fillRect(lx,ly,.42,.42)
  }
  const damY=(d.lip[1]+y)/2
  ctx.translate(d.lip[0],damY)
  ctx.fillStyle='#17383788';ctx.fillRect(-5.7,-3,12.7,4.8)
  ctx.fillStyle='#767569';ctx.fillRect(-6.2,-2.3,12.4,4)
  ctx.fillStyle='#e5d1ac';ctx.fillRect(-6.4,.5,12.8,1.2)
  ctx.fillStyle='#444f50';ctx.fillRect(-6.3,.9,12.6,.43)
  for(let i=-3;i<=3;i++){
    ctx.fillStyle='#a7a298';ctx.fillRect(i*1.64-.69,-2,1.38,2.6)
    ctx.fillStyle='#565e5e';ctx.fillRect(i*1.64-.57,-1.95,1.14,2-side.out*.7)
    if(side.out>0){
      ctx.fillStyle='#dbfffa';ctx.fillRect(i*1.64-.42,-2.1,.84,.88*side.out)
    }
  }
  if(side.out>0){
    const plume=ctx.createLinearGradient(0,-1.8,0,-8)
    plume.addColorStop(0,'#f5fbf2');plume.addColorStop(1,'#75caca00')
    ctx.fillStyle=plume
    const mouth=.3+4.9*side.out
    ctx.beginPath();ctx.moveTo(-mouth,-1.5);ctx.lineTo(mouth,-1.5)
    ctx.lineTo(mouth*.54,-8);ctx.lineTo(-mouth*.54,-8);ctx.fill()
  }
}
function mapPanel(ctx,d,side,state,camera,bounds,index) {
  const [x,y,w,h]=bounds
  const {u,v,dx,dy}=camera
  const cx=d.lip[0]+.5,cy=(d.lip[1]+d.toe[1])*.5+.5
  let zoom=camera.scale
  // Fit every viewport corner inside the DEM even after dragging.
  for(const a of [-u*w,(1-u)*w])for(const b of [-v*h,(1-v)*h]){
    const sx=a*dx+b*dy,sy=b*dx-a*dy
    zoom=Math.max(zoom,sx/(sx<0?-cx:d.w-cx),sy/(sy<0?-cy:d.h-cy))
  }
  const map=reliefMap(d)
  ctx.save()
  ctx.translate(x,y)
  ctx.beginPath();ctx.rect(0,0,w,h);ctx.clip()
  ctx.save()
  ctx.translate(w*u,h*v)
  zoom*=1.02
  ctx.transform(dx*zoom,dy*zoom,-dy*zoom,dx*zoom,0,0)
  ctx.translate(-cx,-cy)
  ctx.drawImage(map.land,0,0,d.w,d.h)
  paintShore(ctx,map,d.lakes[0],side,index)
  ctx.translate(.5,.5)
  mapChannel(ctx,d,side)
  ctx.restore()
  const rain=side.rain??state.rain
  const glaze=ctx.createLinearGradient(w*.7,0,w*.3,h)
  glaze.addColorStop(0,rain>.35?'#adbfc680':'#f8bc806b')
  glaze.addColorStop(.49,'#a6ccbd00')
  glaze.addColorStop(1,'#082b3673')
  ctx.fillStyle=glaze;ctx.fillRect(0,0,w,h)
  ctx.restore()
}

function flatFrame(ctx,terrain,width,height,state) {
  if(state.id==='taiwan')return atlas(ctx,terrain,width,height)
  const {Q,A,B}=state
  const sides=Q||(B?[A,B]:[A])
  const w=sides.length===1?width:width/2,h=Q?height/2:height
  const camera=mapCamera(w,h,state)
  sides.forEach((side,i)=>mapPanel(ctx,terrain.shihmen,side,state,camera,[i%2*w,Math.floor(i/2)*h,w,h],i))
  state.flatOutlet=[camera.u,camera.v]
}
