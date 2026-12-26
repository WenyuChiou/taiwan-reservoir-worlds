# 水量與規線 · Water balance

這裡的放水量是模擬情境。沒有水利單位參與或背書。**規線還沒有人工核對。**

每天從期初蓄水加上進水及修正量開始。可用量最低為零。先滿足當日要求，再把超過有效容量的餘水列為溢流。供水不足、超出容量與修正後為負的量，各自記帳。所有水量的單位為萬立方公尺。流量 1 m³/s 持續一天是 8.64 萬立方公尺。

## 資料和解讀

[石門逐日資料](history.md) 提供進水、運轉和雨量。放水以排洪排砂、發電和庫區直接供水三項合計，包含非供水用途。[核對年帳和獨立水情](stock.md)後，只在已確認換算基準的時段重建蓄水。缺口不插值，日表仍可查。

事後重建只有在兩端可比時才平均分攤差額。2021 與 2022 年切換容量的日期無法確定，相關日子保留空白。模擬只用當天可得的資料，額外日修正量設為零。[四週回顧](decisions.md)截止於決定前一天。

[水利署修正沿革](https://www.wra.gov.tw/wralaw/Law_Content.aspx?n=9302&s=11169&sms=9191) 記載 2018 年修正附表。較早的水位資料缺少可靠的水位庫容換算，不用現行表回填歷史。比較情境固定採 2022 年石門規線。每個月底之間依實際日數線性內插。低於下限時農業供水上限調為 75%，低於嚴重下限時調為 50%，公共用水含工業用水，不另固定打折。高於上限時，規線對照組把多出的量分七天放完。這是本作的比較方式，沒有模擬逐時防洪或下游設備。

曾文與烏山頭的測試採每旬初內插，曾文單庫看上限，兩庫合計看下限及嚴重下限。56 m³/s 換算為每日 483.84 萬立方公尺，案例以四捨五入的 484 為上限。用同日引水差額推算下游進水，假設取水口關閉時不轉水。這些是測試條件。

## Reproduce

Run `python scripts/baselines.py` for two 308-day scenarios and the available operator record. Each baseline selects a seven-day action, then advances daily. The model uses dated observed inflow, a historical demand proxy, estimated starting storage and no fitted adjustment. Pass `--example` for fully illustrative settings. Run `python -m unittest tests.test_water tests.test_published` for closure, chronology, coupled flows, curve anchors and date boundaries.
