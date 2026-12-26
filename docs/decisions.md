# 當時已經知道多少

先執行 `python scripts/audit_history.py` 檢查年帳、來源和入選日。再用 `python scripts/baselines.py` 重現兩條程式對照與真人記錄的摘要。用 `python scripts/ai_round.py --mock --measured --work dry-run` 可把同一份觀測資料搭配假回答，從備題、檢查、存檔到四條線逐日跑完。結果全標樣本，重跑會讀取已存的回答。執行這些指令不用網路或金鑰。

## 同一天可能有兩種蓄水

1. 看歷史，可以用年末對帳，重建那一天。天與天之間是水量推算，沒有逐日量測的驗證。參閱[年表處理](annual.md)。
2. 做決定，只知道先前發生的事。遊戲從前一年公布的年底存量開始，加上截至昨天的每日進水，減去排洪排砂、發電和庫區直接供水。每日只加上當天可用的歷年平均修正量。情境開始後，放水改由各條線自己決定。

大旱從 2020 年 9 月 1 日起算，入流、雨量的第一段回顧從 8 月 4 日開始。單週另從 2021 年 5 月 25 日起算。兩者分開重建起點。同一週的玩家、四種想法、AI 猜測共用相同的起點。2022 年版規線只供假設情境使用。規線還沒有人工核對。

## 日期與條件

營運表用後來的修正版。營運數字代表當年，不保證與最早刊出的原表相同。依[經濟部水利署統計動態](https://www.wra.gov.tw/News.aspx?n=2881&sms=9052)的公開日期，隔天起可用。以有明確期初欄位、通過年審並可追溯公告的現代年表校正。2015 年期初期末不能銜接，2018 年放水與年底差額不合格，均不採用其修正量。詳見[公告日期表](../config/announcements.json)。頁次為 2026 年 12 月 26 日所見，往後可能挪動。

| 年表 | 營運公告 | 容量公告 |
|---|---|---|
| 2016 | [2017-05-01](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=18&sms=9052) | 同日 |
| 2017 | [2018-04-30](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=15&sms=9052) | 同日 |
| 2018 | [2019-04-30](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=14&sms=9052) | 同日 |
| 2019 | [2020-05-01](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=14&sms=9052) | 同日 |
| 2020 | [2021-04-30](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=14&sms=9052) | [2021-06-04 修正版](https://www.wra.gov.tw/News.aspx?PageSize=10&n=2881&page=13&sms=9052) |

- 當時可用的最近年度生活加工業為公共需求，農業另計。先按當年每月天數分配，再平均到每日。以往用水當作計畫的近似值。這裡沒有取得當時的供水計畫。2021 年 5 月 1 日才開始使用 2020 年營運表的需求數字。
- 當時已完成施測且已公布的有效容量才可用。歷年修正量還要等營運、容量兩表都公布。2021 年 6 月 5 日起才用 2020 年調查的容量和該年的修正量。校正以每一合格年的每日修正值各取一次平均。
- 營運資料中的石門編號 10201 另核對[北區水資源局報告表 2-2](https://www-ws.wra.gov.tw/001/Upload/OldFileWranb//media/382057/ed000499%E6%95%B4%E5%90%88.pdf#page=43)。設定檔內 2025 年 11 月的有效容量只表示最新一期年表，不套回歷史。
- 真人放水是依操作量推估，包含發電與洪水調節。猜水庫人員的問題只看決定日前的資料。2004 年額外一週無法證實在當時已經公布的完整年度資料，沿用相同題幹，只附前四週進水、雨量、放水和月份，沒有計畫量、容量和蓄水。所有題目都先遮去地名、日期、年份並換算水量，唯獨記憶檢查題刻意提供地名與十個日期。
- 最初 13 題只問一次。至少 10 份可用才能加入額外那一週，再接單週政策、記憶檢查和大旱。共用題幹與相同輸入要重用回答。每個失敗或被退回的決定都計入總額。額外一週優先讓出核心 34 題所需的空間。所有結果保留，沒有計算準確率。

## Reproducing the scenario

Run the three commands above from the repository root. All answers from `--mock` are test fixtures. The measured run uses the daily observations and publication chronology above. No visitor sends information to a provider. A later revision of a published year can differ from the original. Retrospective closing stocks include the year-end correction. Decision-time inputs use only preceding observations and earlier published years. The 2004 comparison has a smaller information set. Two weeks cannot establish forecasting skill.
