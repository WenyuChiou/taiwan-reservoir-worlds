const pages={choose:['AI 猜你',choose],minds:['換一種想法',minds]}
function route() {
  const key=location.hash.slice(1)
  return Object.hasOwn(pages,key)?key:'choose'
}
function navigate(key){
  if(!Object.hasOwn(pages,key))return
  if($('modal').open)$('modal').close()
  if(location.hash==='#'+key)render()
  else location.hash=key
}
function render(){
  app.route=route()
  document.title=pages[app.route][0]+'｜台灣水庫平行世界'
  pages[app.route][1]()
}
function mount(name,html,extra=''){
  stage.reset()
  const root=$('stage')
  root.dataset.page=name
  delete root.dataset.beat
  root.classList.remove('compared')
  $('nav').innerHTML=`<button type="button" class="brand" data-act="go-choose">${logo}台灣水庫平行世界</button>
    <nav aria-label="主要頁面">${Object.entries(pages).map(([key,[title]])=>`<a href="#${key}" ${key===app.route?'aria-current="page"':''}>${title}</a>`).join('')}</nav>
    <span class="mode">${sample?'樣本體驗 · 無即時 AI':'已封存 · 離線重播'}</span>`
  $('content').innerHTML=html+`<aside class="terrain-note"><span class="flatText">平面示意圖 · 湖形與燈火為示意</span><span class="solidText">Copernicus DEM · 高度 ×2.1 · 湖底推估 · 燈火示意</span></aside>`
  $('below').innerHTML=extra
  $('caveat').textContent='用過去的資料重播，AI 可能已看過部分答案。這個例子無法證明 AI 能預測真人。'
  window.scrollTo(0,0)
  $('content').focus({preventScroll:true})
}
function fault(){
  $('app').innerHTML='<section class="fault"><h1>讀不到這份重播。</h1><p>資料不完整，暫時不能顯示水量。</p><button class="primary" data-act="retry">再試一次</button></section>'
}
actions.retry=()=>location.reload()
document.addEventListener('click',event=>{
  const target=event.target.closest('[data-act]')
  if(!target)return
  const id=target.dataset.act
  if(id.startsWith('go-'))navigate(id.slice(3))
  else if(Object.hasOwn(actions,id)) actions[id](target)
})
document.querySelector('.skip').addEventListener('click',e=>{e.preventDefault();$('content').focus()})
function start(){
  try{
    data=JSON.parse($('replay').textContent)
    ;({week,people,policy}=data)
    if(people.track!=='check'||week.track!=='policy'||policy.track!=='policy'||
       data.info.track!=='index'||data.reservoirs.track!=='index')return fault()
    sample=data.info.sample
  }catch{return fault()}
  stage=new Landscape(JSON.parse($('terrain').textContent))
  window.addEventListener('hashchange',render)
  render()
}
start()
