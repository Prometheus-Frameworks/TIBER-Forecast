"""Score a frozen shadow forecast against a retained outcome snapshot.

Implements docs/reports/any-week-shadow-week10-scoring-protocol-2026-11-10.md.
Week 10 is the protocol's own target. Week 11 applies the same rules by analogy.
Reads only checked-in files and writes a ledger and a metrics file.
"""

import argparse
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import pandas as pd


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
POSITIONS = ["QB", "RB", "WR", "TE"]
# Profile tiber-generic-full-ppr-v1 in integer cents per unit.
CENTS = {"receptions": 100, "receiving_yards": 10, "receiving_tds": 600, "rushing_yards": 10,
         "rushing_tds": 600, "passing_yards": 4, "passing_tds": 400, "passing_interceptions": -200}
WEEKS = {
    10: {
        "forecast": "docs/reports/evidence/any-week-shadow-2026-11-10/original/as-run-r1/shadow_week10_forecast.csv",
        "forecast_sha256": "b815e1be4e296c4ed1e1317687ff21e1c615297a54caae4749fc7bee7ab6b874",
        "outcomes": "sandbox/week11/inputs",
        "not_before_utc": "2026-11-18T12:00:00+00:00",
        "frozen": {"prior_plus_2026": 384, "no_prior_season_to_date_only": 100, "bye_no_forecast": 75},
        # Protocol sections 1 and 4, in QB, RB, WR, TE order.
        "frozen_by_position": {"prior_plus_2026": [48, 97, 153, 86], "no_prior_season_to_date_only": [8, 27, 42, 23],
                               "bye_no_forecast": [10, 21, 27, 17]},
        "cohort_d": 176,
        "cohort_d_by_position": [41, 44, 65, 26],
        # Protocol section 3.3.
        "games": ["2026_10_WAS_NYG", "2026_10_NE_DET", "2026_10_KC_ATL", "2026_10_HOU_CLE", "2026_10_MIN_GB",
                  "2026_10_MIA_IND", "2026_10_CAR_NO", "2026_10_BUF_NYJ", "2026_10_JAX_TEN", "2026_10_LA_ARI",
                  "2026_10_SEA_LV", "2026_10_SF_DAL", "2026_10_PIT_CIN", "2026_10_LAC_BAL"],
    },
    11: {
        "forecast": "sandbox/week11/issued/shadow_week11_forecast.csv",
        "forecast_sha256": "fb863260afb5e5fde0baa7800517f7c185b5e4e831f68dac0b8b2c7af957cf04",
        "outcomes": "sandbox/week12/inputs",
        "not_before_utc": "2026-11-25T12:00:00+00:00",
        "frozen": {"prior_plus_2026": 368, "no_prior_season_to_date_only": 102, "bye_no_forecast": 104},
        "cohort_d": None,
        # Taken from the schedule frozen with the forecast, never from the outcome snapshot.
        "games_from": "sandbox/week11/inputs/games.csv.gz",
    },
}


def digest(data):
    return sha256(data).hexdigest()


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def load_outcomes(directory, week, games):
    sources = json.loads((directory / "sources.json").read_bytes())
    raw = {}
    for name, details in sources["files"].items():
        raw[name] = gzip.decompress((directory / (name + ".gz")).read_bytes())
        if digest(raw[name]) != details["sha256"]:
            raise ValueError(f"Outcome snapshot does not match its recorded hash: {name}")
    stats = pd.read_csv(BytesIO(raw["stats_player_week_2026.csv"]), low_memory=False)
    stats = stats[(stats.season == 2026) & (stats.season_type == "REG") & (stats.week == week)]
    if stats.duplicated("player_id").any():
        raise ValueError("More than one target-week outcome row for a player")
    schedule = pd.read_csv(BytesIO(raw["games.csv"]), low_memory=False).set_index("game_id")
    finality = {}
    for game in games:
        scored = game in schedule.index and schedule.loc[game, ["home_score", "away_score"]].notna().all()
        finality[game] = {"final_score": bool(scored), "outcome_rows": int((stats.game_id == game).sum())}
        finality[game]["passes"] = bool(finality[game]["final_score"] and finality[game]["outcome_rows"] > 0)
    return sources, stats.set_index("player_id"), finality


def resolve(row, stats, finality):
    """Protocol section 3.5, in its stated order."""
    if row.gsis_id not in stats.index:
        return "unresolved_no_target_week_row", None, None
    outcome = stats.loc[row.gsis_id]
    if not finality.get(outcome.game_id, {}).get("passes", False):
        return "unresolved_game_not_final_at_snapshot", None, outcome.game_id
    if outcome[list(CENTS)].isna().any():
        return "unresolved_incomplete_components", None, outcome.game_id
    total = 0
    for column, weight in CENTS.items():
        if outcome[column] != int(outcome[column]):
            raise ValueError(f"Non-integer scoring component for {row.gsis_id}: {column}")
        total += int(outcome[column]) * weight
    return "resolved", total, outcome.game_id


