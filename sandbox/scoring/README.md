# Scoring the frozen Week 10 and Week 11 shadow forecasts

Status: **descriptive shadow evaluation.** It selects no model, admits no source, promotes nothing and activates no consumer. Two weeks cannot establish that a method is better.

The issued blend had lower error than the prior-only comparator in both weeks. It did not beat the plain current-season average: slightly worse in Week 10 and level in Week 11. About 38% of issued forecasts could not be scored at all, because the player has no stat row for the target week.

| | Week 10 | Week 11 |
|---|---:|---:|
| Issued forecasts | 484 | 470 |
| Resolved | 304 (62.8%) | 287 (61.1%) |
| Unresolved, no target-week row | 180 (37.2%) | 183 (38.9%) |
| Blend macro MAE, cohort A | 5.061 | 4.157 |
| Prior-only macro MAE, cohort A | 5.538 | 4.553 |
| Current-season-only macro MAE, cohort A | 4.875 | 4.162 |

Week 10 follows the [scoring protocol](../../docs/reports/any-week-shadow-week10-scoring-protocol-2026-11-10.md) at commit `31811fb`. Week 11 has no protocol of its own. It applies the same rules by analogy and is labelled that way throughout.

## Reproduce

```sh
python -m pip install -r docs/reports/evidence/any-week-shadow-2026-11-10/requirements.txt
python -B sandbox/scoring/score.py 10
python -B sandbox/scoring/score.py 11
```

The scorer reads only checked-in files and rewrites `week10/` and `week11/`. It stops if the frozen forecast hash, the frozen membership counts or an outcome snapshot hash differs. [Scorer](score.py)

## Week 10

- **Forecast.** `shadow_week10_forecast.csv`, SHA-256 `b815e1be…7ab6b874`, verified. All 559 rows are in the ledger with their stored numbers. [Ledger](week10/ledger.csv) · [Metrics](week10/metrics.json)
- **Outcome snapshot.** The files retained in `sandbox/week11/inputs/`: statistics retrieved 2026-11-19T05:27:52Z (`c5ce7c2a…65038325`) and schedule retrieved 2026-11-19T05:28:00Z (`26797ae3…732b3bdd`). Both decompress to their recorded hashes.
- **Finality.** All 14 listed games have a final score and at least one REG Week 10 row. This is a practical finality rule, not official completion evidence.
- **Coverage.** 304 of 484 issued forecasts resolved. The other 180 have no Week 10 row (QB 24, RB 46, WR 72, TE 38). By cohort: 253 of 384 blended, 51 of 100 fallback, 131 of 176 relevant. None of the 75 null-forecast rows has a Week 10 row.
- **Revision check.** The later snapshot in `sandbox/week12/inputs/` holds the same 982 Week 10 rows with the same profile points, so no revision was produced.

Error is outcome minus stored number, in points. Paired differences are in absolute error on identical resolved rows; negative means the blend was closer.

| Cohort | Resolved / frozen | Arm | Pooled MAE | Pooled RMSE | Macro MAE | Macro RMSE | QB MAE (n) | RB MAE (n) | WR MAE (n) | TE MAE (n) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A, three-arm | 253 / 384 | Issued blend | 4.847 | 6.596 | 5.061 | 6.728 | 6.557 (29) | 5.032 (65) | 4.862 (99) | 3.794 (60) |
| A, three-arm | 253 / 384 | Prior only | 5.257 | 7.108 | 5.538 | 7.359 | 7.344 (29) | 5.447 (65) | 5.165 (99) | 4.194 (60) |
| A, three-arm | 253 / 384 | Current season only | 4.773 | 6.583 | 4.875 | 6.641 | 5.834 (29) | 4.946 (65) | 4.971 (99) | 3.747 (60) |
| B, fallback | 51 / 100 | Issued forecast | 4.618 | 6.777 | 5.164 | 6.818 | 7.953 (3) | 5.170 (13) | 4.737 (24) | 2.795 (11) |
| C, all issued | 304 / 484 | Issued forecast | 4.808 | 6.627 | 5.055 | 6.759 | 6.688 (32) | 5.055 (78) | 4.837 (123) | 3.639 (71) |
| D, relevant | 131 / 176 | Issued blend | 6.670 | 8.304 | 6.608 | 8.165 | 7.006 (27) | 7.287 (34) | 6.573 (47) | 5.564 (23) |
| D, relevant | 131 / 176 | Prior only | 7.276 | 9.007 | 7.252 | 8.959 | 7.797 (27) | 7.874 (34) | 7.008 (47) | 6.327 (23) |
| D, relevant | 131 / 176 | Current season only | 6.466 | 8.218 | 6.348 | 8.038 | 6.231 (27) | 7.114 (34) | 6.659 (47) | 5.390 (23) |

| Cohort | Comparison | Rows | Pooled difference | Macro difference | Blend closer | Tied | Comparator closer |
|---|---|---:|---:|---:|---:|---:|---:|
| A, three-arm | Blend − prior only | 253 | -0.410 | -0.476 | 148 | 2 | 103 |
| A, three-arm | Blend − current season only | 253 | +0.073 | +0.187 | 119 | 2 | 132 |
| D, relevant | Blend − prior only | 131 | -0.606 | -0.644 | 81 | 1 | 49 |
| D, relevant | Blend − current season only | 131 | +0.204 | +0.259 | 58 | 1 | 72 |

