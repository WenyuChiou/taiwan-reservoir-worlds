# 台灣水庫平行世界

[English](README.en.md)

**AI 猜得到人會怎麼決定嗎？**

2021 年大旱，水庫剩一成。那個早上，真實世界的人類和 AI，各會決定放多少水？

![設計樣稿：AI 先猜你會放多少水，再換一種想法](docs/images/mockup.png)

*設計樣稿。畫面裡的水庫、數字和 AI 說的話都是樣本，不是真的紀錄。*

> **製作中。** 「AI 猜你」和「換一種想法」已有可玩的離線樣本，能把結果存成圖。網站尚未上線。

## 會怎麼玩

1. **AI 猜你。** 先答三題，猜測封進一滴水裡。你決定每天放多少水，再打開看它猜了多少。真人放水量等核對後才顯示。
2. **換一種想法。** 同一個早上、同樣的水，讓 AI 用四種想法決定：單純問它、怕失去、照習慣、先想危險。後三種各有理論和論文出處。
3. **看它怎麼決定。** 每個決定都有紀錄：看了哪些數字、比了哪三個方案、為什麼。同一個 AI 還會用四種管法各跑一次，其中一種會由程式檢查，違反規則就退回。

網站只播事先跑好、存好的結果。有人來看，不會讓 AI 多跑一次。

預定模型是 gpt-oss-120b。離線版只用測試程式填入的樣本。

## 現在就能試

需要 Python 3.11 以上，不用裝套件，不用金鑰。

```
git clone https://github.com/WenyuChiou/taiwan-reservoir-worlds
cd taiwan-reservoir-worlds
python run.py setup
python run.py demo
python run.py test
```

`setup` 檢查資料，`demo` 在本機跑完整場示範並開啟 `web/dist/index.html`，`test` 跑兩組離線測試。若瀏覽器沒有自動開啟，直接點兩下該檔案。畫面使用繁體中文。有些電腦的 Python 指令是 `python3`。

## 加一種你的想法

一個檔案就是一種想法：名字、理論、出處、幾句題目。題目只能寫這個人怎麼想，不能寫要放多少。格式看 [minds/README.md](minds/README.md)。

## 裡面有什麼

| 資料夾 | 內容 |
|---|---|
| `starter/` | 問 AI 的程式、次數上限、大旱的流程、測試 |
| `minds/` | 四種想法，一個檔案一種 |
| `prompts/` | 給 AI 的原文，和為什麼這樣寫 |
| `config/` | 次數上限、猜你的三題 |
| `schemas/` | 決定紀錄的格式 |
| `fixtures/` | 用編的水庫問 AI，它真的回了什麼。只拿來測格式 |

## 請先知道

- **這是模擬的展示作品。** 不是操作建議，也不是官方水情。真實的水情和警戒請看[經濟部水利署](https://www.wra.gov.tw/)。
- **沒有任何水利單位參與或背書。**
- **沒有正式 AI 答案。** 畫面使用真實入流和雨量，起點、需求、有效容量、放水與 AI 結果仍為樣本。
- **規線還沒有人工核對。** 表格見 [規線設定](config/rule_curves.json)。
- 「換一種想法」是 AI 演出來的，不是當年的人心裡的話，也說不出哪一種理論比較對。
- 「AI 猜你」是遊戲，不是個性測驗。你的回答和選擇不會傳出去。

## 授權和來源

程式是 [MIT](LICENSE)，文字和圖是 [CC BY 4.0](LICENSE-content.md)，資料各有自己的授權，見 [DATA_LICENSES.md](DATA_LICENSES.md)。想幫忙先看 [CONTRIBUTING.md](CONTRIBUTING.md)。

「程式檢查、違規退回」的想法來自作者的開源框架 [WAGF](https://github.com/WenyuChiou/WAGF)。

作者：[Wenyu Chiou](https://wenyuchiou.github.io/)
