"""Replay the frozen r1 control and issue a local Week 11 forecast from pinned inputs."""

import argparse
from contextlib import redirect_stdout
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
EVIDENCE = REPO / "docs/reports/evidence/any-week-shadow-2026-11-10"
FROZEN = EVIDENCE / "original/as-run-r1"
INPUTS = REPO.parent / "inputs"
CONTROL_SHA = "b815e1be4e296c4ed1e1317687ff21e1c615297a54caae4749fc7bee7ab6b874"
SEASON = 2026
WEEK = 11


def digest(data):
    return sha256(data).hexdigest()


def replay_model(work):
    # The preserved CLI reads raw CSVs and fits on 2022–23. Its globals expose
    # the actual predict() and prior() used for the frozen Week 10 artifact.
    retained = EVIDENCE / "inputs"
    for line in (retained / "RAW.sha256").read_text().splitlines():
        expected, name = line.split()
        if name.startswith("legacy_"):  # only used by the separate Hodge audit
            continue
        raw = gzip.decompress((retained / (name + ".gz")).read_bytes())
        if digest(raw) != expected:
            raise ValueError(f"Wrong retained input digest for {name}")
        (work / name).write_bytes(raw)

    script = FROZEN / "shadow.py"
    with patch.object(sys, "argv", [str(script), str(work), str(work)]), redirect_stdout(StringIO()):
        model = runpy.run_path(str(script))
    control = (work / "shadow_week10_forecast.csv").read_bytes().replace(b"\r\n", b"\n")
    if digest(control) != CONTROL_SHA:
        raise ValueError("The archived runner did not reproduce its frozen Week 10 CSV")
    return model


def read_window(stats_path, schedule_path, week, model):
    stats = pd.read_csv(stats_path, low_memory=False)
    history = stats.loc[
        (stats.season == SEASON) & (stats.season_type == "REG")
        & stats.week.between(1, week - 1) & stats.position.isin(model["POS"])
    ].copy()
    columns = ["player_id", "player_display_name", "position", "game_id", "team", "opponent_team",
               *model["W"], "attempts", "carries", "targets", "receiving_air_yards"]
    if history[columns].isna().any().any() or history.duplicated(["player_id", "week"]).any():
        raise ValueError("Missing source fields or duplicate player-weeks")
    history["pts"] = sum(history[key] * weight for key, weight in model["W"].items())

    schedule = pd.read_csv(schedule_path, low_memory=False)
    schedule = schedule[(schedule.season == SEASON) & (schedule.game_type == "REG")]
    past = schedule[schedule.week.between(1, week - 1)]
    upcoming = schedule[schedule.week == week]
    if set(past.week) != set(range(1, week)) or upcoming.empty:
        raise ValueError("Missing schedule weeks")
    if past[["game_id", "home_score", "away_score", "result"]].isna().any().any() or not (
        (past.home_score - past.away_score) == past.result
    ).all():
        raise ValueError("A historical scheduled game lacks a consistent final score")
    sides = {(g.week, g.game_id, a, b) for g in past.itertuples()
             for a, b in [(g.home_team, g.away_team), (g.away_team, g.home_team)]}
    actual = set(history[["week", "game_id", "team", "opponent_team"]].itertuples(index=False, name=None))
    if len(sides) != 2 * len(past) or sides != actual:
        raise ValueError("Player history and scheduled team-games do not reconcile")
    opponents = {}
    for game in upcoming.itertuples():
        if game.home_team in opponents or game.away_team in opponents or game.home_team == game.away_team:
            raise ValueError("Duplicate target-week team")
        opponents[game.home_team] = game.away_team
        opponents[game.away_team] = "@" + game.home_team
    return history, past, upcoming, opponents


