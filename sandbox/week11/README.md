# 2026 Week 11 sandbox forecast

The experimental weekly baseline produced **470 player forecasts** using regular-season games through Week 10. The local receipt records the run at 05:33 UTC on November 19. The first Week 11 kickoff was scheduled for 01:15 UTC on November 20 (8:15 p.m. Eastern on November 19). This review package was posted after that kickoff. The pregame time comes from the original local receipt. [Issued run receipt](issued/run.json)

| Player | Position | Week 11 matchup | Projected full-PPR points |
|---|---|---|---:|
| Jahmyr Gibbs | RB | DET vs. TB | 27.08 |
| Josh Allen | QB | BUF vs. MIA | 24.40 |
| Ja’Marr Chase | WR | CIN at WAS | 21.13 |
| Jonathan Taylor | RB | IND at HOU | 18.19 |
| Brock Bowers | TE | LV at DEN | 18.09 |

Of 574 players with a 2026 QB, RB, WR or TE stat row, 368 received a blend of their 2025 and 2026 production and 102 received their 2026 average. The remaining 104 had a bye on their most recently observed team and have a blank forecast. Injuries, lineup changes and opponent strength are outside this baseline. [All 574 rows](issued/shadow_week11_forecast.csv) · [Original model and limitations](../../docs/reports/any-week-shadow-candidate-2026-11-10.md)

The separate in-process player-card API returned HTTP 200 and a valid weekly card for all 470 players with forecasts. **One scoring detail needs review.** The baseline deducts two points per interception. The player-card kernel deducts one even though its response carries the generic full-PPR profile label. The table above uses the baseline. [Issued API requests and responses](issued/weekly_player_cards.jsonl) · [Full-PPR profile](../../src/contracts/genericFullPprProfile.ts) · [Player-card scoring weights](../../src/core/scoringSystem.ts)

## Reproduce the run

From the root of a fresh checkout, use Node 22 and a Python 3.12+ virtual environment with the pinned wheels available. The original run used Python 3.14.0.

```sh
npm ci
python -m pip install -r docs/reports/evidence/any-week-shadow-2026-11-10/requirements.txt
python -B sandbox/week11/replay.py
```

After dependency installation, the replay runs offline. To keep its outputs, append `--output week11-replay` and use a fresh directory name. The replay checks the original receipt, runner and input hashes, reproduces the 559-row Week 10 control, then compares the complete Week 11 CSV byte for byte. It compares all 470 ordered player-card requests and responses after omitting only each card’s generation timestamp. A replay records its own execution time and checkout in its own receipt. [Replay command implementation](replay.py) · [As-issued runner](run.py)

## Input snapshots

The [nflverse project](https://github.com/nflverse/nflverse-data) supplied the player statistics and schedule under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The two November 19 CSVs are stored in gzip containers. Their decompressed bytes match the source hashes recorded at download, before the first Week 11 game. The run reconciled 150 completed games through Week 10, including all 14 Week 10 games, and used the schedule for the 13 Week 11 matchups. [Snapshot URLs, times and raw SHA-256 hashes](inputs/sources.json) · [Retained inputs](inputs/) · [Provider licence and notices](../../docs/reports/evidence/any-week-shadow-2026-11-10/inputs/provider-licence/)

The earlier seasons and the Week 10 control come from the existing November 10 evidence package. The Week 11 run invokes its original `predict()` function. This draft preserves sandbox evidence for model review. Production admission and forecast accuracy are separate questions. [Earlier evidence package](../../docs/reports/evidence/any-week-shadow-2026-11-10/)
