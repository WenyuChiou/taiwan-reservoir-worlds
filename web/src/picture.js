// Draw from the current terrain buffer inside the user's action. No image service.
function resultCard(){
  const canvas=document.createElement('canvas')
  canvas.width=1200;canvas.height=630
  const ctx=canvas.getContext('2d')
  const value=app.play.amount,prediction=guess()?.amount
  const stored=weekLine(value)[6].end
  ctx.fillStyle='#082329';ctx.fillRect(0,0,1200,630)
  const scene=stage.opts,overlay=stage.overlay
  stage.overlay=null
  try{
    stage.opts={A:lineWorld(weekLine(value),'you'),camera:{ox:0,oy:0}}
    stage.paint()
    const src=stage.cv,ratio=Math.max(680/src.width,630/src.height)
    const w=src.width*ratio,h=src.height*ratio
    ctx.drawImage(src,884-w/2,315-h/2,w,h)
  }finally{stage.opts=scene;stage.overlay=overlay;stage.paint()}
  const shade=ctx.createLinearGradient(0,0,1200,0)
  shade.addColorStop(0,'#061e26');shade.addColorStop(.48,'#061e26');shade.addColorStop(.71,'#061e2650');shade.addColorStop(1,'#061e2600')
  ctx.fillStyle=shade;ctx.fillRect(0,0,1200,630)
  const soft=ctx.createLinearGradient(0,440,0,630)
  soft.addColorStop(0,'#061e2600');soft.addColorStop(1,'#061e26f7')
  ctx.fillStyle=soft;ctx.fillRect(0,440,1200,190)
  const print=(str,x,y,size,weight=700,color='#fff9ec',width=1080)=>{
    ctx.font=`${weight} ${size}px "Noto Sans TC","Microsoft JhengHei",sans-serif`
    ctx.fillStyle=color;ctx.fillText(str,x,y,width)
  }
  print('台灣水庫平行世界     /     石門 · 2021.05.25',60,71,24,700,'#a5e4de')
  print(Number.isFinite(prediction)?verdict(prediction,value):'如果換我管石門水庫',60,158,56,900,'#fff9ec',685)
  print('每天放多少水？     萬 m³／天',60,210,22,500,'#c2d1d2')
  const cards=amountRows().slice(0,3)
  if(cards.length<3)cards.push(['照規線放水',week.reference,'rule'])
  cards.forEach(([name,amount,role,,pick],i)=>{
    const y=285+i*70
    const note=role==='you'?'我選的':role==='human'?'真的紀錄 · 推估':
      role==='rule'&&week.comparison?'規線試算':sample?'樣本':'真的紀錄 · AI'
    print(name,60,y,25,700,ink[role],227)
    print(guessLabel(amount,pick),309,y,43,900,ink[role],155)
    print(note,481,y-2,20,700,ink[role],152)
  })
  print(`帶入當週進水，七天後剩 ${fmt(stored)} 萬 m³ ${week.comparison?'（模擬）':'（樣本）'}`,60,496,24,700,'#fff9ec',676)
  print((week.comparison?'真人為七日平均放水量（推估）。':'示範版省略真人對照。')+week.rule_note,60,539,19,500,'#c6d7d9',697)
  print('github.com/WenyuChiou/taiwan-reservoir-worlds',60,594,19,600,'#e9f4f0')
  print('模擬展示 · 非官方水情與操作建議',775,592,20,600,'#fff',390)
  print(stage.scene?'Copernicus DEM · 高度 ×2.1 · 湖底推估':'平面示意圖 · Copernicus DEM · 湖底推估',775,558,17,600,'#fffcf5')
  return canvas
}
actions.card=()=>{
  const img=resultCard()
  detail('把這一刻帶走',`<div id="cardHolder"></div><div class="next" id="download"></div>${shareLink()}
    <p>只有你按下分享才會開啟系統選單。圖中有你的選擇，不會由網站上傳。</p>`)
  $('cardHolder').append(img)
  const panel=$('download')
  img.toBlob(blob=>{
    if(!blob){panel.textContent='無法另存圖片，請重新開啟。';return}
    const file=new File([blob],'stone-gate.png',{type:'image/png'})
    const src=URL.createObjectURL(blob)
    panel.innerHTML=`<a class="primary" download="stone-gate.png" href="${src}">存下圖片 ↓</a>`
    if(navigator.canShare?.({files:[file]})){
      const share=document.createElement('button')
      share.className='primary';share.textContent='分享圖片'
      share.onclick=async()=>{
        try{await navigator.share({files:[file]})}
        catch(error){if(error.name!=='AbortError')share.textContent='請改用存下圖片'}
      }
      panel.prepend(share)
    }
    if(!panel.isConnected||!$('modal').open)URL.revokeObjectURL(src)
    else $('modal').addEventListener('close',()=>URL.revokeObjectURL(src),{once:true})
  },'image/png')
}
