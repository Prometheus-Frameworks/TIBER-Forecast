"""Synthetic tests for the shadow-forecast scorer. No real forecast or outcome is read.

Run from the repository root: python -B -m unittest discover -s sandbox/scoring -v
"""

import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import score as scorer  # noqa: E402


WEEK = 5
COMPONENTS = list(scorer.CENTS)
FORECAST_HEADER = ("gsis_id,player_display_name,position,team,wk5_opp,status,forecast,prior_ppg_2025,"
                   "prior_games,ppg_2026_thru_wk4,games_2026")
BLEND, FALLBACK, NULL = "prior_plus_2026", "no_prior_season_to_date_only", "bye_no_forecast"
# id, position, status, forecast, prior, season average
FORECAST_ROWS = [
    ("q1", "QB", BLEND, "20.00", "18.00", "21.00"),
    ("r1", "RB", BLEND, "10.00", "12.00", "9.00"),
    ("w1", "WR", BLEND, "8.00", "7.99", "8.00"),    # explicit all-zero outcome; relevant at exactly 8.00
    ("w2", "WR", BLEND, "5.00", "7.99", "4.00"),    # just below the relevant threshold
    ("t1", "TE", BLEND, "6.00", "5.00", "6.50"),    # no target-week row
    ("t2", "TE", BLEND, "4.00", "3.00", "4.50"),    # row in a game without a final score
    ("r2", "RB", BLEND, "9.00", "9.00", "9.00"),    # final game, one null component
    ("q2", "QB", BLEND, "15.00", "10.00", "16.00"),  # unlisted game and a null component
    ("t3", "TE", BLEND, "7.00", "9.00", "6.00"),    # outcome row in another listed game than his team's
    ("w3", "WR", FALLBACK, "3.50", "", "3.50"),
    ("r3", "RB", FALLBACK, "2.00", "", "2.00"),     # no target-week row
    ("q3", "QB", NULL, "", "11.00", "12.00"),       # has an outcome row; still never scored
    ("w4", "WR", NULL, "", "", "1.00"),
]
# id, game, then the eight components in scorer.CENTS order:
# receptions, receiving yards, receiving TDs, rushing yards, rushing TDs, passing yards, passing TDs, interceptions
OUTCOME_ROWS = [
    ("q1", "G1", 0, 0, 0, 20, 0, 250, 2, 1),   # 2.00 + 10.00 + 8.00 - 2.00 = 18.00
    ("r1", "G1", 3, 20, 0, 50, 0, 0, 0, 0),    # 3.00 + 2.00 + 5.00 = 10.00
    ("w1", "G2", 0, 0, 0, 0, 0, 0, 0, 0),      # 0.00
    ("w2", "G2", 5, 50, 1, 0, 0, 0, 0, 0),     # 5.00 + 5.00 + 6.00 = 16.00
    ("t2", "G3", 0, 0, 0, 0, 0, 0, 0, 0),
    ("r2", "G1", None, 10, 0, 40, 0, 0, 0, 0),
    ("q2", "GX", 0, 0, 0, 0, 0, None, 1, 0),
    ("t3", "G2", 2, 30, 0, 0, 0, 0, 0, 0),     # 2.00 + 3.00 = 5.00
    ("w3", "G1", 1, 5, 0, 0, 0, 0, 0, 0),      # 1.00 + 0.50 = 1.50
    ("q3", "G1", 0, 0, 0, 0, 0, 100, 0, 0),
]
# G1 and G2 are final with rows. G3 has rows and no final score. G4 has a final score and no rows.
SCHEDULE = "game_id,home_score,away_score\nG1,20,17\nG2,3,0\nG3,,\nG4,10,7\nGX,30,3\n"
GAMES = ["G1", "G2", "G3", "G4", "G5"]  # G5 is listed and absent from the schedule; GX is unlisted


def forecast_bytes(rows=FORECAST_ROWS):
    lines = [FORECAST_HEADER]
    for gsis_id, position, status, forecast, prior, season in rows:
        lines.append(f"{gsis_id},Player {gsis_id},{position},AAA,BBB,{status},{forecast},{prior},,{season},3")
    return ("\n".join(lines) + "\n").encode()


