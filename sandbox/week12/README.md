# 2026 Week 12 forecast

The experimental weekly model issued 581 full-PPR forecasts at 8:20 a.m. Eastern on November 25, before Green Bay at the Rams. The input snapshot covers all 163 completed games through Week 11. All 32 teams have a Week 12 matchup. [Forecast CSV](issued/shadow_week12_forecast.csv) · [Run receipt](issued/run.json)

The CSV ranks players within position. For 454 players the model blends 2025 points per recorded game with the 2026 average through Week 11. For 127 players without a 2025 observation it uses the 2026 average. Each player's team comes from their most recent stat row. Injuries, lineup changes and opponent strength are outside the model. [Model specification](../../docs/reports/any-week-shadow-candidate-2026-11-10.md)

The CSV uses four points per passing touchdown and deducts two per interception. An independent recalculation checked all 581 point estimates to the displayed precision, along with player identities, opponents and ordering.

The separate weekly player-card API passed response validation on all 581 requests. Its xFPG calculation deducts one per interception despite the full-PPR profile label. Six negative-point cards have their floor above their ceiling. Andy Dalton's card, for example, reports a floor of −0.64, median of −1.00 and ceiling of −1.37. These ranges appear only in the API output. [Player-card requests and responses](issued/weekly_player_cards.jsonl)

## Replay

From the repository root with Python 3.12+ and Node 22+, install the dependencies and choose a fresh output directory.

```sh
npm ci
python -m pip install -r docs/reports/evidence/any-week-shadow-2026-11-10/requirements.txt tzdata
python -B -m sandbox.week12.run week12-replay
```

The runner checks the source hashes and reproduces the archived Week 10 and Week 11 forecasts before issuing Week 12. An offline replay should match the issued CSV's SHA-256 in the receipt. Player cards and receipts include execution timestamps.

The nflverse project supplied the weekly statistics and schedule under CC BY 4.0. The gzip files preserve the downloaded CSV bytes. [Source URLs and retrieval times](inputs/sources.json) · [Provider attribution and license](../../docs/reports/evidence/any-week-shadow-2026-11-10/inputs/ATTRIBUTION.md)