def error_stats(errors):
    """MAE and RMSE in points from a list of integer-cent errors."""
    if not errors:
        return {"n": 0, "mae": None, "rmse": None}
    n = len(errors)
    return {"n": n, "mae": round(sum(abs(e) for e in errors) / n / 100, 4),
            "rmse": round((sum(e * e for e in errors) / n) ** 0.5 / 100, 4)}


def arm_metrics(rows, column):
    result = {"pooled": error_stats(list(rows[column])), "by_position": {}}
    for position in POSITIONS:
        result["by_position"][position] = error_stats(list(rows.loc[rows.position == position, column]))
    parts = list(result["by_position"].values())
    complete = all(part["n"] for part in parts)
    result["macro_mae"] = round(sum(p["mae"] for p in parts) / 4, 4) if complete else None
    result["macro_rmse"] = round(sum(p["rmse"] for p in parts) / 4, 4) if complete else None
    return result


def paired(rows, other):
    """Blend minus comparator, as differences in absolute error on identical rows."""
    difference = rows.err_forecast.abs() - rows[other].abs()
    # Protocol section 4: undefined, not computed from fewer positions, when a position has no resolved row.
    complete = len(rows) > 0 and all((rows.position == p).any() for p in POSITIONS)
    by_position = [float(difference[rows.position == p].mean()) / 100 for p in POSITIONS] if complete else []
    return {"n": len(rows),
            "pooled_mean_abs_error_difference": round(float(difference.mean()) / 100, 4) if len(rows) else None,
            "macro_mean_abs_error_difference": round(sum(by_position) / 4, 4) if complete else None,
            "blend_closer": int((difference < 0).sum()), "tied": int((difference == 0).sum()),
            "comparator_closer": int((difference > 0).sum())}


def utc(text):
    """Parse a recorded UTC time. The provider records more fractional digits than Python accepts."""
    text = text.replace("Z", "+00:00")
    head, _, zone = text.rpartition("+")
    if "." in head:
        whole, fraction = head.split(".")
        head = f"{whole}.{fraction[:6]}"
    return datetime.fromisoformat(f"{head}+{zone}")


def check_membership(ledger, config, season_column):
    """Protocol sections 1 and 2: the frozen rows, one per player, in their frozen classes."""
    if ledger.gsis_id.duplicated().any() or ledger.status.value_counts().to_dict() != config["frozen"]:
        raise ValueError("Frozen membership differs from the protocol")
    for status, expected in config.get("frozen_by_position", {}).items():
        found = ledger[ledger.status == status].position.value_counts().reindex(POSITIONS, fill_value=0)
        if list(found) != expected:
            raise ValueError(f"Frozen membership by position differs from the protocol: {status}")
    if not ledger.position.isin(POSITIONS).all():
        raise ValueError("Unexpected position in the frozen forecast")
    blended = ledger[ledger.status == "prior_plus_2026"]
    fallback = ledger[ledger.status == "no_prior_season_to_date_only"]
    null = ledger[ledger.status == "bye_no_forecast"]
    if blended[["forecast", "prior_ppg_2025", season_column]].isna().any().any():
        raise ValueError("A blended row lacks one of its three stored numbers")
    if fallback.prior_ppg_2025.notna().any() or fallback.forecast.isna().any() or (
            fallback.forecast.map(cents) != fallback[season_column].map(cents)).any():
        raise ValueError("A fallback row has a prior or a forecast other than its season average")
    if null.forecast.notna().any():
        raise ValueError("A null-forecast row carries a forecast")