def stats_bytes(rows=OUTCOME_ROWS, extra=()):
    lines = ["season,season_type,week,player_id,game_id," + ",".join(COMPONENTS)]
    for player, game, *values in rows:
        cells = ",".join("" if v is None else str(v) for v in values)
        lines.append(f"2026,REG,{WEEK},{player},{game},{cells}")
    lines.extend(extra)
    return ("\n".join(lines) + "\n").encode()


class Fixture:
    """A throwaway repository holding one frozen forecast and one outcome snapshot."""

    def __init__(self, forecast=None, stats=None, schedule=SCHEDULE, retrieved="2026-10-07T12:00:01.1234567Z",
                 config=None):
        self.directory = TemporaryDirectory()
        self.repo = Path(self.directory.name)
        forecast = forecast_bytes() if forecast is None else forecast
        (self.repo / "forecast.csv").write_bytes(forecast)
        outcomes = self.repo / "outcomes"
        outcomes.mkdir()
        files = {}
        for name, data in (("stats_player_week_2026.csv", stats_bytes() if stats is None else stats),
                           ("games.csv", schedule.encode())):
            (outcomes / (name + ".gz")).write_bytes(gzip.compress(data))
            files[name] = {"download_completed_utc": retrieved, "sha256": sha256(data).hexdigest()}
        (outcomes / "sources.json").write_text(json.dumps({"files": files}))
        self.config = {"forecast": "forecast.csv", "forecast_sha256": sha256(forecast_bytes()).hexdigest(),
                       "outcomes": "outcomes", "not_before_utc": "2026-10-07T12:00:00+00:00",
                       "frozen": {BLEND: 9, FALLBACK: 2, NULL: 2}, "cohort_d": 6, "games": GAMES}
        self.config.update(config or {})

    def score(self):
        metrics = scorer.score(WEEK, config=self.config, repo=self.repo, out=self.repo / "out")
        ledger = pd.read_csv(self.repo / "out" / "ledger.csv", dtype=str, keep_default_na=False).set_index("gsis_id")
        return metrics, ledger

    def close(self):
        self.directory.cleanup()


class ScorerCase(unittest.TestCase):
    def fixture(self, **arguments):
        fixture = Fixture(**arguments)
        self.addCleanup(fixture.close)
        return fixture


class ArithmeticTests(ScorerCase):
    def test_stored_numbers_become_exact_cents(self):
        self.assertEqual(scorer.cents("24.59"), 2459)
        self.assertEqual(scorer.cents("0.29"), 29)      # 0.29 * 100 is 28.999… in binary floating point
        self.assertEqual(scorer.cents("-1.37"), -137)
        self.assertEqual(scorer.cents("8"), 800)

    def test_profile_weights_are_the_generic_full_ppr_profile(self):
        self.assertEqual(scorer.CENTS, {"receptions": 100, "receiving_yards": 10, "receiving_tds": 600,
                                        "rushing_yards": 10, "rushing_tds": 600, "passing_yards": 4,
                                        "passing_tds": 400, "passing_interceptions": -200})

    def test_each_component_is_weighted_once(self):
        _, ledger = self.fixture().score()
        self.assertEqual(ledger.loc["q1", "outcome_points"], "18.0")
        self.assertEqual(ledger.loc["r1", "outcome_points"], "10.0")
        self.assertEqual(ledger.loc["w2", "outcome_points"], "16.0")
        self.assertEqual(ledger.loc["t3", "outcome_points"], "5.0")
        self.assertEqual(ledger.loc["w3", "outcome_points"], "1.5")

    def test_a_unit_of_every_component_scores_15_24(self):
        stats = stats_bytes([("q1", "G1", 1, 1, 1, 1, 1, 1, 1, 1)])
        _, ledger = self.fixture(stats=stats, config={"frozen": {BLEND: 9, FALLBACK: 2, NULL: 2}}).score()
        self.assertEqual(ledger.loc["q1", "outcome_points"], "15.24")

    def test_errors_are_outcome_minus_stored_number(self):
        _, ledger = self.fixture().score()
        self.assertEqual(list(ledger.loc["q1", ["err_forecast", "err_prior", "err_season"]]), ["-2.0", "0.0", "-3.0"])
        self.assertEqual(list(ledger.loc["w2", ["err_forecast", "err_prior", "err_season"]]),
                         ["11.0", "8.01", "12.0"])
        self.assertEqual(list(ledger.loc["w3", ["err_forecast", "err_prior", "err_season"]]), ["-2.0", "", "-2.0"])

    def test_a_fractional_component_is_rejected(self):
        stats = stats_bytes([("q1", "G1", 0, 0, 0, 20.5, 0, 250, 2, 1)])
        with self.assertRaisesRegex(ValueError, "Non-integer scoring component"):
            self.fixture(stats=stats).score()


