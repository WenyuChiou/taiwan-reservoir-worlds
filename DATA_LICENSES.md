# Data and terrain

| What | Where in this repository | Terms |
|---|---|---|
| Terrain in the playable example and its screenshots | [web/terrain](web/terrain), [web/play.html](web/play.html), [docs/images](docs/images) | Copernicus DEM and simplified Natural Earth coastline. See the notices below. Heights are exaggerated and the lake bed is inferred. |
| Dated checks against reported storage | [Checkpoint table](data/annual/checkpoints.csv) and [retrospective checks](data/context/shimen-stock.csv) | [Official reports, references, rights and limitations](docs/stock.md). Source and page for each observation are in the table. Only numerical facts and references are included. The underlying publications keep their own terms. |
| Drought actions and flood events | [Selected dates](data/context/shimen-events.json) | Each entry links to its sources. Event descriptions are original summaries of facts. No permission to republish articles or figures is implied. |
| Example and preview typefaces | Rendered pages, screenshots and link pictures | Locally available fonts. See the OFL link below. No font files are bundled. |
| Terrain in the mock-up picture | `docs/images/mockup.png` | Made with Copernicus DEM. Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The lake bed is estimated and heights are exaggerated |
| Coastline in the mock-up picture | the same file | Natural Earth, public domain |
| Shimen daily and monthly data, 1 Jan 2015–26 Dec 2026 | [data/history](data/history) | [Northern Region Water Resources Branch](https://web.wra.gov.tw/shihmen/cl.aspx?n=7471), Water Resources Agency, Ministry of Economic Affairs, Taiwan. [網站資料開放宣告](https://web.wra.gov.tw/shihmen/cp.aspx?n=7653). Retain source attribution. |
| Shimen annual figures, 2015–2025 and a [fixed demand parameter from 2014](data/annual/demand.csv) | [data/annual](data/annual) | Water Resources Agency, Ministry of Economic Affairs, Taiwan. [Operations](https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7396) and [capacity](https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7395), [Government Data Open License v1.0 and terms](https://www.wra.gov.tw/cp.aspx?n=6274). Shimen columns extracted, units harmonized and conflicts flagged. Please preserve attribution. |
| Paired report dates for the transfer tests | [Daily test cases](data/checks/daily-pairs.csv) | Southern Region Water Resources Branch, Water Resources Agency, Ministry of Economic Affairs, Taiwan. [Water reports](https://www.wra.gov.tw/wrasb/wm.aspx?n=31525&sms=500) and [reuse terms](https://www.wra.gov.tw/wrasb/cp.aspx?n=31509). Give attribution. Only the selected fields were transcribed. [Units and time windows](docs/balance.md). |
| Rule curves | [config/rule_curves.json](config/rule_curves.json) | Official regulatory tables in the [Shimen gazette, p. 5](https://gazette.nat.gov.tw/EG_FileManager/eguploadpub/eg028106/ch04/type2/gov31/num11/Eg.pdf#page=5) and [Tsengwen gazette, p. 6](https://gazette.nat.gov.tw/EG_FileManager/eguploadpub/eg030067/ch04/type2/gov31/num4/Eg.pdf#page=6). 規線還沒有人工核對。 |

經濟部水利署北區水資源分署提供入流量、運轉水量與降雨量。資料已重新排列，沒有填補缺日。保留出處，使用時請參閱原網站的授權條件。

The organisations that provide the data do not endorse this project. Data
and third-party materials have their own terms outside the software licence.
The reservoirs in `starter/test_states.json` are made up.

See [source addresses, timestamps and SHA-256 digests](data/PROVENANCE.csv)
and [units, gaps and reproducibility](docs/history.md).

## 地形與海岸線 / Terrain and coast

石門展示網格以公里為平面單位，垂直放大 2.1 倍。台灣全島放大 5 倍。
地形經取樣和差分編碼，湖底由岸邊與壩前位置推估，並無實測水位保證。

- [Copernicus DEM](https://registry.opendata.aws/copernicus-dem/). Produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved. The providers do not endorse this use.
- [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 1:10m coast, simplified. Public domain.

## 章節預覽與字型 / Link pictures and type

`web/previews/` 的背景取自網頁實際繪製的地形，上述地形聲明同樣適用。
封面不含 AI 的答案、訪客操作或即時水情。遊戲與封面優先使用裝置上的
[Noto Sans TC](https://github.com/google/fonts/tree/main/ofl/notosanstc)
（[SIL Open Font License 1.1](https://github.com/google/fonts/blob/main/ofl/notosanstc/OFL.txt)）。
專案沒有附帶或連線下載字型。

The gallery and link posters use the terrain credits above. Artwork uses locally
installed Noto Sans TC or Noto Sans CJK TC. No font files are distributed by this project.
