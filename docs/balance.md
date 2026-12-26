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

## Two short consistency checks

[Daily test cases](../data/checks/daily-pairs.csv) use same-date reports from the
[Southern Region Water Resources Branch](https://www.wra.gov.tw/wrasb/wm.aspx?n=31525&sms=500).
Enter a report date in the form, for example `110/05/25`. Tsengwen totals end
at 00:00 local time. Wushantou totals end at 07:00. All volumes are in 10,000 m³.
The two reporting intervals overlap for 17 hours. These checks cannot establish
travel time, causality, or how a different decision would change the transfer.

Reproduce with `python -m unittest tests.test_linked_reports -v`.
The two series cover 1–14 September 2020 and 25 May–7 June 2021, each with
one opening observation. For all 28 days, substituting the reported upstream
release as both arguments of the transfer calculation reproduces the downstream
inflow to within 1e-9. That identity tests the implementation. It cannot validate
the assumed transfer capacity or the closure threshold.

The final Wushantou column has a sign. We kept it as printed. In the first
seven days of each series, deducting it directly from Wushantou inflow and
then subtracting Wushantou release missed the reported stock by more than one
unit on 11 of 14 days. For example, on 28 May 2021 the two flows alone differ
by 60, the measured increase. Deducting the last column of −37.9 again
would add an extra 37.9.

A different relationship emerged in those first weeks. Add Tsengwen release
to the previous Wushantou storage, then subtract Wushantou release and the
signed final column. We fixed this check before looking up the next two weeks.
On those 14 further days, the largest absolute gap was 0.1 for one day and
0.3 for a seven-day cumulative replay. Both fit the tolerance of one unit for
the two whole-number storage readings. This is an accounting check only.
The last column is not used to predict inflow. Neither series enters the game.

Each `daily-pair/` entry in [the source register](../data/PROVENANCE.csv)
identifies the report date. The source digest covers the seven displayed fields
in CSV order as compact UTF-8 JSON strings in an array, including the ISO report
date. It excludes page layout, unrelated rows and form state. The file digest
covers the complete derived CSV.
