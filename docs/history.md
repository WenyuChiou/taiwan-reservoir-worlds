# 石門水庫逐日資料

[經濟部水利署北區水資源分署的營運統計](https://web.wra.gov.tw/shihmen/cl.aspx?n=7471)提供入流量、運轉水量及降雨量。這份快照從 2001 年 1 月 1 日到 2026 年 12 月 25 日。CSV 用 UTF-8 及 LF，空欄是缺資料，0 是來源明列的零。沒有插值。

## 如何讀取

每天一列的檔名以 `-daily.csv` 結尾。每月一列的 `-monthly.csv` 保留各表公布的合計。年度尚未結束，2026 年 12 月只能當成部分月份。日期使用台灣當地日曆。單位 `_kt` 是千噸，水量除以十後換算為萬立方公尺，`rain_mm` 是毫米。

| 欄位 | 官網欄名 | 讀取方式 |
|---|---|---|
| inflow_kt | 入流量 | 入流量 ODS 的每日值，模擬用這一欄 |
| ops_inflow_kt | 水庫入流量 | 運轉水量 ODS 的獨立欄位，保留差異 |
| flood_sediment_kt | 排洪排砂 | 運轉水量 |
| power_kt | 發電 | 石門機組 |
| direct_kt | 庫區直接供水 | 運轉水量 |
| afterbay_kt | 後池供水 | 下游配水，不再加回上游 |
| downstream_kt | 後池下游配水 | 運轉水量 |
| allocated_kt | 標的總配水 | 已配水量，不能當成事前計畫 |
| rain_mm | 石門水庫日降雨量 | 各年網頁日表。當次雨量 ODS 所有日格都是空白 |

2004 到 2024 每個閏年 2 月 29 日的降雨量缺值。這六天網頁入流量也空白，但入流量 ODS 有數字。2026 年 5 月 20 日、6 月 25 日、7 月 11 日的入流量缺值。運轉表的零值保留在自己的欄位。加總已報告的每日入流與入流量月表相符，無法由此判定缺日為零。運轉表的數字可能與入流量表或自行加總不同。例如 2021 年入流量月表加總 1,365,904 千噸，運轉月表的入流量加總 1,365,898 千噸，運轉日表合計 1,365,927 千噸。官網運轉頁的全年標題另列 1,365,899 千噸。保留日表與月表的欄位，不強制對平。2024 年 2 月降雨月表為 48 毫米，已報日值合計 47 毫米，沒有用差額回填閏日。

推估放水含發電與洪水調節。逐日表沒有蓄水量，須另查[年表](annual.md)才能回推。無法逐年對帳時，保留流量、雨量，蓄水留白。

## 重現檢查

下載程式碼後直接執行 `python -m unittest tests.test_history`，不需連網。測試核對逐日索引、缺值、23 個可比較月份與手抄的 11 日入流量，以及每份檔案雜湊。

若有原始檔，另用 `python scripts/import_history.py 原始資料夾 --output 新目錄` 重新整理。本程式只讀本機檔案。可從上述營運統計逐年選擇全年檢視，儲存該頁 HTML 及該頁提供的 ODS。依序命名為 `2021-inflow.ods`、`2021-outflow.ods`、`2021-rain.ods` 和同名的 HTML，其他年份同理。每檔旁邊加上 `.meta`，以 JSON 記錄原網址 `url`、UTC 取得時間 `when`、HTTP `status` 和原檔雜湊 `sha256`。不要上傳帶有表單狀態的原始網頁。網站若更正過資料，重抓未必能得到相同雜湊。

### 缺水與颱洪

[石門事件](../data/context/shimen-events.json) 彙整 12 件抗旱措施與 4 場颱洪。每筆都有原始連結。只列事實與自行整理的敘述。公告、實施、暫停和解除依來源分列。僅知月份的會議保留到月，不能從圖上讀出確切日。新聞來源未授權本文或影像再利用，這裡沒有附上它們。

日放水是三個運轉欄位合計的推估，包含發電和洪水調節。月與週顯示期間加總，蓄水用當期最後一日重建量。任一日缺那個欄位就不算該欄合計。颱洪最大流量的單位是 m³/s，是整場事件中的瞬時峰值。入流與放流的峰值不一定同時出現。

事件的來源列以 fact 開頭，日期是網頁查閱日。沒有下載或散布新聞檔，source_sha256 僅校驗連結識別，內容為 [事件日期,來源標籤,網址] 的無空白 UTF-8 JSON。sha256 核對整理後的整份事件檔，last_day 和 missing_days 不適用。下列說明適用於逐日及逐月資料。

[PROVENANCE.csv](../data/PROVENANCE.csv) 每個輸出分列六筆來源。input 是實際用的來源，audit 是獨立核對或空白匯出的紀錄。sha256 針對輸出，source_sha256 針對下載檔。rows 為輸出列數，missing_days 記錄該來源涵蓋的缺日，last_day 記錄截止日。授權及署名見 [DATA_LICENSES.md](../DATA_LICENSES.md)。

## English

These UTF-8 tables retain both independently published inflow columns and source monthly totals. A blank is missing. No gap is imputed. Volumes are thousands of cubic metres, rainfall is millimetres. From 1 January 2001 through 25 December 2026. The published observations alone do not establish total releases, daily storage, or planned demand. Run `python -m unittest tests.test_history` offline to verify the snapshot. Source files and derived tables have separate SHA-256 columns in the provenance manifest.

## 哪幾週能拿來對照真人

`python scripts/audit_history.py --output audit-result` 逐年核對[年帳](annual.md)，將 26 期報告、選週輸入的雜湊、選週結果及 `effective.json` 的逐點核對和區間存到新目錄。單純驗算可略去輸出參數。重算的來源與日期必須和 [weeks.json](../data/annual/weeks.json) 相同。選週通過之後，還要逐項檢查事前可得的輸入。

先訂出各年的月份範圍，再找出星期一日初重建蓄水量最少的一週。比較時保留完整精度，同量選較早的星期一。2021 年沿用遊戲指定的星期二。各週的起始日都在出題前固定。

| 年份 | 起始日 | 判斷依據 |
| --- | --- | --- |
| 2002 | 未選週 | [86 天的上下界](stock.md)無法確定 3 至 7 月每個星期一的日初水量。 |
| 2004 | 未選週 | 1 月至 6 月找不到日期可確認的有效蓄水起點。 |
| 2015 | 2015-03-23 | [可核對的重建區間](stock.md)從 1 月 28 日開始。2 月至 6 月共 22 個星期一，當中 3 月 23 日的日初蓄水量最低，為 3,959.8 萬立方公尺。 |
| 2021 | 2021-05-25 | 與玩家接班的那週一致，對照 5 月 25 至 31 日的平均放水量。 |

選週時可以回顧年末資料來重建蓄水。提供給模型的[題目](decisions.md)只使用決定前可取得的資料。入選日期不能證明模型已經回答。選週檔的 `input_hash` 對應每年日表、兩張整理年表、獨立查核點和來源雜湊，可對照輸出目錄的 `inputs.json`。`python -m pipeline.simulate.effective` 另列出以日期限制的早期上下界和補充查核，不改選週輸入。
