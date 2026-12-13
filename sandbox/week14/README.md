# Week 14 partial-week shadow forecast

The frozen weekly model issued **521 full-PPR forecasts across 14 games** at **9:43 a.m. ET on Friday, December 11, 2026** (14:43 UTC). The first remaining kickoff was Sunday, December 13 at 1 p.m. ET (18:00 UTC). The slate covers 13 Sunday games and Pittsburgh at Jacksonville on Monday. Minnesota at New England had already finished on Thursday, December 10. Arizona and Dallas were on bye. Week 13 has no issued forecast and remains a gap in the series. [Issued CSV](issued/shadow_week14_forecast.csv) · [Run receipt and target game IDs](issued/run.json)

## Forecast population and scoring

The population includes every QB, RB, WR and TE with a recorded 2026 regular-season game through Week 13, assigned to their latest observed team. The player history reconciles to both sides of all 193 completed games through Week 13, including 14 games that week. The frozen `as-run-r1/shadow.py` `predict()` function uses the same fitted `k` (2.55) and `tiber-generic-full-ppr-v1` profile as Week 12. It uses historical production without adjustments for availability, lineups or opponent strength. [Frozen model specification](../../docs/reports/any-week-shadow-candidate-2026-11-10.md)

| CSV status | Players | Treatment |
|---|---:|---|
| `prior_plus_2026` | 402 | Blend 2025 and 2026 points per recorded game |
| `no_prior_season_to_date_only` | 119 | Use the 2026 average through Week 13 |
| `bye_no_forecast` | 42 | Blank forecast for Arizona and Dallas players |
| `already_played_no_forecast` | 38 | Blank forecast for Minnesota and New England players |

For postgame scoring, use the 521 populated `forecast` values in the CSV. Match by `gsis_id` within the 14 game IDs in the receipt. The CSV deducts two points per passing interception. The separate player-card API deducts one despite its full-PPR profile label. All 521 requests returned HTTP 200 and passed the response contract. Four cards have a floor above their ceiling. [Issued player-card requests and responses](issued/weekly_player_cards.jsonl)

## Inputs

The nflverse project supplied both CSVs under CC BY 4.0. Before archiving the player input, we removed all 69 Week 14 records (35 Minnesota, 34 New England). The archive preserves the header and original record bytes for the remaining 13,386 rows in source order. Of those, 4,327 QB/RB/WR/TE player-weeks entered the model. The schedule archive preserves the full download. The runner selects the 14 target games before checking their kickoff times and requiring blank scores. The manifest records the source URLs, retrieval times, transformations and SHA-256 values for the upstream and retained bytes. [Source manifest](inputs/sources.json) · [nflverse](https://github.com/nflverse/nflverse-data) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · [Provider notices](../../docs/reports/evidence/any-week-shadow-2026-11-10/inputs/provider-licence/)

## Offline replay

From the repository root, use Python 3.12+ in a virtual environment and Node 22+. Install the dependencies, then replay into a fresh directory.

```sh
npm ci
python -m pip install -r docs/reports/evidence/any-week-shadow-2026-11-10/requirements.txt tzdata
python -B -m sandbox.week14.run --replay week14-replay
```

The run and replay both verify the archived Week 10, 11 and 12 control forecasts. Replay also compares the Week 14 CSV byte for byte by SHA-256 and checks every ordered player-card request and response, excluding only each card's generation timestamp. The replay writes its own `replay.json` in the new directory. [Runner](run.py)

Issued and replayed Week 14 CSV SHA-256

```text
58028da4bfeb3520ff0b8ba43c722bd94a57baaf8a9e74ff007d4e34972c49be
```
