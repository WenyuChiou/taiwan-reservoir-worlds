// Both renderers read the same delta-coded elevations, lake mask and storage knots.
// The small map exaggerates relief with shading only. It never changes storage.
function terrainGrid(d) {
  const n=d.w*d.h, heights=new Float32Array(n), basins=new Uint8Array(n)
  for(let y=0,head=0;y<d.h;y++){
    const row=y*d.w
    head+=d.z[row]
    for(let x=0,value=head;x<d.w;x++){
      if(x)value+=d.z[row+x]
      heights[row+x]=value*(d.q||1)
    }
  }
  for(const [k,lake] of (d.lakes||[]).entries()){
    let p=0,on=false
    for(const size of lake.rle){
      if(on)basins.fill(k+1,p,p+size)
      p+=size;on=!on
    }
    // The run list can omit trailing dry pixels.
  }
  return {heights,basins}
}
function lakeLevel(lake,fraction) {
  const at=clamp(fraction)*(lake.lv.length-1),i=Math.min(lake.lv.length-2,Math.floor(at))
  return lake.lv[i]+(lake.lv[i+1]-lake.lv[i])*(at-i)
}

function paintBuffer(w,h) {
  const canvas=document.createElement('canvas')
  canvas.width=w;canvas.height=h
  const g=canvas.getContext('2d')
  return {canvas,g,pixels:g.createImageData(w,h)}
}
const reliefMaps=new WeakMap()
function reliefMap(d) {
  if(reliefMaps.has(d))return reliefMaps.get(d)
  const {heights:z,basins}=terrainGrid(d)
  const whole=!d.lakes?.length, scale=whole?3:4, w=d.w*scale,h=d.h*scale
  const sheet=paintBuffer(w,h),rgb=sheet.pixels.data
  // Surface normals use metres per grid cell. The coastline remains a clip path.
  const step=whole?1200:d.cell*1000, steep=whole?2.7:1.9
  const light=new Float32Array(z.length),ridge=new Float32Array(z.length)
  const at=(x,y)=>z[clamp(y,0,d.h-1)*d.w+clamp(x,0,d.w-1)]
  for(let y=0;y<d.h;y++)for(let x=0;x<d.w;x++){
    const i=y*d.w+x
    const a=(at(x+1,y)-at(x-1,y))*steep/(2*step),b=(at(x,y+1)-at(x,y-1))*steep/(2*step)
    const cosine=(.58+.81*b-.1*a)/Math.sqrt(1+a*a+b*b)
    let shade=1
    for(let k=1;k<=13&&k<=y;k++){
      const horizon=(at(x+Math.round(.14*k),y-k)-z[i])/step
      shade=Math.min(shade,clamp(1.3-(horizon-k*.38)))
    }
    const surround=(at(x-4,y)+at(x+4,y)+at(x,y+4)+at(x,y-4))*.25
    ridge[i]=clamp((z[i]-surround)/step,-1,1)
    light[i]=Math.max(0,cosine)*(.32+.68*shade)
  }

  // Cache a relief plate and a sparse list of cells near the water.
  const edge=[],lake=d.lakes?.[0]
  let loX=w,loY=h,hiX=0,hiY=0
  function blend(field,i,u,v){
    return mix(mix(field[i],field[i+1],u),mix(field[i+d.w],field[i+d.w+1],u),v)
  }
  let seed=37
  for(let y=0;y<h;y++){
    const fy=clamp((y+.5)/scale-.5,0,d.h-1),iy=Math.min(d.h-2,Math.floor(fy)),v=fy-iy
    for(let x=0;x<w;x++){
      const fx=clamp((x+.5)/scale-.5,0,d.w-1),ix=Math.min(d.w-2,Math.floor(fx)),u=fx-ix
      const cell=iy*d.w+ix,offset=(y*w+x)*4
      const elevation=blend(z,cell,u,v),sun=blend(light,cell,u,v),crest=blend(ridge,cell,u,v)
      const masked=!whole&&blend(basins,cell,u,v)>.42
      seed=(Math.imul(1664525,seed)+1013904223)>>>0
      const grain=seed/4294967296-.5
      const tint=clamp((elevation-(whole?350:180))/(whole?2800:850))
      const lit=clamp(.035+sun*.89+crest*.125+grain*.16)
      const ridgeLine=elevation%(whole?300:65)<(whole?14:3)?10:0
      const haze=22*tint+ridgeLine
      let r=19+lit*103+haze,g=52+lit*110+haze,b=56+lit*43+haze
      if(whole){
        const coast=clamp(1-elevation/190)
        r+=49*coast+22*tint;g+=29*coast;b+=10*coast
      }else if(masked&&elevation<=lake.full+3){
        const dry=clamp((elevation-175)/68)
        const stratum=elevation%6<1.3?15:0
        const value=34*lit+grain*22+stratum
        r=121+dry*63+value;g=73+dry*57+value;b=48+dry*32+value
        loX=Math.min(loX,x);loY=Math.min(loY,y);hiX=Math.max(hiX,x);hiY=Math.max(hiY,y)
        edge.push(x,y,elevation,grain)
      }
      rgb[offset]=r;rgb[offset+1]=g;rgb[offset+2]=b;rgb[offset+3]=255
    }
  }
  sheet.g.putImageData(sheet.pixels,0,0)
  const plate={land:sheet.canvas,scale}
  if(edge.length){
    const width=hiX-loX+1,height=hiY-loY+1
    const cells=new Float32Array(edge.length)
    for(let i=0;i<edge.length;i+=4){
      const x=edge[i],y=edge[i+1]
      cells[i]=4*((y-loY)*width+x-loX)
      cells[i+1]=edge[i+2]
      cells[i+2]=edge[i+3]*17+Math.sin(y*.84+x*.21)*4
      cells[i+3]=clamp(1-(x+y-loX-loY)/(width+height))
    }
    Object.assign(plate,{cells,ox:loX/scale,oy:loY/scale,width:width/scale,height:height/scale,
      layers:[],make:()=>paintBuffer(width,height)})
  }
  reliefMaps.set(d,plate)
  return plate
}