class ResolutionTests(ScorerCase):
    def setUp(self):
        self.metrics, self.ledger = self.fixture().score()

    def test_an_absent_row_is_unresolved_and_never_a_zero(self):
        for player in ("t1", "r3"):
            self.assertEqual(self.ledger.loc[player, "resolution"], "unresolved_no_target_week_row")
            self.assertEqual(self.ledger.loc[player, "outcome_points"], "")
            self.assertEqual(self.ledger.loc[player, "err_forecast"], "")

    def test_an_explicit_all_zero_row_in_a_final_game_resolves_to_zero(self):
        self.assertEqual(self.ledger.loc["w1", "resolution"], "resolved")
        self.assertEqual(self.ledger.loc["w1", "outcome_points"], "0.0")
        self.assertEqual(self.ledger.loc["w1", "err_forecast"], "-8.0")

    def test_an_explicit_all_zero_row_in_a_game_that_is_not_final_stays_unresolved(self):
        self.assertEqual(self.ledger.loc["t2", "resolution"], "unresolved_game_not_final_at_snapshot")
        self.assertEqual(self.ledger.loc["t2", "outcome_points"], "")

    def test_finality_is_checked_before_component_completeness(self):
        # q2 has a null component and an unlisted game. The game rule comes first.
        self.assertEqual(self.ledger.loc["q2", "resolution"], "unresolved_game_not_final_at_snapshot")

    def test_a_null_component_in_a_final_game_is_incomplete(self):
        self.assertEqual(self.ledger.loc["r2", "resolution"], "unresolved_incomplete_components")
        self.assertEqual(self.ledger.loc["r2", "outcome_points"], "")

    def test_the_outcome_rows_own_game_decides_not_the_frozen_team(self):
        self.assertEqual(self.ledger.loc["t3", "team"], "AAA")
        self.assertEqual(self.ledger.loc["t3", "outcome_game_id"], "G2")
        self.assertEqual(self.ledger.loc["t3", "resolution"], "resolved")

    def test_rows_from_other_weeks_and_season_types_are_not_outcomes(self):
        extra = [f"2026,REG,{WEEK - 1},t1,G1,9,9,9,9,9,9,9,9", f"2026,POST,{WEEK},t1,G1,9,9,9,9,9,9,9,9",
                 f"2025,REG,{WEEK},t1,G1,9,9,9,9,9,9,9,9"]
        _, ledger = self.fixture(stats=stats_bytes(extra=extra)).score()
        self.assertEqual(ledger.loc["t1", "resolution"], "unresolved_no_target_week_row")

    def test_a_missing_game_id_does_not_pass_finality(self):
        rows = [row if row[0] != "q1" else ("q1", "", *row[2:]) for row in OUTCOME_ROWS]
        _, ledger = self.fixture(stats=stats_bytes(rows)).score()
        self.assertEqual(ledger.loc["q1", "resolution"], "unresolved_game_not_final_at_snapshot")


