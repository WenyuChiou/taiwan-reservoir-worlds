// Local exercises. This module is omitted from releases and genuine previews.
function offerChecks(pages){
  if(location.protocol==='file:'||['localhost','127.0.0.1','[::1]'].includes(location.hostname)){
    pages.system=['本機系統',systemView]
  }
}
const scenarios=[
  ['new','第一週',{}],
  ['no-input','缺資料',{status:'no_input',missing:'每日進水量'}],
  ['locked','待揭曉',{status:'locked',asOf:'2021-05-27',age:1}],
  ['late','晚到',{status:'locked',asOf:'2021-05-25',age:6}],
  ['corrected','更正',{status:'settled',weeks:1,original:[50,60,65,75,90,90,60],updated:[50,60,65,75,90,90,95]}],
  ['few','週數不足',{status:'settled',weeks:12}],
  ['refused','拒答',{status:'model_failed',failure:'refused'}],
  ['format','格式錯誤',{status:'model_failed',failure:'invalid format'}],
  ['timeout','逾時',{status:'model_failed',failure:'timeout'}],
  ['budget','額度用完',{stopped:'2021-05-25'}],
  ['override','程式代決',{status:'locked',rule_check:{decided_by:'code'}}],
  ['broken','大旱中斷',{stopped:'2021-05-25',last:'2021-05-24'}],
  ['storm','颱風期間',{status:'locked',warning:true}],
  ['filter','沒有結果',{filterEmpty:true}]
]
function caseView(c){
  const locked='已鎖定，下星期二揭曉'
  if(c.status==='no_input')return ['缺少石門的'+c.missing,'沒有決定，也不補問。','absent']
  if(c.filterEmpty)return ['找不到符合的紀錄','請換個條件，或回到全部紀錄。','absent']
  if(c.stopped){
    return c.last?['AI 跑到這裡',`${dated(c.stopped)} 起沒有下一筆決定，水面停在 ${dated(c.last)}。不拿別的答案補。`,'paused']:
      ['發問額度已用完',`${dated(c.stopped)} 起沒有新決定。已保存的內容仍可查看。`,'absent']
  }
  if(c.status==='model_failed')return [failureReason(c),decisionStatus(c).slice(failureReason(c).length+1),'failed']
  if(c.status==='locked'){
    if(c.rule_check)return ['程式代為決定',decisionStatus(c)+'有把關的情境仍要守上限。','program']
    if(c.warning)return ['颱風警報期間，這個決定沒有更新','沿用鎖定的放水決定。這裡沒有逐時的調度。','locked']
    if(c.age>5)return ['資料停在 '+dated(c.asOf),'已超過 5 天，暫停新決定。原決定已鎖定，資料到齊再結算。','locked']
    return [locked,'七天都齊了才能比較。最新日表到 '+dated(c.asOf)+'。','locked']
  }
  if(c.status==='settled'){
    const note=c.weeks<13?'週數還太少。':''
    if(c.updated)return ['日表後來有更正','第一次結算留在原位。可切換到最新版重算。'+note,'corrected']
    return [note,`已揭曉 ${c.weeks} 週，等到 13 週再看整季。`,'settled']
  }
  return ['第一週還沒有資料','沒有已揭曉的決定。','absent']
}
function systemView(){
  mount('system',`<div class="question">
    <p class="eyebrow">系統 <span>本機測試 · 以下全為樣本</span></p>
    <h1>少一天，<br>還能揭曉嗎？</h1>
  </div>
  <div class="console exercise">
    <div class="exercise-body" id="caseBody" role="status"></div>
    <div class="case-control">
      <label for="case">試一種狀況</label>
      <select id="case">${scenarios.map(([id,title])=>`<option value="${id}">${title}</option>`).join('')}</select>
      <button class="text" data-act="another">下一種 →</button>
    </div>
  </div>`,`<p>這些是本機演練。頁面不會送出問題，也沒有在接收水情。切換狀況不會更動判斷紀錄。</p>
     ${catalog('看數字','<p>六天沒有更新就停止出題。七天到齊才能結算。一季至少十三週。顯示的量都只是樣本。</p><div id="caseRows"></div>')}
     ${pill('去看判斷紀錄 '+arrow,'go-log')}`)
  const select=$('case')
  const paint=()=>{
    const [,title,c]=scenarios[select.selectedIndex]
    const [name,note,kind]=caseView(c)
    const target=$('caseBody')
    target.dataset.state=kind
    const failed=kind==='failed',missing=kind==='absent'
    const path=c.filterEmpty?['篩選','沒有結果']:missing?['缺資料','沒有結果']:failed?['讀資料','沒有回答']:['讀資料',kind==='program'?'程式接手':'鎖定']
    const active=['locked','program','paused'].includes(kind)
    const answer=missing||failed||active?'？':kind==='corrected'?'已更正':'已揭曉'
    target.innerHTML=`<p class="case-path"><span>${path[0]}</span><span>${path[1]}</span><span>真人　${answer}</span></p>
      <h2>${esc(name)}</h2><p>${esc(note)}</p>
      ${active||c.updated?'設定每天放 80 萬 m³（樣本）。':''}
      ${c.updated?'<div class="version-view"><button data-act="toggle-version">看更正版</button><output id="versionOutput"></output></div>':''}`
    $('caseRows').innerHTML=c.updated?rows(['第幾天','原版 · 萬 m³（樣本）','更正版 · 萬 m³（樣本）'],
      c.original.map((x,i)=>[i+1,x,c.updated[i]])):`<p>${esc(title)} · ${esc(note)}</p>`
    if(c.updated){
      const b=target.querySelector('button')
      const use=latest=>{
        b.textContent=latest?'回首次結算':'看更正版'
        const releases=latest?c.updated:c.original
        const mean=releases.reduce((a,v)=>a+v,0)/releases.length
        $('versionOutput').textContent=(latest?'最新重算':'首次結算')+'，七日平均 '+fmt(mean)+' 萬 m³（樣本）'+
          '，比試放少 '+fmt(80-mean)+' 萬 m³。'
      }
      let latest=false
      actions['toggle-version']=()=>use(latest=!latest)
      use(false)
    }
    stage.set({A:world(week.start/week.capacity,active||c.updated?80:0,'rule',0),shot:'gate',dry:.7})
  }
  select.onchange=paint
  actions.another=()=>{select.selectedIndex=(select.selectedIndex+1)%scenarios.length;paint()}
  paint()
}
