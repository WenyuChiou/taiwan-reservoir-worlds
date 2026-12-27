# 當時已經知道多少

先執行 `python scripts/audit_history.py` 檢查年帳、來源和入選日。再用 `python scripts/baselines.py` 重現兩條程式對照與真人記錄的摘要。用 `python scripts/ai_round.py --mock --measured --work dry-run` 可把同一份觀測資料搭配假回答，從備題、檢查、存檔到四條線逐日跑完。結果全標樣本，重跑會讀取已存的回答。執行這些指令不用網路或金鑰。

## 同一天可能有兩種蓄水

1. 看歷史，採年表與分段水量重建，另用同期公開水情核對。不能當成每天都有量到。參閱[分段和查核](stock.md)。
2. 做決定，以臺灣時間上午 10 時 15 分為界。採用在這之前刊出的讀值，不用年末數字倒推。大旱從 8 月 26 日中午加五個完整日的進出水，單週用 5 月 24 日 17 時的紀錄。情境開始後，每條線各自決定放水。

大旱從 2020 年 9 月 1 日起算，入流、雨量的第一段回顧從 8 月 4 日開始。單週另從 2021 年 5 月 25 日起算。兩者各有起點。同一週的玩家、四種想法、AI 猜測共用相同的起點。2022 年版規線只供假設情境使用。規線還沒有人工核對。

## 日期與條件

回顧用後來的修正版。以下是[水利署統計動態](https://www.wra.gov.tw/News.aspx?n=2881&sms=9052)的公告日期，無法單獨證明修訂後的每個數字當初都能取得。出題另外核實版次，詳見[公告日期與來源](../config/announcements.json)。頁次依 2026 年 12 月 26 日所見，往後可能挪動。

| 年表 | 營運公告 | 容量公告 |
|---|---|---|
| 2016 | [2017-05-01](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=18&sms=9052) | 同日 |
| 2017 | [2018-04-30](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=15&sms=9052) | 同日 |
| 2018 | [2019-04-30](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=14&sms=9052) | 同日 |
| 2019 | [2020-05-01](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=14&sms=9052) | 同日 |
| 2020 | [2021-04-30](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=14&sms=9052) | [2021-06-04 修正版](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=13&sms=9052) |

- 用[2014 年分項用水](../data/annual/demand.csv)除以模擬年度天數，生活加工業為公共需求，農業另計。未取得實際供水計畫。找不到同時符合重建條件、並有當時版次可核對的修正量，情境設為零。
- 大旱最初用 2018 年表的有效容量，2021 年 5 月依已出刊五個完整日的週報支持的精度更新。5 月 11 日換為 20,000，25 日換為 20,300。後期回顧的 20,266 不進題目。
- 營運資料中的石門編號 10201 另核對[北區水資源局報告表 2-2](https://www-ws.wra.gov.tw/001/Upload/OldFileWranb//media/382057/ed000499%E6%95%B4%E5%90%88.pdf#page=43)。設定檔內 2025 年 11 月的有效容量只表示最新一期年表，不套回歷史。
- 真人放水是依操作量推估，包含發電與洪水調節。猜水庫人員的問題只看決定日前的資料。[只選兩週](../data/annual/weeks.json)。2021 年 5 月 25 日已在首批，2015 年 3 月 23 日是唯一追加的一週。首關通過且額度足夠時，沿用相同題幹，只附前四週進水、雨量、放水和月份，沒有計畫量、容量和蓄水。所有題目都先遮去地名、日期、年份並換算水量，唯獨記憶檢查題刻意提供地名與十個日期。
- 最初 13 題只問一次。至少 10 份可用才能加入額外那一週，再接單週政策、記憶檢查和大旱。共用題幹與相同輸入要重用回答。每個失敗或被退回的決定都計入總額。額外一週優先讓出核心 34 題所需的空間。所有結果保留，沒有計算準確率。

## Reproducing the scenario

Run the three commands above from the repository root. All answers from `--mock` are test fixtures. The measured run uses the daily observations and publication chronology above. No visitor sends information to a provider. A later revision of a published year can differ from the original. Historical stocks are reconstructed in separate intervals. Only comparable endpoints support a distributed residual. Decision scenarios use dated prior readings, approximate operating capacities, a fixed 2014 demand proxy and zero fitted correction. The optional 2015 comparison uses a smaller information set. A handful of weeks cannot establish forecasting skill.
