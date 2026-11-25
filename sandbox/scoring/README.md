# Scoring the frozen Week 10 and Week 11 shadow forecasts

Status: **descriptive shadow evaluation, prepared for independent review.** It selects no model, admits no source, promotes nothing and activates no consumer. Two weeks cannot establish that a method is better.

- **Week 10** follows the [scoring protocol](../../docs/reports/any-week-shadow-week10-scoring-protocol-2026-11-10.md) at commit `31811fb0c30444ef6169b27feda5ffe5bebec377`. The file is unchanged since that commit. Two protocol requirements are unverified and one is a recorded deviation. [Protocol reconciliation](#week-10-protocol-reconciliation)
- **Week 11 is retrospective and by analogy only.** No Week 11 scoring protocol exists. The Week 10 rules were applied to Week 11 after its games were played, so Week 11 is not a pre-registered result.

| | Week 10 (protocol) | Week 11 (retrospective, by analogy) |
|---|---:|---:|
| Issued forecasts | 484 | 470 |
| Resolved | 304 (62.8%) | 287 (61.1%) |
| Unresolved: no target-week outcome row | 180 (37.2%) | 183 (38.9%) |
| Issued blend, macro MAE, cohort A | 5.061 | 4.157 |
| Prior only, macro MAE, cohort A | 5.538 | 4.553 |
| Current season only, macro MAE, cohort A | 4.875 | 4.162 |

What the resolved rows show:

- **Against prior only**, the issued blend's macro MAE is lower in both weeks (by 0.476 and 0.396).
- **Against the current-season average**, the blend's macro MAE is higher in Week 10 (5.061 against 4.875). In Week 11 the two are a numerical near-tie (4.157 against 4.162). On the same 240 rows the paired macro difference is −0.005 points, the blend was closer on 120 rows, the season average on 116, and 4 were tied. That demonstrates no meaningful advantage for either.
- No interval or significance test was run. These are single-week descriptive figures.

## Unresolved rows and what the figures cover

A forecast is unresolved when the outcome snapshot holds no REG target-week row for that player. That is all the status means. It does not establish that the player had no game, was inactive or was not on a roster: the provider's row-inclusion rules were not established ([candidate report](../../docs/reports/any-week-shadow-candidate-2026-11-10.md), section 13), and no reason for an absent row is recorded here. An absent row is never scored as zero.

Every error figure in this report is computed on the resolved rows only. Those rows are selected by the outcome file, after the forecast was frozen, and they are 62.8% and 61.1% of the issued forecasts. Error over all issued forecasts could differ from error over the resolved subset. Neither the direction nor the size of that difference has been measured, and this report asserts neither. Coverage is shown against the frozen denominators in each week's section.

## Reproduce and test

```sh
python -m pip install -r docs/reports/evidence/any-week-shadow-2026-11-10/requirements.txt
python -B sandbox/scoring/score.py 10
python -B sandbox/scoring/score.py 11
python -B -m unittest discover -s sandbox/scoring
```

The scorer reads only checked-in files and rewrites `week10/` and `week11/`. It stops if the frozen forecast hash, the frozen membership (by status, and for Week 10 by position), a fallback or null row's stored numbers, the relevant-cohort size or an outcome snapshot hash differs. [Scorer](score.py)

The tests use synthetic forecasts and outcomes for resolution precedence, missing versus explicit-zero outcomes, game finality, scoring arithmetic, frozen membership and paired cohorts. One further test regenerates both retained ledgers and metrics files and compares them byte for byte. The repository's CI runs the TypeScript suite only, so these Python tests run locally. [Tests](test_score.py)

## Week 10

- **Forecast.** `docs/reports/evidence/any-week-shadow-2026-11-10/original/as-run-r1/shadow_week10_forecast.csv`, SHA-256 `b815e1be4e296c4ed1e1317687ff21e1c615297a54caae4749fc7bee7ab6b874`, verified before scoring. All 559 rows are in the ledger with their stored numbers. [Ledger](week10/ledger.csv) · [Metrics](week10/metrics.json)
- **Outcome snapshot.** The files retained unchanged in `sandbox/week11/inputs/`. Both decompress to their recorded hashes.
  - `stats_player_week_2026.csv`, retrieved 2026-11-19T05:27:52.680172Z, SHA-256 `c5ce7c2aa4b54caa32707bf494fe7f997b5780ddd259e09a3e8e576f65038325`
  - `games.csv`, retrieved 2026-11-19T05:28:00.165879Z, SHA-256 `26797ae35e85e0bcee9f6a54f87a801c9c96ca0f01aff4c3ebe3e1e2732b3bdd`
- **Revision check.** The later snapshot in `sandbox/week12/inputs/` holds the same 982 REG Week 10 rows with the same profile points. No revision was produced.

### Finality

This is a practical finality rule, not official completion evidence.

| Game | Final score in schedule | REG target-week rows | Passes |
|---|---|---:|---|
| `2026_10_WAS_NYG` | yes | 70 | yes |
| `2026_10_NE_DET` | yes | 72 | yes |
| `2026_10_KC_ATL` | yes | 75 | yes |
| `2026_10_HOU_CLE` | yes | 69 | yes |
| `2026_10_MIN_GB` | yes | 71 | yes |
| `2026_10_MIA_IND` | yes | 69 | yes |
| `2026_10_CAR_NO` | yes | 72 | yes |
| `2026_10_BUF_NYJ` | yes | 77 | yes |
| `2026_10_JAX_TEN` | yes | 66 | yes |
| `2026_10_LA_ARI` | yes | 68 | yes |
| `2026_10_SEA_LV` | yes | 62 | yes |
| `2026_10_SF_DAL` | yes | 71 | yes |
| `2026_10_PIT_CIN` | yes | 70 | yes |
| `2026_10_LAC_BAL` | yes | 70 | yes |

### Coverage against the frozen denominators

| Frozen denominator | Rows | Resolved | Unresolved, no target-week outcome row | Other unresolved |
|---|---:|---:|---:|---:|
| All issued forecasts | 484 | 304 (62.8%) | 180 (37.2%) | 0 |
| Blended (cohort A) | 384 | 253 (65.9%) | 131 (34.1%) | 0 |
| Fallback (cohort B) | 100 | 51 (51.0%) | 49 (49.0%) | 0 |
| Relevant (cohort D) | 176 | 131 (74.4%) | 45 (25.6%) | 0 |
| All frozen rows: issued | 559 | 484 (86.6%) issued | | |
| All frozen rows: null forecast | 559 | 75 (13.4%) null, never scored | 0 of them have a target-week outcome row | |

The 180 unresolved issued forecasts are QB 24, RB 46, WR 72, TE 38. Every one has the status `unresolved_no_target_week_row`.

### Results on resolved rows

Error is outcome minus stored number, in points. Paired differences are in absolute error on identical resolved rows: 253 in cohort A and 131 in cohort D. Negative means the blend was closer.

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

The three arithmetic conditions against prior only hold on cohort A: lower macro MAE, lower macro RMSE, no position with higher MAE. One week on this population meets none of the specification's evidence, population or sufficiency requirements, so no gate is passed or failed.

### Week 10 protocol reconciliation

| Protocol requirement | Status | Basis |
|---|---|---|
| §0 Protocol published before the 2026-11-13T01:15:00Z kickoff, established by GitHub's record of the push | **Unverified as specified; indirectly witnessed** | The push record itself was not read. GitHub-side records read on 2026-11-25 place the exact amended head `31811fb` on GitHub by 2026-11-10T20:32:56Z (start of Actions check run 130110398297 on that head) and 2026-11-10T20:54:20Z (Codex review comment on that head, PR 191). The commits carry author times of 2026-11-10T17:01:14Z and 20:32:44Z, which are self-reported. |
| §0, §8 Amendments after kickoff are listed | Met | The protocol file at this head is byte-identical to `31811fb`. No later amendment exists. |
| Authorisation to run, including to retrieve the outcome file | **Deviation** | The repository owner authorised scoring on 2026-11-25. The outcome snapshot had been retrieved on 2026-11-19 as the Week 11 forecast input, before any scoring authorisation. |
| §1 Verify the forecast hash, keep all 559 rows, score stored numbers and stored position | Met | Enforced by the scorer and its tests. Membership matches the protocol's status-by-position table. |
| §1 Null forecasts are never scored; any with an outcome row are counted and listed | Met | 75 null rows; none has a Week 10 outcome row. |
| §2 Fallback rows equal the season average, have no prior and are reported separately | Met | Checked on all 100 rows. Cohort B is reported on its own. |
| §3.1 Profile `tiber-generic-full-ppr-v1` in integer cents; provider totals unused | Met | Eight components only. Interceptions from `passing_interceptions`. |
| §3.2 Outcome and schedule assets from the same retrieval, retained unchanged with time and SHA-256 | Met, with a caveat | Both files come from one run, retrieved 7.5 seconds apart. They are the Week 11 inputs, not a separate copy. |
| §3.3 Primary scoring uses the **first** snapshot retrieved at or after 2026-11-18T12:00:00Z that qualifies | **Unverified** | This snapshot qualifies: retrieved after the threshold, 14 of 14 games final with rows. It is the earliest qualifying snapshot retained in the repository. Whether any earlier retrieval was made and not retained is not established. |
| §3.4, §3.5 Finality by each outcome row's own game; resolution in the stated order; absent row never zero | Met | Enforced by the scorer and its tests. |
| §3.6 Frozen forecast never edited; primary results not overwritten; revisions labelled | Met | No forecast or input byte is changed. No revision was produced. |
| §4 Pooled, per-position and macro MAE and RMSE; cohorts A to D; paired comparisons on identical members | Met | Cohort D is 176 rows (QB 41, RB 44, WR 65, TE 26), as frozen. No interval or test is shown. |
| §5 Coverage against the frozen denominators | Met | Table above. |
| §6 Report contents | Met | Hash and protocol commit, snapshot hashes and times, per-game finality, the 559-row ledger, tables, deviations and limitations are in this report and its two output files. |

## Week 11: retrospective, by analogy

No rule in this section was fixed before Week 11 was played. The earliest retrieval time (2026-11-25T12:00:00Z), the game list and the relevant cohort were derived from the Week 10 protocol by the same construction, afterwards. The scorer was written before its author looked at any Week 11 outcome, which is a statement about process and not a substitute for pre-registration.

- **Forecast.** `sandbox/week11/issued/shadow_week11_forecast.csv`, SHA-256 `fb863260afb5e5fde0baa7800517f7c185b5e4e831f68dac0b8b2c7af957cf04`, as recorded in the issued receipt. 574 rows: 368 blended, 102 fallback, 104 null. [Ledger](week11/ledger.csv) · [Metrics](week11/metrics.json)
- **Outcome snapshot.** The files retained unchanged in `sandbox/week12/inputs/`.
  - `stats_player_week_2026.csv`, retrieved 2026-11-25T13:17:53.9602973Z, SHA-256 `1f3127432e987b860326e7ac0d734e2963bc91ff4fdcaae669e212649b673f9b`
  - `games.csv`, retrieved 2026-11-25T13:18:04.6025159Z, SHA-256 `36c94ff5ee6df0f0f639696ce070dc0885c22cd5bdb198c096cde66730e8df7d`
- **Finality.** All 13 games in the schedule frozen with the forecast have a final score and REG Week 11 rows. Per-game detail is in the metrics file.

| Frozen denominator | Rows | Resolved | Unresolved, no target-week outcome row | Other unresolved |
|---|---:|---:|---:|---:|
| All issued forecasts | 470 | 287 (61.1%) | 183 (38.9%) | 0 |
| Blended (cohort A) | 368 | 240 (65.2%) | 128 (34.8%) | 0 |
| Fallback (cohort B) | 102 | 47 (46.1%) | 55 (53.9%) | 0 |
| Relevant (cohort D) | 166 | 127 (76.5%) | 39 (23.5%) | 0 |
| All frozen rows: issued | 574 | 470 (81.9%) issued | | |
| All frozen rows: null forecast | 574 | 104 (18.1%) null, never scored | 0 of them have a target-week outcome row | |

The 183 unresolved issued forecasts are QB 25, RB 46, WR 72, TE 40, all `unresolved_no_target_week_row`. The relevant cohort is 166 rows at the stored 8.00 threshold; that count was not frozen in advance.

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

Against prior only on cohort A, macro MAE and macro RMSE are lower and TE MAE is higher (3.417 against 3.389). Against the current-season average, see the near-tie described at the top.

## Limitations

- Shadow candidate with no consumer admission. No selection, admission or promotion follows from these results.
- One week each. A single week cannot establish that a method is better, and Week 11 is not pre-registered.
- No injury or availability modelling. Unresolved rows are excluded from every error figure and are not scored as zeros.
- Results are conditional on a target-week outcome row existing. See the section on unresolved rows.
- The population is players with a 2026 REG stat row before the target week, with incomplete roster coverage.
- The current-season-average fallback for missing priors was chosen after seeing historical results.
- Generic scoring `tiber-generic-full-ppr-v1`, not any league's scoring. The separate weekly player cards are not scored here.
- Outcomes come from one public provider snapshot per week, not from admitted, completion-evidenced sources.
