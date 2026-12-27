# Taiwan Reservoir Worlds

[繁體中文](README.md) · [Download the project](https://github.com/WenyuChiou/taiwan-reservoir-worlds/archive/refs/heads/main.zip) · [Save just the game](https://github.com/WenyuChiou/taiwan-reservoir-worlds/raw/refs/heads/main/web/play.html)

![Exposed banks at Shimen Reservoir in the offline game. The AI is a sample.](docs/images/shimen.png)

**Shimen Reservoir is 8.9% full. Can an AI guess how much water you’ll release?**

**In development (製作中) · Offline AI samples** Unzip the project and open `web/play.html`, or use the game link above to save `play.html` and open it in a browser. The game is in Traditional Chinese. No installation or login required. The website is not live yet.

## Choose, then reveal

1. **Let it guess** Answer three questions and move the slider. Once you decide, the drop opens.
2. **Change one answer** Keep your release fixed. Does the AI change its guess?
3. **Switch the mind** Tap two heads. How many days of water separate their choices? Return to the result to save a picture.

After the seven-day replay, press “試放 400”. Move the slider to compare zero inflow with the week’s recorded inflow.

| Sealed guess | Change one answer | Switch the mind |
|---|---|---|
| ![A sealed sample guess beside a daily release of 1.59 million cubic metres](docs/images/seal.png) | ![Changing one answer moves the sample guess from 151 to 297.4](docs/images/flip.png) | ![The stored water differs by 3.9 days of planned demand in the sample](docs/images/minds.png) |

**The AI numbers, reasons and dialogue in these screenshots are samples.** They cannot establish model performance. The 8.9% uses storage at 5 pm on 24 May 2021 and estimated capacity. The operators’ seven-day average release is estimated from operating records and includes hydropower and flood control.

## Run from source

Open a terminal in the extracted folder that contains `run.py`. Use Python 3.11 or later. The three commands use only the standard library and require no key.

```sh
python run.py setup
python run.py demo
python run.py test
```

`setup` checks the data and environment. `demo` runs the 44-week drought locally, writes the pages and opens a browser. If the browser stays closed, open `web/dist/index.html`. `test` runs both offline suites. Use `python3` in all three lines if that is your system command. See the [Windows and Ubuntu checks](https://github.com/WenyuChiou/taiwan-reservoir-worlds/actions/workflows/ci.yml).

## Where the guess comes from

```mermaid
flowchart LR
    A["Information available that morning"] --> B["Prepare eight guesses"]
    B --> C["Offline page"]
    D["Your three answers"] --> C
    C --> E["You choose a release"]
    E --> F["Reveal and simulate seven days"]
    G["Inflow observed later"] --> F
```

The page stores eight guesses. Your three answers select one. The slider value enters the comparison at the reveal. Choices stay in the tab’s memory. Replaying never calls a model. The planned model is `gpt-oss-120b`. The game cannot identify your personality or tell us what the operators were thinking.

“Four AIs” compares four ways of giving a rule. A local implementation of the [WAGF](https://github.com/WenyuChiou/WAGF) gate checks the numbers without installing the full framework. Trace a number through [how it works](docs/how-it-works.md) or the [decision record format](schemas/decision_record.schema.json).

## Explore the data or make a change

- The Water Resources Agency’s [Shimen operating statistics](https://web.wra.gov.tw/shihmen/cl.aspx?n=7471) supply daily inflow, operations and rain from **2015-01-01 through 2026-12-26**, the latest complete day in this offline snapshot. The [source register](data/PROVENANCE.csv) records dates and file hashes. Storage can be reconstructed on 3,467 of 4,378 days. The 911 gaps include all of 2018. See [daily tables](docs/history.md), [annual tables](docs/annual.md), [storage checks](docs/stock.md) and [information available at decision time](docs/decisions.md).
- The two operator comparisons cover seven days each, starting **2015-03-23** and **2021-05-25**. The game uses the agency’s 2014 water use totals as a [fixed demand parameter](data/annual/demand.csv).
- **The rule table awaits human verification.** The [2022 operating curves](config/rule_curves.json) are applied retrospectively to the drought. Terrain is from Copernicus DEM. The lake bed is estimated. This simulation has no agency involvement or endorsement. Use the [Water Resources Agency](https://www.wra.gov.tw/) for official information. Do not use this game for operations.
- Try [adding a mind](docs/add-a-mind.md), [adding a fictional reservoir](docs/add-a-reservoir.md) or [testing a provider](docs/add-a-model.md). Read the [contribution guide](CONTRIBUTING.md) and [security reporting instructions](SECURITY.md) before submitting.

## Licences and citation

Code uses [MIT](LICENSE). Original writing and pictures use [CC BY 4.0](LICENSE-content.md). [Data and terrain](DATA_LICENSES.md) and [third-party materials](THIRD_PARTY.md) have separate terms.

Cite Wenyu Chiou, *Taiwan Reservoir Worlds* [computer software], [source repository](https://github.com/WenyuChiou/taiwan-reservoir-worlds). Include the commit ID you used. Citation metadata is in [CITATION.cff](CITATION.cff).