class FinalityTests(ScorerCase):
    def test_each_listed_game_needs_a_final_score_and_an_outcome_row(self):
        metrics, _ = self.fixture().score()
        finality = metrics["finality"]
        self.assertEqual(sorted(finality), GAMES)
        self.assertEqual(finality["G1"], {"final_score": True, "outcome_rows": 5, "passes": True})
        self.assertEqual(finality["G2"], {"final_score": True, "outcome_rows": 3, "passes": True})
        self.assertEqual(finality["G3"], {"final_score": False, "outcome_rows": 1, "passes": False})
        self.assertEqual(finality["G4"], {"final_score": True, "outcome_rows": 0, "passes": False})
        self.assertEqual(finality["G5"], {"final_score": False, "outcome_rows": 0, "passes": False})
        self.assertNotIn("GX", finality)

    def test_a_half_recorded_score_is_not_final(self):
        schedule = SCHEDULE.replace("G2,3,0", "G2,3,")
        metrics, ledger = self.fixture(schedule=schedule).score()
        self.assertFalse(metrics["finality"]["G2"]["passes"])
        self.assertEqual(ledger.loc["w1", "resolution"], "unresolved_game_not_final_at_snapshot")

    def test_a_snapshot_that_differs_from_its_recorded_hash_is_rejected(self):
        fixture = self.fixture()
        path = fixture.repo / "outcomes" / "games.csv.gz"
        path.write_bytes(gzip.compress(SCHEDULE.replace("G3,,", "G3,1,0").encode()))
        with self.assertRaisesRegex(ValueError, "does not match its recorded hash"):
            fixture.score()

    def test_two_outcome_rows_for_one_player_are_rejected(self):
        extra = [f"2026,REG,{WEEK},q1,G2,0,0,0,0,0,0,0,0"]
        with self.assertRaisesRegex(ValueError, "More than one target-week outcome row"):
            self.fixture(stats=stats_bytes(extra=extra)).score()

    def test_a_snapshot_retrieved_before_the_earliest_time_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "predates"):
            self.fixture(retrieved="2026-10-07T11:59:59.9999999Z").score()

    def test_recorded_times_parse_with_seven_fractional_digits(self):
        self.assertEqual(scorer.utc("2026-11-25T13:18:04.6025159Z").isoformat(), "2026-11-25T13:18:04.602515+00:00")
        self.assertLess(scorer.utc("2026-11-18T12:00:00+00:00"), scorer.utc("2026-11-19T05:27:52.680172Z"))


class FrozenMembershipTests(ScorerCase):
    def test_every_frozen_row_stays_in_the_ledger_with_its_stored_numbers(self):
        _, ledger = self.fixture().score()
        self.assertEqual(list(ledger.index), [row[0] for row in FORECAST_ROWS])
        for gsis_id, position, status, forecast, prior, season in FORECAST_ROWS:
            self.assertEqual(list(ledger.loc[gsis_id, ["position", "status", "forecast", "prior_ppg_2025",
                                                       "ppg_2026_thru_wk4"]]),
                             [position, status, forecast, prior, season])

    def test_null_forecasts_are_never_scored_and_their_outcome_rows_are_counted(self):
        metrics, ledger = self.fixture().score()
        for player in ("q3", "w4"):
            self.assertEqual(ledger.loc[player, "resolution"], "null_forecast_not_scored")
            self.assertEqual(ledger.loc[player, "outcome_points"], "")
        self.assertEqual(ledger.loc["q3", "null_forecast_has_outcome_row"], "True")
        self.assertEqual(ledger.loc["w4", "null_forecast_has_outcome_row"], "False")
        self.assertEqual(metrics["coverage"]["null_forecast"], 2)
        self.assertEqual(metrics["coverage"]["null_forecast_with_outcome_row"], 1)

    def test_a_changed_forecast_file_is_rejected(self):
        changed = forecast_bytes().replace(b"20.00", b"20.01")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            self.fixture(forecast=changed).score()

    def test_crlf_line_endings_hold_the_same_frozen_rows(self):
        metrics, _ = self.fixture(forecast=forecast_bytes().replace(b"\n", b"\r\n")).score()
        self.assertEqual(metrics["cohorts"]["C_all_issued"]["resolved"], 6)

    def rehashed(self, rows, **config):
        data = forecast_bytes(rows)
        return self.fixture(forecast=data, config={"forecast_sha256": sha256(data).hexdigest(), **config})

    def test_a_dropped_row_is_rejected_even_with_a_matching_hash(self):
        with self.assertRaisesRegex(ValueError, "Frozen membership differs"):
            self.rehashed(FORECAST_ROWS[:-1]).score()

    def test_a_duplicated_player_is_rejected(self):
        rows = FORECAST_ROWS[:-1] + [("q3", "WR", NULL, "", "", "1.00")]
        with self.assertRaisesRegex(ValueError, "Frozen membership differs"):
            self.rehashed(rows).score()

    def test_a_reclassified_position_is_rejected(self):
        by_position = {BLEND: [2, 2, 2, 3], FALLBACK: [0, 1, 1, 0], NULL: [1, 0, 1, 0]}
        self.rehashed(FORECAST_ROWS, frozen_by_position=by_position).score()
        rows = [("r1", "WR", *row[2:]) if row[0] == "r1" else row for row in FORECAST_ROWS]
        with self.assertRaisesRegex(ValueError, "by position differs"):
            self.rehashed(rows, frozen_by_position=by_position).score()

    def test_a_fallback_row_must_equal_its_season_average_and_have_no_prior(self):
        for replacement in (("w3", "WR", FALLBACK, "3.51", "", "3.50"), ("w3", "WR", FALLBACK, "3.50", "4.00", "3.50")):
            rows = [replacement if row[0] == "w3" else row for row in FORECAST_ROWS]
            with self.assertRaisesRegex(ValueError, "fallback row"):
                self.rehashed(rows).score()

    def test_a_null_row_with_a_forecast_is_rejected(self):
        rows = [("w4", "WR", NULL, "1.00", "", "1.00") if row[0] == "w4" else row for row in FORECAST_ROWS]
        with self.assertRaisesRegex(ValueError, "null-forecast row carries a forecast"):
            self.rehashed(rows).score()

    def test_a_wrong_relevant_cohort_size_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Cohort D differs"):
            self.fixture(config={"cohort_d": 7}).score()