def issue_shadow(history, opponents, model, week):
    prior, prior_games = model["prior"](SEASON)
    totals = history.groupby("player_id").pts.agg(pts_sum="sum", n="count")
    latest = history.sort_values("week").groupby("player_id").tail(1).set_index("player_id")
    players = totals.join(latest[["player_display_name", "position", "team"]])
    players["P"] = players.index.map(prior)
    players["prior_games"] = players.index.map(prior_games)
    players["S"] = players.pts_sum / players.n
    players["N"] = week - 1
    players = model["predict"](players)
    opponent_col = f"wk{week}_opp"
    players[opponent_col] = players.team.map(opponents)
    bye = players[opponent_col].isna()
    players["status"] = np.where(bye, "bye_no_forecast", np.where(
        players.P.isna(), "no_prior_season_to_date_only", "prior_plus_2026"))
    players["forecast"] = players.KX.mask(bye).round(2)
    columns = ["gsis_id", "player_display_name", "position", "team", opponent_col, "status",
               "forecast", "P", "prior_games", "S", "n"]
    rows = players.reset_index(names="gsis_id")[columns].copy()
    rows[["P", "S"]] = rows[["P", "S"]].round(2)
    rows = rows.rename(columns={"P": "prior_ppg_2025", "S": f"ppg_2026_thru_wk{week-1}", "n": "games_2026"})
    return rows.sort_values(["position", "forecast"], ascending=[True, False])


def player_opportunities(history, issued):
    totals = history.groupby("player_id")[[
        "attempts", "passing_yards", "passing_tds", "passing_interceptions", "carries",
        "rushing_yards", "rushing_tds", "targets", "receptions", "receiving_yards",
        "receiving_tds", "receiving_air_yards",
    ]].sum()
    players = []
    for row in issued.itertuples():
        s = totals.loc[row.gsis_id]
        p = {"player_id": row.gsis_id, "player_name": row.player_display_name,
             "team": row.team, "position": row.position, "games_sampled": row.games_2026}
        # Observed opportunities per recorded game. Omit efficiency rates when
        # their denominator is zero. Unobserved tracking/injury fields stay absent.
        if row.position == "QB":
            p["pass_attempts_pg"] = s.attempts / row.games_2026
            p["rush_attempts_pg"] = s.carries / row.games_2026
            if s.attempts:
                p.update(pass_yards_per_attempt=s.passing_yards/s.attempts,
                         pass_td_rate=s.passing_tds/s.attempts,
                         interception_rate=s.passing_interceptions/s.attempts)
        else:
            p["carries_pg"] = s.carries / row.games_2026
            p["targets_pg"] = s.targets / row.games_2026
            if s.targets:
                p.update(catch_rate=s.receptions/s.targets, receiving_td_rate=s.receiving_tds/s.targets)
                if row.position in ("WR", "TE"):
                    p.update(yards_per_target=s.receiving_yards/s.targets,
                             air_yards_per_target=s.receiving_air_yards/s.targets)
            if row.position == "RB" and s.receptions:
                p["yards_per_reception"] = s.receiving_yards / s.receptions
        if s.carries:
            yardage_key = "rush_yards_per_attempt" if row.position == "QB" else "yards_per_carry"
            p[yardage_key] = s.rushing_yards / s.carries
            p["rush_td_rate"] = s.rushing_tds / s.carries
        players.append(p)
    return players