def score(week, config=None, repo=REPO, out=None):
    config = WEEKS[week] if config is None else config
    forecast_path = repo / config["forecast"]
    # The frozen hash is over LF line endings; a CRLF checkout holds the same rows.
    if digest(forecast_path.read_bytes().replace(b"\r\n", b"\n")) != config["forecast_sha256"]:
        raise ValueError("Frozen forecast hash mismatch; stop")
    ledger = pd.read_csv(forecast_path, dtype={"forecast": str, "prior_ppg_2025": str})
    season_column = f"ppg_2026_thru_wk{week - 1}"
    ledger[season_column] = pd.read_csv(forecast_path, dtype=str)[season_column]
    check_membership(ledger, config, season_column)

    games = config.get("games")
    if games is None:
        frozen_schedule = pd.read_csv(repo / config["games_from"], low_memory=False)
        games = list(frozen_schedule[(frozen_schedule.season == 2026) & (frozen_schedule.game_type == "REG")
                                     & (frozen_schedule.week == week)].game_id)
    sources, stats, finality = load_outcomes(repo / config["outcomes"], week, games)
    retrieved = [utc(details["download_completed_utc"]) for details in sources["files"].values()]
    if min(retrieved) < utc(config["not_before_utc"]):
        raise ValueError("Outcome snapshot predates the protocol's earliest retrieval time")

    issued = ledger.forecast.notna()
    resolved = [resolve(row, stats, finality) if has_forecast else (None, None, None)
                for row, has_forecast in zip(ledger.itertuples(), issued)]
    ledger["resolution"] = [r[0] for r in resolved]
    ledger["outcome_cents"] = pd.array([r[1] for r in resolved], dtype="Int64")
    ledger["outcome_game_id"] = [r[2] for r in resolved]
    ledger.loc[~issued, "resolution"] = "null_forecast_not_scored"
    ledger["null_forecast_has_outcome_row"] = ~issued & ledger.gsis_id.isin(stats.index)
    for arm, column in (("forecast", "forecast"), ("prior", "prior_ppg_2025"), ("season", season_column)):
        stored = pd.array([cents(v) if isinstance(v, str) else None for v in ledger[column]], dtype="Int64")
        ledger[f"err_{arm}"] = ledger.outcome_cents - stored
    ledger["outcome_points"] = (ledger.outcome_cents.astype("Float64") / 100).round(2)

    done = ledger[ledger.resolution == "resolved"]
    blended = ledger.status == "prior_plus_2026"
    fallback = ledger.status == "no_prior_season_to_date_only"
    relevant = blended & (ledger[["prior_ppg_2025", season_column]].astype(float).max(axis=1) >= 8)
    if config["cohort_d"] is not None and int(relevant.sum()) != config["cohort_d"]:
        raise ValueError("Cohort D differs from the protocol")
    if "cohort_d_by_position" in config and list(ledger[relevant].position.value_counts().reindex(
            POSITIONS, fill_value=0)) != config["cohort_d_by_position"]:
        raise ValueError("Cohort D by position differs from the protocol")
    arms = {"issued_blend": "err_forecast", "prior_only": "err_prior", "current_season_only": "err_season"}

    def cohort(mask, names):
        members = done[mask.loc[done.index]]
        counts = ledger[mask].resolution.value_counts().to_dict()
        return {"frozen_rows": int(mask.sum()), "resolved": len(members), "resolution_counts": counts,
                "resolved_by_position": members.position.value_counts().reindex(POSITIONS, fill_value=0).to_dict(),
                "arms": {name: arm_metrics(members, arms[name]) for name in names}}, members

    metrics = {"week": week, "forecast_file": config["forecast"], "forecast_sha256": config["forecast_sha256"],
               "outcome_snapshot": {"directory": config["outcomes"], "files": sources["files"]},
               "finality": finality, "cohorts": {}, "paired": {}}
    for name, mask, arm_names in (("A_three_arm", blended, list(arms)), ("B_fallback", fallback, ["issued_blend"]),
                                  ("C_all_issued", issued, ["issued_blend"]), ("D_relevant", relevant, list(arms))):
        metrics["cohorts"][name], members = cohort(mask, arm_names)
        if len(arm_names) == 3:
            metrics["paired"][name] = {"blend_minus_prior_only": paired(members, "err_prior"),
                                       "blend_minus_current_season_only": paired(members, "err_season")}
    a = metrics["cohorts"]["A_three_arm"]["arms"]
    conditions = {"macro_mae_lower_than_prior_only": None, "macro_rmse_not_higher_than_prior_only": None,
                  "positions_worse_than_prior_only": None, "note": "One week. No gate is passed or failed."}
    if a["issued_blend"]["macro_mae"] is not None:
        conditions["macro_mae_lower_than_prior_only"] = bool(
            a["issued_blend"]["macro_mae"] < a["prior_only"]["macro_mae"])
        conditions["macro_rmse_not_higher_than_prior_only"] = bool(
            a["issued_blend"]["macro_rmse"] <= a["prior_only"]["macro_rmse"])
        conditions["positions_worse_than_prior_only"] = [
            p for p in POSITIONS
            if a["issued_blend"]["by_position"][p]["mae"] > a["prior_only"]["by_position"][p]["mae"]]
    metrics["descriptive_arithmetic_conditions_cohort_A"] = conditions
    null_rows = ledger[~issued]
    metrics["coverage"] = {
        "frozen_rows": len(ledger), "issued": int(issued.sum()), "null_forecast": len(null_rows),
        "null_forecast_with_outcome_row": int(null_rows.null_forecast_has_outcome_row.sum()),
        "issued_resolution_counts": ledger[issued].resolution.value_counts().to_dict(),
        "issued_unresolved_by_position": ledger[issued & (ledger.resolution != "resolved")]
        .position.value_counts().reindex(POSITIONS, fill_value=0).to_dict()}

    out = HERE / f"week{week}" if out is None else out
    out.mkdir(exist_ok=True)
    for column in ("err_forecast", "err_prior", "err_season"):  # outcome minus stored number, in points
        ledger[column] = (ledger[column].astype("Float64") / 100).round(2)
    columns = [c for c in ledger.columns if c != "outcome_cents"]
    ledger[columns].to_csv(out / "ledger.csv", index=False, lineterminator="\n")
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, allow_nan=False) + "\n", encoding="utf-8",
                                      newline="\n")
    print(f"Week {week}: {len(done)} of {int(issued.sum())} issued forecasts resolved; wrote {out}")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("week", type=int, choices=sorted(WEEKS))
    score(parser.parse_args().week)
