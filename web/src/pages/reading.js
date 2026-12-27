function about(){
  const ability=(name,body,route,call)=>`<li><h3>${name}</h3><p>${body}</p>
    ${pill(call+' '+arrow,route)}</li>`
  mount('about',`<div class="question bio">
    <p class="eyebrow">關於這個作品</p>
    <h1>讓 AI 做決定，<br>也讓人管得住</h1>
    <p class="subtitle">Wenyu (Eric) Chiou 是美國里海大學土木與環境工程的博士候選人，研究人和 AI 怎麼做決定，也做開源的 AI 工具。這個作品把這兩件事放進台灣的水庫。</p>
   </div>
   <div class="console">${pill('看規線怎麼管 '+arrow,'go-rules',true)}
    <button class="text" data-act="projects">背後的公開作品 ↓</button></div>`,
   `<ol class="abilities">
     ${ability('懂水庫','每一滴水都有帳：昨天的蓄水加進水，減掉放出去的。規線和農業先打折，都照公開的規則算。','go-rules','看規線怎麼管')}
     ${ability('管得住 AI','規則先寫好，AI 的決定先檢查。違規就帶著理由退回，請它重想。每一步都留下紀錄。','go-rules','看四個 AI')}
     ${ability('把資料變成畫面','真實的地形、公開的水情、算得出來的水位，放在同一座山谷裡。沒有的資料就寫沒有。','restart-flight','飛一次台灣')}
    </ol>
    <section id="projects" tabindex="-1"><h2>背後的公開作品</h2><dl>
     <dt>${link('WAGF','https://github.com/WenyuChiou/WAGF')}</dt><dd>給水資源模型用的開源框架（MIT 授權）。語言模型的決定，先對過你寫的規則，才進到模擬裡。「有把關」那個 AI 就是這個想法。它也提醒：過了規則，不代表 AI 就像真的用水人。</dd>
     <dt>${link('家庭怎麼面對淹水','https://doi.org/10.1029/2025WR042111')}</dt><dd>Yang 和 Chiou，2026 年，Water Resources Research。用語言模型模擬家庭的防災決定，再跟照固定規則寫的模型比較。</dd>
     <dt>${link('個人網站','https://wenyuchiou.github.io/')}</dt><dd>其他研究和開源工具，包含教人做 AI 代理的中文學習地圖。</dd></dl></section>
     <p class="limits">這是個人作品，沒有任何水利單位參與或背書，也不是操作建議。AI 放的水跟真人不一樣，不代表誰比較好。</p>
     ${catalog('看數字',sameWeekFacts()+footnote())}`)
  stage.set({shot:'ask0',A:world(week.start/week.capacity,0,'human',0),dry:1})
}
actions.projects=()=>{$('projects').focus({preventScroll:true});$('projects').scrollIntoView()}