class CohortTests(ScorerCase):
    def setUp(self):
        self.metrics, self.ledger = self.fixture().score()
        self.cohorts = self.metrics["cohorts"]

    def test_denominators_are_the_frozen_ones(self):
        self.assertEqual({name: (c["frozen_rows"], c["resolved"]) for name, c in self.cohorts.items()},
                         {"A_three_arm": (9, 5), "B_fallback": (2, 1), "C_all_issued": (11, 6), "D_relevant": (6, 4)})
        self.assertEqual(self.metrics["coverage"]["issued_resolution_counts"],
                         {"resolved": 6, "unresolved_no_target_week_row": 2,
                          "unresolved_game_not_final_at_snapshot": 2, "unresolved_incomplete_components": 1})
        self.assertEqual(self.metrics["coverage"]["issued_unresolved_by_position"],
                         {"QB": 1, "RB": 2, "WR": 0, "TE": 2})

    def test_three_arms_share_identical_resolved_members(self):
        arms = self.cohorts["A_three_arm"]["arms"]
        self.assertEqual(sorted(arms), ["current_season_only", "issued_blend", "prior_only"])
        for arm in arms.values():
            self.assertEqual(arm["pooled"]["n"], 5)
            self.assertEqual({p: v["n"] for p, v in arm["by_position"].items()}, {"QB": 1, "RB": 1, "WR": 2, "TE": 1})
        self.assertEqual(self.cohorts["A_three_arm"]["resolved_by_position"], {"QB": 1, "RB": 1, "WR": 2, "TE": 1})

    def test_pooled_and_macro_errors(self):
        arms = self.cohorts["A_three_arm"]["arms"]
        # Absolute errors q1, r1, w1, w2, t3: blend 2, 0, 8, 11, 2; prior 0, 2, 7.99, 8.01, 4; season 3, 1, 8, 12, 1.
        self.assertEqual(arms["issued_blend"]["pooled"], {"n": 5, "mae": 4.6, "rmse": 6.2129})
        self.assertEqual(arms["issued_blend"]["macro_mae"], 3.375)   # (2 + 0 + 9.5 + 2) / 4
        self.assertEqual(arms["issued_blend"]["by_position"]["WR"], {"n": 2, "mae": 9.5, "rmse": 9.6177})
        self.assertEqual(arms["prior_only"]["pooled"]["mae"], 4.4)
        self.assertEqual(arms["prior_only"]["macro_mae"], 3.5)       # (0 + 2 + 8 + 4) / 4
        self.assertEqual(arms["current_season_only"]["pooled"]["mae"], 5.0)

    def test_paired_differences_use_absolute_error_on_the_same_rows(self):
        paired = self.metrics["paired"]["A_three_arm"]
        # Blend minus prior, per row: +2, -2, +0.01, +2.99, -2.
        self.assertEqual(paired["blend_minus_prior_only"],
                         {"n": 5, "pooled_mean_abs_error_difference": 0.2, "macro_mean_abs_error_difference": -0.125,
                          "blend_closer": 2, "tied": 0, "comparator_closer": 3})
        # Blend minus season average, per row: -1, -1, 0, -1, +1.
        self.assertEqual(paired["blend_minus_current_season_only"],
                         {"n": 5, "pooled_mean_abs_error_difference": -0.4, "macro_mean_abs_error_difference": -0.375,
                          "blend_closer": 3, "tied": 1, "comparator_closer": 1})
        self.assertEqual(sorted(self.metrics["paired"]), ["A_three_arm", "D_relevant"])

    def test_fallback_rows_are_reported_alone_and_never_pooled_into_the_comparison(self):
        fallback = self.cohorts["B_fallback"]
        self.assertEqual(list(fallback["arms"]), ["issued_blend"])
        self.assertEqual(fallback["arms"]["issued_blend"]["pooled"], {"n": 1, "mae": 2.0, "rmse": 2.0})
        self.assertEqual(self.cohorts["A_three_arm"]["frozen_rows"], 9)

    def test_macro_is_undefined_when_a_position_has_no_resolved_row(self):
        arm = self.cohorts["B_fallback"]["arms"]["issued_blend"]
        self.assertIsNone(arm["macro_mae"])
        self.assertIsNone(arm["macro_rmse"])
        self.assertEqual(arm["by_position"]["QB"], {"n": 0, "mae": None, "rmse": None})

    def test_paired_macro_and_conditions_are_undefined_when_a_position_has_no_resolved_row(self):
        # Without a final score for G1, no QB or RB in the comparison resolves.
        metrics, _ = self.fixture(schedule=SCHEDULE.replace("G1,20,17", "G1,,")).score()
        self.assertEqual(metrics["cohorts"]["A_three_arm"]["resolved_by_position"], {"QB": 0, "RB": 0, "WR": 2, "TE": 1})
        self.assertIsNone(metrics["cohorts"]["A_three_arm"]["arms"]["issued_blend"]["macro_mae"])
        paired = metrics["paired"]["A_three_arm"]["blend_minus_prior_only"]
        self.assertEqual((paired["n"], paired["macro_mean_abs_error_difference"]), (3, None))
        self.assertEqual(paired["pooled_mean_abs_error_difference"], 0.3333)   # (+0.01 + 2.99 - 2) / 3
        conditions = metrics["descriptive_arithmetic_conditions_cohort_A"]
        self.assertIsNone(conditions["macro_mae_lower_than_prior_only"])
        self.assertIsNone(conditions["positions_worse_than_prior_only"])

    def test_descriptive_conditions_against_prior_only(self):
        # Macro MAE 3.375 against 3.5; macro RMSE 3.4044 against 3.5; QB (2 against 0) and WR (9.5 against 8) are worse.
        self.assertEqual(self.metrics["descriptive_arithmetic_conditions_cohort_A"],
                         {"macro_mae_lower_than_prior_only": True, "macro_rmse_not_higher_than_prior_only": True,
                          "positions_worse_than_prior_only": ["QB", "WR"],
                          "note": "One week. No gate is passed or failed."})

    def test_relevant_cohort_uses_the_stored_threshold_inclusively(self):
        relevant = self.cohorts["D_relevant"]
        # w1 is in at exactly 8.00; w2 is out at 7.99. r2 and q2 are members and unresolved.
        self.assertEqual(relevant["resolved_by_position"], {"QB": 1, "RB": 1, "WR": 1, "TE": 1})
        self.assertEqual(relevant["resolution_counts"],
                         {"resolved": 4, "unresolved_game_not_final_at_snapshot": 1,
                          "unresolved_incomplete_components": 1})
        self.assertEqual(relevant["arms"]["issued_blend"]["pooled"]["mae"], 3.0)   # (2 + 0 + 8 + 2) / 4
        self.assertEqual(self.metrics["paired"]["D_relevant"]["blend_minus_prior_only"]["n"], 4)


class RetainedOutputTests(unittest.TestCase):
    """The checked-in ledgers and metrics regenerate byte for byte from the checked-in inputs."""

    def test_retained_outputs_reproduce(self):
        for week in (10, 11):
            with self.subTest(week=week), TemporaryDirectory() as directory:
                scorer.score(week, out=Path(directory))
                for name in ("ledger.csv", "metrics.json"):
                    retained = (scorer.HERE / f"week{week}" / name).read_bytes().replace(b"\r\n", b"\n")
                    self.assertEqual((Path(directory) / name).read_bytes(), retained, f"week {week} {name}")


if __name__ == "__main__":
    unittest.main()
