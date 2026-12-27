# 台灣水庫平行世界

[English](README.en.md) · [下載整個專案](https://github.com/WenyuChiou/taiwan-reservoir-worlds/archive/refs/heads/main.zip) · [只存遊戲](https://github.com/WenyuChiou/taiwan-reservoir-worlds/raw/refs/heads/main/web/play.html)

![石門水庫乾旱時露出的湖岸。離線版開場，AI 為樣本。](docs/images/shimen.png)

**石門水庫剩 8.9%。如果今天換你開閘，AI 猜得到你會放多少水嗎？**

**製作中 · 離線示範**　解壓縮後，直接用瀏覽器開啟 `web/play.html`。也可以把「只存遊戲」的連結另存為 `play.html` 再開啟。遊戲用繁體中文，不用安裝、不用登入。網站尚未上線。

## 先放水，再拆開猜測

1. **AI 猜你**　答完三題，猜測就封進水滴。拉動滑桿，看看今天能供應多少、沒有進水能撐幾天。決定之後，水滴才會打開。
2. **只改一題**　保留你的放水量，換掉一個回答，看看猜測和你的距離怎麼變。
3. **換一種想法**　點選四個頭像。同一個早上，有人怕失去，有人照習慣。看河道、水面和理由一起變。回到結果就能存下一張圖。

| 封存猜測 | 只改一題 | 換一種想法 |
|---|---|---|
| ![選擇每天 159 萬立方公尺，樣本猜測還沒揭曉](docs/images/seal.png) | ![示範猜測從 151 改成 183.5](docs/images/flip.png) | ![比較四個樣本角色的水位與放水量](docs/images/minds.png) |

這些都是遊戲截圖。**所有 AI 數字、理由與台詞都是離線樣本**，沒有用來評估模型。8.9% 以 2021 年 5 月 24 日下午 5 時的水量與推估容量換算。真人放水是根據當年營運紀錄推估的七日平均，包含發電及洪水調節。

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

八組答案一起存在頁面裡。你的三個回答只用來挑選其中一組。滑桿數字在揭曉時才會拿來比對。選擇留在分頁記憶體內，造訪或重玩都不會呼叫模型。預計使用的模型是 `gpt-oss-120b`。遊戲不能判定個性，角色也無法告訴我們當年的水庫人員在想什麼。

在「四個 AI」比較四種規則。程式採用 [WAGF](https://github.com/WenyuChiou/WAGF) 的把關概念，在專案內實作水量檢查，無須安裝完整框架。想追一個數字，從[運作方式](docs/how-it-works.md)或[判斷紀錄格式](schemas/decision_record.schema.json)開始。

## 查資料或試做一版

- [水利署石門營運統計](https://web.wra.gov.tw/shihmen/cl.aspx?n=7471)的日表從 **2015-01-01 到 2026-12-26**，共 4,378 天。這是三項資料都有紀錄的最新完整日，離線版不會自動更新。[來源清單](data/PROVENANCE.csv)保留日期和檔案指紋。可重建日末蓄水的有 3,467 天，另有 911 天留白，包含 2018 全年。詳見[日表](docs/history.md)、[年表](docs/annual.md)、[蓄水核對](docs/stock.md)和[決定前的資料](docs/decisions.md)。
- 「AI 猜水庫人員」只比較 **2015-03-23** 和 **2021-05-25** 起的兩週。遊戲的[固定用水量](data/annual/demand.csv)另取自水利署 2014 年營運表。
- **規線還沒有人工核對。** [規線表](config/rule_curves.json)用 2022 年版試算大旱。地形取自 Copernicus DEM，湖底推估。這是模擬展示，無水利機關參與或背書。實際水情請查[經濟部水利署](https://www.wra.gov.tw/)，勿據此操作。
- 試著[加一種想法](docs/add-a-mind.md)、[加一座虛構水庫](docs/add-a-reservoir.md)或[測試模型介面](docs/add-a-model.md)。提交前請讀[貢獻方式](CONTRIBUTING.md)與[安全問題回報](SECURITY.md)。

## 授權與引用

程式採 [MIT](LICENSE)，原創文字與圖像採 [CC BY 4.0](LICENSE-content.md)。[資料和地形](DATA_LICENSES.md)及[第三方項目](THIRD_PARTY.md)各有適用條件。

引用範例為 Wenyu Chiou，*Taiwan Reservoir Worlds*（電腦軟體），[原始碼](https://github.com/WenyuChiou/taiwan-reservoir-worlds)。請附上使用的提交識別碼。書目資料見 [CITATION.cff](CITATION.cff)。
