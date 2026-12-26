const pages={world:['開場',home],choose:['AI 猜你',choose],minds:['換一種想法',minds],
  log:['判斷紀錄',decisionLog],drought:['大旱逐日看',drought],rules:['四個 AI',four],
  history:['真人水帶',river],island:['看台灣',island],method:['方法與限制',method],about:['關於這個作品',about]}
const entries=JSON.parse($('links').textContent)
function pageTitle(key){
  const meta=entries[key]
  document.title=meta.title
  if(meta.url)document.querySelector('meta[property="og:url"]').content=meta.url
  for(const [name,value] of Object.entries({
    'og:title':meta.title,'og:description':meta.description,'og:image':meta.image,'og:image:alt':meta.alt
  }))document.querySelector(`meta[property="${name}"]`).content=value
  document.querySelector('meta[name="description"]').content=meta.description
}
const hosted=['http:','https:'].includes(location.protocol)
function shareLink(){
  return `<div class="copy-box">
    ${pill(hosted?'複製本頁連結':'複製專案連結','copy-page')}
    <span role="status">${hosted?'不含你的選擇。':'離線檔只在本機開啟。連結指向原始碼。'}</span>
  </div>`
}
actions['copy-page']=async button=>{
  const msg=button.nextElementSibling
  // Never put local file names, queries, fragments or player inputs on the clipboard.
  const url=hosted?location.origin+new URL(entries[route()].path,location.href).pathname:
    'https://github.com/WenyuChiou/taiwan-reservoir-worlds'
  try{
    await navigator.clipboard.writeText(url)
    msg.textContent='已複製連結。沒有附上你的選擇。'
  }catch{
    const box=document.createElement('input')
    box.value=url
    box.readOnly=true
    box.setAttribute('aria-label','可自行複製的連結')
    msg.replaceChildren('請手動複製連結。',box)
    box.select()
  }
}
function chapters(){
  const explain={world:'飛近石門水庫',choose:'答三題，再打開猜測',minds:'同一座山谷，四種想法',
    log:'看看哪一步會退回',rules:'只有規則不同，水位差多少',drought:'走過大旱的 308 天',
    history:'拖到當天看放水與決定',island:'找到石門和其他水庫',
    about:'讓 AI 做決定，也讓人管得住',method:'從一筆水量往回查',system:'在本機演練缺值和改版'}
  const links=Object.entries(pages).map(([key,[title]],i)=>
    `<button data-act="go-${key}" ${app.route===key?'aria-current="page"':''}>
      <i>${String(i+1).padStart(2,'0')}</i>
      <span><strong>${title}</strong><small>${esc(explain[key])}</small></span></button>`)
  detail('所有章節',`${shareLink()}<div class="chapter-menu">${links.join('')}</div>`)
}
actions.chapters=chapters
function route() {
  const key=location.hash.slice(1)||document.body.dataset.entry
  return Object.hasOwn(pages,key)||/^tour-[1-9]$/.test(key)?key:'world'
}
function navigate(key){
  if(!Object.hasOwn(pages,key)&&!/^tour-[1-9]$/.test(key))return
  if($('modal').open)$('modal').close()
  if(location.hash==='#'+key)render()
  else location.hash=key
}
function render(){
  try{showRoute()}catch{
    if($('modal').open)$('modal').close()
    fault('這一頁的紀錄不完整。')
  }
}
function showRoute(){
  if($('modal').open)$('modal').close()
  chartData.clear()
  const key=route()
  app.tour=key.startsWith('tour-')?Number(key.slice(-1)):0
  app.route=app.tour?journey[app.tour-1][0]:key
  pageTitle(key)
  if(app.tour){
    tour(app.tour)
    return
  }
  pages[app.route][1]()
}
// Fit whole links at the leading and trailing edges. The rest can still scroll.
function fitNavigation(){
  const nav=$('nav')?.querySelector('nav')
  const current=nav?.querySelector('[aria-current]')
  if(!current)return
  nav.style.width=''
  nav.lastElementChild.style.marginRight=''
  nav.scrollLeft=0
  if(nav.scrollWidth<=nav.clientWidth)return
  const origin=nav.getBoundingClientRect().left
  const items=[...nav.children].map(a=>a.getBoundingClientRect())
  const end=current.getBoundingClientRect().right
  const first=items.find(box=>box.left>=end-nav.clientWidth+4)
  const left=first?Math.max(0,Math.round(first.left-origin)-2):0
  const last=items.filter(box=>box.right-origin<=left+nav.clientWidth-2).pop()
  if(last){
    const width=Math.ceil(last.right-origin-left)+2
    if(width>0)nav.style.width=width+'px'
  }
  const tail=Math.max(0,left+nav.clientWidth-nav.scrollWidth)
  nav.lastElementChild.style.marginRight=(18+tail)+'px'
  nav.scrollLeft=left
}
window.addEventListener('resize',fitNavigation)
document.fonts?.ready.then(fitNavigation)
function mount(name,html,extra=''){
  stage.reset()
  $('land').classList.remove('unknown')
  const root=$('stage')
  root.dataset.page=name
  delete root.dataset.beat
  delete root.dataset.recordState
  root.classList.remove('compared','no-level')
  if(app.tour)root.dataset.tour=app.tour
  else delete root.dataset.tour
  $('nav').innerHTML=app.tour?storyBar(app.tour):`<button type="button" class="brand" data-act="go-world">${logo}台灣水庫平行世界</button>
    <nav aria-label="主要頁面">${Object.entries(pages).map(([key,[title]])=>`<a href="#${key}" ${key===app.route?'aria-current="page"':''}>${title}</a>`).join('')}</nav>
    <button class="chapter-btn" data-act="chapters" aria-haspopup="dialog" aria-label="所有章節"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 5H22M2 12H22M2 19H16" fill="none" stroke="currentColor" stroke-width="2"/></svg></button>
    <span class="mode">${sample?'AI 樣本 · 離線':week.rule_verified?'已封存 · 離線重播':'重播 · 規線待核對'}</span>`
  fitNavigation()
  $('content').innerHTML=html+`<aside class="terrain-note"><span class="flatText">3D 轉平面示意圖 · Copernicus DEM · ${name==='island'?'位置約略':'湖底推估'}</span><span class="solidText">Copernicus DEM · ${name==='island'?'高度 ×5 · 位置約略':name==='home'?'<span class="heights">台灣×5 · 石門×2.1</span> · 湖底推估 · 細線為滿庫':'高度 ×2.1 · 湖底推估 · 燈火示意'}</span></aside>`
  $('below').innerHTML=extra+(app.tour?'<p class="stair">'+pill(app.tour===9?'開始遊戲 '+arrow:'故事下一步 '+arrow,'turn-next',true)+'</p>':'')
  $('caveat').textContent='用過去的資料重播，AI 可能已看過部分答案。這個例子無法證明 AI 能預測真人。'
  window.scrollTo(0,0)
  $('content').focus({preventScroll:true})
}
function fault(reason='資料不完整。'){
  window.removeEventListener('hashchange',render)
  document.querySelector('.skip').hidden=true
  stage?.suspend()
  $('app').innerHTML=`<section role="alert" class="fault"><h1>讀不到這份重播。</h1><p>${esc(reason)}暫時不能顯示水量。</p><button class="primary" data-act="retry">再試一次</button></section>`
}
actions.retry=()=>location.reload()
document.addEventListener('click',event=>{
  const target=event.target.closest('[data-act]')
  if(!target){
    if(app.route==='world'&&event.target.closest('#land'))stage.finish()
    return
  }
  const id=target.dataset.act
  if(id.startsWith('go-'))navigate(id.slice(3))
  else if(Object.hasOwn(actions,id)) actions[id](target)
})
document.querySelector('.skip').addEventListener('click',e=>{e.preventDefault();$('content').focus()})
function start(){
  let terrain
  try{
    const reason=replayProblem()
    if(reason)return fault(reason)
  }catch{return fault()}
  try{terrain=loadLandscape()}catch{return fault('地形檔案無法讀取。')}
  if(sample&&typeof offerChecks==='function')offerChecks(pages)
  stage=new Landscape(terrain)
  window.addEventListener('hashchange',render)
  render()
  $('startup')?.remove()
}
start()
