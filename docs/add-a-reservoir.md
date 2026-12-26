# Add a reservoir in three files

Try this offline. The four observations for **溪光水庫** are fictional. They
exercise a leap day, a supply drawdown and a spill. The checker runs the same
[water balance](../pipeline/balance.py) and [zone classification](../pipeline/simulate/rules.py)
as the game. It does not ask a model or alter the Shimen demonstration.

```sh
python run.py check-reservoir fixtures/brook
```

Expect `OK brook / 4 days / end 113 / overflow 10 (10000 m3)` and one day in
each operating band. On February 29 the reservoir starts at 23, receives 114
and deliberately releases 7. That leaves 130. With capacity 120 the other 10
spill. Counting that spill as a second intentional release changes the story.

## Make a new case

Copy [the folder](../fixtures/brook/) to `fixtures/pool/`. Save the three
files in UTF-8. Keep the CSV header rows in the same order. Each volume unit
is 10,000 cubic metres. Each flow is a **whole day's volume**. Convert rates
before adding them. A steady 1 m³/s supplies 8.64 units over 24 hours.

| File | Edit |
|---|---|
| [config.json](../fixtures/brook/config.json) | Give the case a lowercase ID such as `pool`, a Chinese name, a source and the exact unit `10000 m3`. Give its fixed capacity and opening storage before the first day. Both dates are inclusive. |
| [curve.csv](../fixtures/brook/curve.csv) | Enter the upper, lower and severe thresholds at the end of each month, January to December. Values may touch but cannot cross or exceed capacity. |
| [daily.csv](../fixtures/brook/daily.csv) | Give the date, incoming volume, controlled release, spill, closing storage and rain in mm. Keep every calendar day, including leap days. Use `YYYY-MM-DD`. |

First edit just the ID and name, then change capacity to **130**. On February
29 change overflow to **0** and end_storage to **130**. March 1 now ends at
**123**. Leave the other values alone.

```sh
python run.py check-reservoir fixtures/pool
```

The final line of the water account should now show `end 123 / overflow 0`.
Try deleting February 29 and run the command again. The checker should flag a
gap on March 1. Restore the missing row to recover the first result for pool.

## What a pass means

The checker linearly interpolates month ends in calendar days. January starts
one day past December's anchor. A day's opening stock determines its band.
Rain stays in millimetres and never enters the water account a second time.
Each day's calculated closing storage carries forward. Shortfalls, spill
differences and closing differences over 0.000001 volume units fail the
check. Input blanks fail too. Never turn missing measurements into zeroes.

This complete, constant-capacity example has no evaporation correction,
transfers or revisions. Shimen's [historical reconstruction](stock.md) has
different evidence requirements. Keep incomplete observations in their source
form until the missing intervals can be represented. A clean calculation
alone cannot establish data provenance, reuse rights, operating rules or
suitability for a real decision. Include the source, date, units, licence and
a separate comparison when proposing real data.