// Redraw just the lake rectangle. Each simultaneous view has a separate
// small surface, so equal water levels can be reused without readback.
function paintShore(g,plate,lake,side,column) {
  if(!plate.cells)return
  const level=side.fill[0]>0?lakeLevel(lake,side.fill[0]):-Infinity
  const previous=side.reference!=null?lakeLevel(lake,side.reference):-Infinity
  const layer=plate.layers[column]??=plate.make()
  const key=[level,previous,side.role].join('/')
  if(layer.key!==key){
    const c=plate.cells,rgba=layer.pixels.data
    const color=ink[side.role]||'#ffe9bd'
    const bank=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16))
    for(let i=0;i<c.length;i+=4){
      const j=c[i],margin=level-c[i+1]
      const reference=Math.abs(c[i+1]-previous)<1.05
      if(margin<=0&&!reference){rgba[j+3]=0;continue}
      if(margin<=1.55){
        rgba[j]=margin<=0?250:bank[0]
        rgba[j+1]=margin<=0?231:bank[1]
        rgba[j+2]=margin<=0?188:bank[2]
        rgba[j+3]=margin<=0?175:255
      }else{
        const depth=clamp(margin/19)
        const sun=c[i+2]+c[i+3]*23
        rgba[j]=85-74*depth+sun
        rgba[j+1]=198-91*depth+sun
        rgba[j+2]=193-61*depth+sun
        rgba[j+3]=255
      }
    }
    layer.g.putImageData(layer.pixels,0,0)
    layer.key=key
  }
  g.drawImage(layer.canvas,plate.ox,plate.oy,plate.width,plate.height)
}
