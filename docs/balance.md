# 水量與規線 · Water balance

這裡的放水量是模擬情境。沒有水利單位參與或背書。**規線還沒有人工核對。**

每天從期初蓄水加上進水及修正量開始。可用量最低為零。先滿足當日要求，再把超過有效容量的餘水列為溢流。供水不足、超出容量與修正後為負的量，各自記帳。所有水量的單位為萬立方公尺。流量 1 m³/s 持續一天是 8.64 萬立方公尺。

## 資料和解讀

[石門逐日資料](history.md) 有實測入流，但沒有完整年度的期初、期末蓄水、有效容量和計畫用水量。運轉表三欄的和仍需獨立核對。未核對完，不把這些數字顯示成實際操作。逐日蓄水若有足夠資料，會用官方進出水重建。沒有當年年底錨點就標示未公布。無法核對的誤差留空。

事後重建可把當年年底差額平均分給全年。超過容量 5%、重播不能閉合或發生截斷的年份不列入校正。做決定只能用已公布、當日以前且早於本年的可靠年份平均。四週回顧截止於決定前一天。

[水利署修正沿革](https://www.wra.gov.tw/wralaw/Law_Content.aspx?n=9302&s=11169&sms=9191) 記載 2018 年修正附表。較早的水位資料缺少可靠的水位庫容換算，不用現行表回填歷史。比較情境固定採 2022 年石門規線。每個月底之間依實際日數線性內插。低於下限時農業供水上限調為 75%，低於嚴重下限時調為 50%，公共用水含工業用水，不另固定打折。高於上限時，規線對照組把多出的量分七天放完。這是本作的比較方式，沒有模擬逐時防洪或下游設備。

曾文與烏山頭的測試採每旬初內插，曾文單庫看上限，兩庫合計看下限及嚴重下限。56 m³/s 換算為每日 483.84 萬立方公尺，案例以四捨五入的 484 為上限。用同日引水差額推算下游進水，假設取水口關閉時不轉水。這些是測試條件。

## Reproduce

Run `python scripts/baselines.py` for two 308-day examples using the observed inflows and clearly marked illustrative initial storage, capacities, demand and adjustment. Each baseline selects a seven-day action, then advances daily. These are scenarios, not reconstructed operating records. The balance engine is independent of the reservoir assumptions. Missing operator errors are represented by null. Run `python -m unittest tests.test_water` for closure, chronology, coupled flows, curve anchors and date boundaries.