// The two stock estimates represent different information sets.
function probeTable(){
  const probe=data.info.recall
  const attempted=probe?.receipt
  const known=new Map((probe?.values||[]).map(row=>[row.date,row]))
  const starts=data.history.season.filter((_,i)=>[0,42,84,126,168,196,224,252,266,280].includes(i))
  const readable=v=>Number.isFinite(v)?fmt(v,3):'沒有填數字'
  const message=sample?'離線版只演練題目格式，沒有向模型發問。':
    !attempted?'沒有提問紀錄。':!probe.values?'有發問，但沒有可用的十日回覆。':
    `只問了一題，十個日期。蓄水填了 ${probe.values.filter(v=>Number.isFinite(v.storage)).length} 天，放水填了 ${probe.values.filter(v=>Number.isFinite(v.release)).length} 天。`
  const values=starts.map(([date])=>{
    const row=data.history.strip.rows[dayNumber(date)]
    const reply=known.get(date)
    const answer=key=>sample?'樣本 · 未問':reply?readable(reply[key]):'無回答'
    return [dated(date),answer('storage'),Number.isFinite(row[3])?fmt(row[3],3):'無法重建',answer('release'),fmt(row[2],3)]
  })
  return `<p>${message} 這是唯一明說水庫與年月日的一題，沒有給答案。即使一個數字都答不出來，仍可能讀過相關資料。${link('為什麼遮掉地名仍可能被認出','https://arxiv.org/html/2504.14765v2')}</p>
    <p>數量以萬 m³ 計。比對的是日末重建量和營運日表的總出水推估。兩者都有誤差，無法判定模型當初讀過哪一份資料。</p>`+
    rows(['日期','模型說的蓄水','日末蓄水（重建）','模型說的放水','真人放水（推估）'],values)
}
function experimentTrail(){
  const info=people.items
  const ok=Object.values(info).filter(v=>Number.isFinite(v.amount)).length
  const pilot=sample?'目前八種回答與四種想法都用測試程式演練。這個頁面沒有模型成績。':
    `先問十三題，${ok} 題有可用答案。少於十題就不往下跑。三題的八種組合、當年水庫人員的決定和四種想法各問一次。`
  return `<h3>AI 什麼時候猜的？</h3><p>${pilot} 正式題目指定 Cloudflare Workers AI 上的 gpt-oss-120b。先取得回答，核對後才存成可重播的檔案。你按下去，只讀到相應的那一份。</p>
   <p>三題各有兩個選項。AI 只看到這組回答和當時的情境。你決定放多少水時，猜測已經封好。差在每天 15 萬 m³ 以內，遊戲就算它猜中。這個距離是遊戲設定。猜中也無法判斷一個人的個性。</p>
   <p>換一種想法時，改的是提示文字。四個頭都是 AI 演的，同一句話可能有很多不同解讀。它們只演這一次，不能據此推論當年的操作人員怎麼想。</p>
   <h3>哪些資訊留到揭曉？</h3><p>猜測與決策題省去地名、年份，以同一倍率改寫水量。給出月份時段、前四週的進水及降雨。猜人題可看過去的放水量。決定放水時也給當時可得的起點、計畫和前七天進水中位數，依組別決定是否告知規線。沒看到未來的雨，仍可能從訓練資料記得歷史。</p>
   <h3>誰做最後決定？</h3><p>三個放水選項只作事前試算。理由是我們請它寫的說明，不代表它真正的思考過程。「沒規則」不給規線，「當參考」可以偏離，「要遵守」在題目裡要求照做，「有把關」再加程式檢查。超過上限 2% 才退回一次，仍超過就由程式決定。額度不足也可能由程式接手。</p>
   <p>單週和大旱各自起算。下表按決定計數。兩組共用一筆請求時，若模型沒答完，兩組都標失敗，實際只問一次。${badge()}</p>`+
    rows(['情境','管法','決定','退回','程式代決','模型失敗'],[week,policy].flatMap(x=>arms.map(([key,title])=>{
      const arm=x.arms[key]
      return [x===week?'遊戲那週':'大旱',title,arm.records.length,arm.stats.rejected,
        arm.stats.code,arm.stats.failed.length]
    })))+gateCredit()+pill('讀一次完整判斷 '+arrow,'go-log')
}
function waterNotes(){
  const strip=data.history.strip,days=strip.rows.length
  const backed=strip.rows.filter(r=>Number.isFinite(r[3])).length
  return `<p>讀取 ${dateSource()} 的逐日進水、運轉水量及雨量。從 ${dated(strip.first)} 到 ${dated(strip.last)} 共 ${fmt(days,0)} 天。${fmt(backed,0)} 天可重建日末蓄水量，另有 ${fmt(days-backed,0)} 天留白。2018 年換表日期不明，年末差額占容量 6.153%，整年留白。資料含事後修訂，無法復原每份當日初報。</p>
    <p>真人放水採排洪排砂、發電和庫區直接供水的合計（推估）。它包含發電及洪水調節，不能當成全數供給家庭或農田。真人還知道天氣預報、調度命令和其他水源。只比較差多少。</p>
    <p>用水利署的 ${link('營運概況','https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7396')} 和 ${link('水庫概況','https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7395')} 核對進水與發電放水，兩項年差各不得超過 0.5%。年末落差不超過容量 5%，只在兩端可比時均分。每一段都要再和當時的水情核對。換表日期不清楚就中斷。超過滿庫照樣顯示，若超過 105% 或低於零，就不畫該段。</p>
    ${week.comparison?`<p>2020 年 9 月 1 日大旱試算從 9,413.52 萬 m³ 開始。${link('8 月 26 日中午','https://news.housefun.com.tw/news/article/372204269080.html')} 的 9,380.42 萬 m³，加上後面五個完整日的淨進水。缺半天沒補。報導的百分比和年表容量換算差約 0.06 個百分點，沒有採用。</p>
    <p>單週從 2021 年 5 月 25 日開始試算。前日 17 時的讀值在 25 日上午 7 時 44 分刊出，早於 5 月 25 日上午 10 時 15 分的出題截止時間。5 月三份週報顯示滿庫約 20,300 萬 m³，後來才取得的 20,266 只用來重建。週報上網時間未列，刊期過五個完整日才採用。${link('分段、精度與查核點','https://github.com/WenyuChiou/taiwan-reservoir-worlds/blob/main/docs/stock.md')}</p>
    <p>遊戲的固定參數取自水利署${link('2014 年分項用水','https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7396')}，除以模擬當年的天數，當作每天的計畫。這是試算假設，與水庫人員當時手上的計畫有別。後來修訂的年表無法證明當時已知多少，模擬不加每日修正量。</p>`:'<p>這份樣本使用示範起點、容量、修正量與計畫。</p>'}
    <p>逐日試算先加進水和修正，再放出可用的水，超過容量的水算溢流。燈火與河寬只作示意，無法推算誰家停水。</p>
    <p>這是逐日示範。沒有推算每小時洩洪、泥砂、下游水位或閘門能力。</p>`
}
function ruleNotes(){
  return `<p>${link('2022 年 6 月 9 日石門水庫運用要點附表','https://gazette.nat.gov.tw/EG_FileManager/eguploadpub/eg028106/ch04/type2/gov31/num11/Eg.pdf')}。取每月底三條蓄水量，中間按日數直線推算。${esc(week.rule_note)}</p>
    <p>低於下限，農業用水先按計畫的四分之三。低於嚴重下限，農業按一半。民生與工業的計畫量維持原值。這是試算的簡化方式。用 2022 年版回看大旱，當時的 ${link('規定版本','https://www.wra.gov.tw/wralaw/Law_Content.aspx?n=9302&s=11169&sms=9191')} 不同。</p>
    <p>程式對照線每七天決定一次。四組 AI 在 44 週內只排十個決定日，當天檢查規線，之後按同一個量逐日結算，直到下次決定。若模型失敗，沿用上期或第一期的計畫量，有把關仍受上限約束。失敗日與日均進水達 1,000 cms 的日子都不計入有效日比較。</p>`+curveChart()
}
function method(){
  const s=data.history.strip.rows[dayNumber('2021-05-24')]
  const end=data.history.strip.rows[dayNumber('2021-05-25')]
  const close=Number.isFinite(end[3])&&end[4]>0?percent(end[3]/end[4]):'沒有資料'
  mount('method',`<div class="question">
    <p class="eyebrow">方法與限制 <span>2021.05.25 上午</span></p>
    <h1>同一天，為什麼<br>有兩個蓄水量？</h1>
   </div>
   <div class="console lenses">
    <div class="stock-audit" aria-live="polite" id="known"></div>
    <div class="time-lens" role="group" aria-label="選擇資料時間">
     <button data-act="lens" data-lens="now">遊戲起點</button>
     <button data-act="lens" data-lens="later">事後重建</button>
    </div>
   </div>`,
   `<div class="next">${pill('AI 看到了什麼？','inspect-method',true)}${pill('看日表和來源','go-history')}</div>
   ${catalog('看數字',sameWeekFacts()+waterNotes())}
   <div id="howAI">${catalog('AI 看到了什麼？',experimentTrail())}</div>
   ${catalog('它會不會早就看過答案？',probeTable())}
   ${catalog('三條規線怎麼用？',ruleNotes())}
   <p>${link('原始碼與資料來源','https://github.com/WenyuChiou/taiwan-reservoir-worlds')}　${link('資料授權','https://github.com/WenyuChiou/taiwan-reservoir-worlds/blob/main/DATA_LICENSES.md')}</p>
   ${footnote()}`)
  function compare(later){
    const level=later?s[3]:week.start
    const cap=later?s[4]:week.capacity
    const available=Number.isFinite(level)&&cap>0
    const origin=later?'由年末逐日倒算至 5 月 24 日午夜。':
      week.comparison?'直接用前日 17 時水量，容量只估到百萬立方公尺。':'遊戲用樣本起點演練。'
    const amount=available?percent(level/cap):'沒有資料'
    const label=later?'重建':waterBadge('前日 17 時')
    $('known').innerHTML=`<div><strong>${amount}</strong> ${label}</div>
      <p>${available?'剩 '+fmt(level)+' 萬 m³，容量 '+fmt(cap)+' 萬 m³。':''}${origin}</p>
      <p>到了 5 月 25 日日末，重建值為 ${close}。</p>`
    document.querySelectorAll('[data-lens]').forEach(b=>b.setAttribute('aria-pressed',String((b.dataset.lens==='later')===later)))
    $('land').classList.toggle('unknown',!available)
    if(available)stage.set({A:{...world(level/cap,0,'human',0),reference:1},shot:'ask1',dry:1-level/cap})
  }
  actions.lens=b=>compare(b.dataset.lens==='later')
  actions['inspect-method']=()=>{
    const target=$('howAI').querySelector('details')
    target.open=true
    target.querySelector('summary').focus({preventScroll:true})
    target.scrollIntoView()
  }
  compare(false)
  charts($('below'))
}