The three arithmetic conditions against prior-only hold on cohort A: lower macro MAE, lower macro RMSE, no position worse. One week on this population meets none of the specification's evidence, population or sufficiency requirements, so no gate is passed or failed.

## Week 11, by analogy

- **Forecast.** `sandbox/week11/issued/shadow_week11_forecast.csv`, SHA-256 `fb863260…f957cf04`, verified against the issued receipt. 574 rows: 368 blended, 102 fallback, 104 null.
- **Outcome snapshot.** The files retained in `sandbox/week12/inputs/`: statistics retrieved 2026-11-25T13:17:53Z (`1f312743…9b673f9b`) and schedule retrieved 2026-11-25T13:18:04Z (`36c94ff5…30e8df7d`).
- **Finality.** All 13 games in the schedule frozen with the forecast have a final score and Week 11 rows.
- **Coverage.** 287 of 470 issued forecasts resolved. The other 183 have no Week 11 row (QB 25, RB 46, WR 72, TE 40). By cohort: 240 of 368 blended, 47 of 102 fallback, 127 of 166 relevant. None of the 104 null-forecast rows has a Week 11 row. [Ledger](week11/ledger.csv) · [Metrics](week11/metrics.json)

| Cohort | Resolved / frozen | Arm | Pooled MAE | Pooled RMSE | Macro MAE | Macro RMSE | QB MAE (n) | RB MAE (n) | WR MAE (n) | TE MAE (n) |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A, three-arm | 240 / 368 | Issued blend | 4.064 | 5.407 | 4.157 | 5.482 | 5.130 (29) | 3.776 (62) | 4.304 (94) | 3.417 (55) |
| A, three-arm | 240 / 368 | Prior only | 4.394 | 5.901 | 4.553 | 6.028 | 5.883 (29) | 4.467 (62) | 4.473 (94) | 3.389 (55) |
| A, three-arm | 240 / 368 | Current season only | 4.124 | 5.536 | 4.162 | 5.581 | 4.871 (29) | 3.781 (62) | 4.467 (94) | 3.529 (55) |
| B, fallback | 47 / 102 | Issued forecast | 4.629 | 6.900 | 6.233 | 7.858 | 13.295 (2) | 3.895 (13) | 5.244 (22) | 2.497 (10) |
| C, all issued | 287 / 470 | Issued forecast | 4.157 | 5.678 | 4.303 | 5.791 | 5.657 (31) | 3.797 (75) | 4.482 (116) | 3.276 (65) |
| D, relevant | 127 / 166 | Issued blend | 5.135 | 6.225 | 5.158 | 6.273 | 5.478 (27) | 5.092 (33) | 5.001 (49) | 5.063 (18) |
| D, relevant | 127 / 166 | Prior only | 5.692 | 6.978 | 5.745 | 6.993 | 6.284 (27) | 5.997 (33) | 5.251 (49) | 5.449 (18) |
| D, relevant | 127 / 166 | Current season only | 5.172 | 6.333 | 5.143 | 6.370 | 5.209 (27) | 5.223 (33) | 5.207 (49) | 4.932 (18) |

| Cohort | Comparison | Rows | Pooled difference | Macro difference | Blend closer | Tied | Comparator closer |
|---|---|---:|---:|---:|---:|---:|---:|
| A, three-arm | Blend − prior only | 240 | -0.329 | -0.396 | 137 | 2 | 101 |
| A, three-arm | Blend − current season only | 240 | -0.059 | -0.005 | 120 | 4 | 116 |
| D, relevant | Blend − prior only | 127 | -0.558 | -0.587 | 76 | 0 | 51 |
| D, relevant | Blend − current season only | 127 | -0.038 | +0.016 | 62 | 0 | 65 |

Against prior-only on cohort A, macro MAE and macro RMSE are lower, and TE MAE is higher (3.417 against 3.389).

## Deviations from the protocol

1. **Authorisation.** The repository owner authorised this pass in a review session on 2026-11-25. The Week 10 outcome snapshot had already been retrieved on 2026-11-19 as the input to the Week 11 forecast, before that authorisation.
2. **First qualifying snapshot.** The Week 11 input snapshot is the earliest retained snapshot at or after 2026-11-18T12:00:00Z. Whether an earlier unretained retrieval happened is not established here.
3. **Protocol publication time.** The protocol's commits are timestamped 2026-11-10T17:01Z and 20:32Z, before the 2026-11-13T01:15Z kickoff. GitHub's push record, which the protocol names as the authority, was not checked.
4. **Week 11 has no pre-registered rules.** The Week 10 text was applied unchanged in substance. The earliest retrieval time (2026-11-25T12:00:00Z), the game list and the relevant cohort (166 rows at the stored 8.00 threshold) were derived by the same construction, after Week 11 was played. The scorer had not looked at Week 11 outcomes before fixing them.
5. **Per-game finality** is recorded in each `metrics.json` and summarised above.

## Limitations

- Shadow candidate with no consumer admission. No selection, admission or promotion follows from these results.
- No injury or availability modelling. The unresolved rows are forecasts issued for players who then recorded no game, and they are not scored as zeros.
- The population is players with a 2026 stat row before the target week, with incomplete roster coverage.
- The current-season-average fallback for missing priors was chosen after seeing historical results.
- Generic scoring `tiber-generic-full-ppr-v1`, not any league's scoring.
- Outcomes come from one public provider snapshot per week, not from admitted, completion-evidenced sources.