def run(out):
    if out.exists():
        raise FileExistsError(f"Use a new output directory to preserve the prior run: {out}")
    sources = json.loads((INPUTS / "sources.json").read_text())
    for name, details in sources["files"].items():
        if digest((INPUTS / name).read_bytes()) != details["sha256"]:
            raise ValueError(f"Input snapshot changed: {name}")
    cutoff = max(datetime.fromisoformat(x["download_completed_utc"]) for x in sources["files"].values())

    with TemporaryDirectory(dir=out.parent) as temporary:
        work = Path(temporary)
        model = replay_model(work)
        stats_name, schedule_name = "stats_player_week_2026.csv", "games.csv"
        # Exercise our week-aware assembly against the original, including every
        # comparator, missing value, status, team, opponent and row order.
        old_history, _, _, old_opponents = read_window(work / stats_name, work / schedule_name, 10, model)
        old_rows = issue_shadow(old_history, old_opponents, model, 10)
        if digest(old_rows.to_csv(index=False, lineterminator="\n").encode()) != CONTROL_SHA:
            raise ValueError("Week-aware issuance diverged from the archived Week 10 forecast")

        history, past, upcoming, opponents = read_window(INPUTS / stats_name, INPUTS / schedule_name, WEEK, model)
        first_game = upcoming.sort_values(["gameday", "gametime"]).iloc[0]
        kickoff = datetime.fromisoformat(f"{first_game.gameday}T{first_game.gametime}").replace(
            tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
        if cutoff >= kickoff or upcoming[["home_score", "away_score", "result"]].notna().any().any():
            raise ValueError("Target schedule snapshot is not pregame")
        rows = issue_shadow(history, opponents, model, WEEK)
        staged = work / "issued"
        staged.mkdir()
        rows.to_csv(staged / "shadow_week11_forecast.csv", index=False, lineterminator="\n")
        opportunities = player_opportunities(history, rows[rows.forecast.notna()])
        request_file = work / "card_inputs.json"
        request_file.write_text(json.dumps({"season": SEASON, "week": WEEK, "players": opportunities}, allow_nan=False))
        subprocess.run(["node", "--import", "tsx", str(HERE / "weekly-cards.ts"), str(request_file),
                        str(staged / "weekly_player_cards.jsonl")], cwd=REPO, check=True)

        completed = datetime.now(timezone.utc)
        manifest = {
            "season": SEASON, "week": WEEK, "last_feature_week": int(history.week.max()),
            "scope": "local sandbox, pregame snapshot, experimental point forecasts",
            "forecast_repo_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
            "inputs": sources, "history_inputs": str(EVIDENCE.relative_to(REPO).as_posix()) + "/inputs/RAW.sha256",
            "input_cutoff_utc": cutoff.isoformat(), "generated_at_utc": completed.isoformat(),
            "first_week11_game": first_game.game_id, "first_kickoff_utc": kickoff.isoformat(),
            "run_finished_before_kickoff": completed < kickoff, "regular_season_player_weeks": len(history),
            "completed_games_through_week10": len(past), "completed_week10_games": int((past.week == 10).sum()),
            "target_games": len(upcoming), "bye_teams": sorted(set(history.team) - set(opponents)),
            "population": "QB/RB/WR/TE with a 2026 regular-season stat row by Week 10; latest observed team",
            "shadow_model": "as-run-r1/shadow.py predict() with its original 2022-23 fitted parameters",
            "shadow_k": model["k"], "shadow_status_counts": rows.status.value_counts().to_dict(),
            "shadow_scoring": "tiber-generic-full-ppr-v1, 4-point passing TD, -2 per interception",
            "week10_control": {"rows": len(old_rows), "normalized_lf_sha256": CONTROL_SHA,
                               "original_and_week_aware_assembly_both_matched": True},
            "native_route": "POST /api/tiber/weekly/player-card, in-process local Hono app",
            "native_cards_http_200": len(opportunities),
            "native_scoring_note": "The existing xFPG kernel uses -1 per interception despite the v1 card profile label.",
            "limitations": ["No injury, lineup, trade or role-change adjustment", "Opponent identifies a scheduled game only",
                            "Recorded games include zero-stat appearances; this is not a current active roster"],
            "versions": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__},
            "output_sha256": {p.name: digest(p.read_bytes()) for p in staged.iterdir()},
            "runner_sha256": {p.name: digest(p.read_bytes()) for p in (Path(__file__), HERE / "weekly-cards.ts")},
        }
        (staged / "run.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        staged.rename(out)
    print(f"Week {WEEK}: {len(opportunities)} forecasts, {len(rows) - len(opportunities)} bye rows; {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory under an existing parent")
    run(parser.parse_args().output.resolve())
