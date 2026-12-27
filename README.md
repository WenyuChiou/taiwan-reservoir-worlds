# 台灣水庫平行世界

[English](README.en.md) · [下載整個專案](https://github.com/WenyuChiou/taiwan-reservoir-worlds/archive/refs/heads/main.zip) · [只存遊戲](https://github.com/WenyuChiou/taiwan-reservoir-worlds/raw/refs/heads/main/web/play.html)

![石門水庫乾旱時露出的湖岸。離線版開場，AI 為樣本。](docs/images/shimen.png)

**石門只剩 8.9%。換你開閘，AI 猜得到你會放多少水嗎？**

**製作中 · AI 為離線樣本**　解壓後用瀏覽器打開 `web/play.html`，或從上方連結另存 `play.html` 再開啟。繁體中文，免安裝、免登入。網站尚未上線。

## 先選，再揭曉

1. **讓 AI 猜我**　答三題，拉滑桿。你一決定，水滴就打開。
2. **改一題**　放水量不動。只改一個回答，AI 會改口嗎？
3. **換一種想法**　點兩顆頭，看兩邊差幾天用水。回到結果就能存圖。

看完七天，按「試放 400」。試著拉滑桿，比較沒進水和當週進水的差別。

| 封存猜測 | 只改一題 | 換一種想法 |
|---|---|---|
| ![每天選放 159 萬立方公尺，樣本猜測還沒揭曉](docs/images/seal.png) | ![只改一個回答，樣本猜測從 151 變成 297.4](docs/images/flip.png) | ![兩種樣本想法的存水差相當於 3.9 天計畫用水](docs/images/minds.png) |

**圖中 AI 數字、理由與台詞都是樣本**，不能拿來評估模型。8.9% 以 2021 年 5 月 24 日下午 5 時的蓄水與推估庫容量換算。水庫人員的放水量是當週紀錄推估的七日平均，含發電與調洪。

## 從原始碼重現

在解壓後有 `run.py` 的目錄開啟終端機。使用 Python 3.11 以上，三個指令都只需標準函式庫，不用金鑰。

```sh
python run.py setup
python run.py demo
python run.py test
```

`setup` 核對資料與執行環境。`demo` 在本機跑完 44 週大旱，產生網頁並開啟瀏覽器。若瀏覽器沒有自動開啟，請開 `web/dist/index.html`。`test` 跑兩組離線測試。若系統指令是 `python3`，三行都用它。另看 [Windows 與 Ubuntu 測試](https://github.com/WenyuChiou/taiwan-reservoir-worlds/actions/workflows/ci.yml)。

## 猜測怎麼來

```mermaid
flowchart LR
    A["當時能取得的水情"] --> B["先備好八組猜測"]
    B --> C["離線頁面"]
    D["你選的三個回答"] --> C
    C --> E["你決定放水"]
    E --> F["揭曉並試算七天"]
    G["事後才知道的進水"] --> F
```

頁面先存好八個猜測。三個回答選出其中一個，滑桿的數字只在揭曉時拿來比對。選擇留在分頁內，重玩也不會呼叫模型。正式版預計使用 `gpt-oss-120b`。遊戲無法判定個性，也無法得知當年水庫人員的想法。

在「四個 AI」比較四種規則。程式採用 [WAGF](https://github.com/WenyuChiou/WAGF) 的把關概念，在專案內實作水量檢查，無須安裝完整框架。想追一個數字，從[運作方式](docs/how-it-works.md)或[判斷紀錄格式](schemas/decision_record.schema.json)開始。

## 查資料或試做一版

- [水利署石門營運統計](https://web.wra.gov.tw/shihmen/cl.aspx?n=7471)的日表從 **2015-01-01 到 2026-12-26**，共 4,378 天。這是三項資料都有紀錄的最新完整日，離線版不會自動更新。[來源清單](data/PROVENANCE.csv)保留日期和檔案指紋。可重建日末蓄水的有 3,467 天，另有 911 天留白，包含 2018 全年。詳見[日表](docs/history.md)、[年表](docs/annual.md)、[蓄水核對](docs/stock.md)和[決定前的資料](docs/decisions.md)。
- 「AI 猜水庫人員」只比較 **2015-03-23** 和 **2021-05-25** 起的兩週。遊戲的[固定用水量](data/annual/demand.csv)另取自水利署 2014 年營運表。
- **規線還沒有人工核對。** [規線表](config/rule_curves.json)用 2022 年版試算大旱。地形取自 Copernicus DEM，湖底推估。這是模擬展示，無水利機關參與或背書。實際水情請查[經濟部水利署](https://www.wra.gov.tw/)，勿據此操作。
- 試著[加一種想法](docs/add-a-mind.md)、[加一座虛構水庫](docs/add-a-reservoir.md)或[測試模型介面](docs/add-a-model.md)。提交前請讀[貢獻方式](CONTRIBUTING.md)與[安全問題回報](SECURITY.md)。

## 授權與引用

程式採 [MIT](LICENSE)，原創文字與圖像採 [CC BY 4.0](LICENSE-content.md)。[資料和地形](DATA_LICENSES.md)及[第三方項目](THIRD_PARTY.md)各有適用條件。

引用範例為 Wenyu Chiou，*Taiwan Reservoir Worlds*（電腦軟體），[原始碼](https://github.com/WenyuChiou/taiwan-reservoir-worlds)。請附上使用的提交識別碼。書目資料見 [CITATION.cff](CITATION.cff)。
