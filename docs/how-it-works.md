# 一個猜測怎麼進入水庫

[English summary](#english-summary) · [回到遊戲說明](../README.md)

假設你選每天放 159 萬立方公尺。畫面裡的水滴早在你拉動滑桿之前就封住了。它憑什麼能猜你？

## 水滴裡有什麼

三題各有兩個選項，共有八條路。程式事先為每條路備一個問題，內容只有那組回答和同一天的水情。瀏覽器一次拿到整組紀錄，等你作答才選出一筆。拉動滑桿只改變試算，無法改寫猜測。「只改一題」把你帶到另一條路，保留你剛才選的 159。

目前的下載版由[離線測試程式](../pipeline/llm/example.py)給出示例，畫面會標「樣本」。例如這次遊戲取到 151，差 8。遊戲把每天相差 15 萬立方公尺以內稱為猜中。若沒有有效回答就顯示缺答。這個門檻是[遊戲設定](../config/guess_you.json)，無法衡量模型了解一個人的程度。

同樣的水情還可以換上[四個角色](../minds/)。只有角色描述改變，水量和可用資料相同。兩個角色選一樣多也照實保留。角色的理由用來解釋這次選擇，無從得知歷史人物當時的想法。

## 先決定，才看見下一場雨

| 這時能看什麼 | 這時還不知道什麼 |
|---|---|
| 2021 年 5 月 25 日上午，採前一天 17 時的蓄水讀值。有效容量是當時可取得的估計。前四週的進水與雨量按週整理，猜人題也附過去放水。 | 接下來七日的雨量、進水和人員操作結果。 |
| 決策題用前七日的進水中位數當作情境預期。計畫量是把 2014 年分項用水按當年日數平分的假設。 | 水庫人員真正收到的供水計畫、調度命令、預報與其他水源。 |

為降低直接認出事件的機會，猜測和決策題會省略地名、完整日期和年份，按同一倍率改寫水量。這不能排除模型在訓練時看過歷史。記憶檢查刻意反過來，把地點與十個日期放在同一題，另行顯示。它也無法證明訓練集有哪些資料。

先看「七天沒有進水」這個假設，再用那週真正的進水逐日重算。結果圖的七日結算採後者。降雨是流域的觀測量，不能把毫米直接當成入庫的水再加一次。

## 水怎麼算

[水量程式](../pipeline/balance.py)用同一種體積單位計算每一天。網站的一格是 1 萬立方公尺。

1. 期初蓄水加進水，加上有依據的修正。大旱決策試算把修正設為零。
2. 放出的水不能比可用的多。不足的部分另外記下。
3. 餘量超過有效容量才算溢流。剩下的水就是明天的期初蓄水。

以[虛構水庫](add-a-reservoir.md)為例，有 23 格水，當天進 114 格、指定放 7 格，還有 130 格。容量只有 120 格，所以另外溢出 10 格。即使今天指定放水 7 格，全天流出總量也是 17 格。

**回顧歷史**用年表與逐日水量分段重建，另以當時公開的讀值核對。規則不通過的期間只留進出水，蓄水留白。[年表](annual.md)和[核對表](stock.md)列出差異與容許範圍。真人放水採營運表多個出水項目的合計推估，含發電與洪水調節。燈火和河寬無法表示哪些家庭真的停水。

**選擇比較週**先在指定月份找出期初存量最低的星期一，相同時取最早，最初的 2021 年 5 月 25 日固定保留。[入選紀錄](../data/annual/weeks.json)列出 2015 年 3 月 23 日。該週只提供前四週的進水、雨量、放水與月份時段。只選上述兩週。只看各次差距，不報命中率。

## 有人退回決定時

同一場大旱從 2020 年 9 月 1 日走到 2021 年 7 月 5 日，共 308 天。四條線用相同的外部進水。各線只在十個決定日更新放水量，接下來每日結算到下一次決定。另有每七天更新的程式規線對照。各線走過的水量不同，下次看到的蓄水也可能不同。

| 標示 | 決定日怎麼處理 |
|---|---|
| 沒規則 | 題幹沒有規線。 |
| 當參考 | 看得到規線，自行衡量。 |
| 要遵守 | 要求遵守，由程式在事後記錄結果。 |
| 有把關 | 先用與「要遵守」相同的問法。[檢查程式](../starter/drought.py)會在放水量高於當期上限的 102% 時退回答案。修正一次後仍超標，改由程式套用上限。 |

兩條線的題目完全相同就共用回答。低於下限時農業用水按計畫的四分之三，低於嚴重下限按一半，公共用水計畫維持原值。這是以 2022 年版規線做的回顧試算。規線還沒有人工核對。[計畫量、時點與版本](decisions.md)有完整說明。

要求修正時，題目會加入具體回饋。傳輸失敗不重送。沒有可用決定時，沿用前期的放水量，第一期則用計畫量，有把關仍受上限約束。整批額度耗盡時，有把關的一線由程式接手，其餘線標出停止日期。[判斷紀錄](../schemas/decision_record.schema.json)區分模型選擇、失敗、退回、程式接手和已鎖定的數字。畫面逐行出現的是已保存的紀錄。

## English summary

All eight possible answer combinations travel with the page. A choice
selects a saved entry. The slider changes the simulation only. This download
uses labelled offline fixtures. A match within 15 daily units is a game
convention. The four roles are fictional, and tied results stay tied.

A unit is 10,000 m³. Available water limits releases. Excess above capacity
spills. The initial comparison assumes zero inflow. The seven-day replay
then uses the actual inflow. The historical chart covers 1 January 2015 through 26 December 2026. It reconstructs storage in
separate intervals and leaves unsupported intervals blank. The operators’
releases are estimated from several recorded outflows, including power
generation and flood operations. The drought starts from a separate dated
estimate, uses a 2014 demand proxy and applies no fitted end-of-year correction.

Across 308 days the four paths make ten decisions each. Three instructions
omit the rule, offer it as advice or require compliance. The fourth path
checks the mandatory answer, allows a correction and applies a coded limit
if the answer still exceeds the ceiling by more than 2%. The 2022 rule is
applied retrospectively and awaits manual verification. Inspect [the saved
calendar](decisions.md), [inputs](../data/PROVENANCE.csv) and [balance
checks](balance.md) before drawing conclusions.
