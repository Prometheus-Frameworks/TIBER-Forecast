"""Issue or replay the frozen Week 14 partial-week sandbox forecast."""

import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

import pandas as pd

from sandbox.week11 import run as baseline
from sandbox.week12 import run as week12


HERE = Path(__file__).resolve().parent
INPUTS = HERE / "inputs"
ISSUED = HERE / "issued"
WEEK = 14
STATS = "stats_player_week_2026.csv"
SCHEDULE = "games.csv"
FORECAST = "shadow_week14_forecast.csv"
CARDS = "weekly_player_cards.jsonl"
PLAYED = "2026_14_MIN_NE"
DEADLINE = datetime(2026, 12, 13, 18, tzinfo=timezone.utc)


def checked_sources(inputs):
    sources = json.loads((inputs / "sources.json").read_bytes())
    for name in (STATS, SCHEDULE):
        raw = gzip.decompress((inputs / (name + ".gz")).read_bytes())
        if baseline.digest(raw) != sources["files"][name]["sha256"]:
            raise ValueError(f"Input digest mismatch: {inputs.name}/{name}")
    return sources


def controls(work):
    # The archived CLI verifies the retained inputs and its original Week 10 CSV.
    model = baseline.replay_model(work)
    history, _, _, opponents = baseline.read_window(work / STATS, work / SCHEDULE, 10, model)
    week10 = baseline.issue_shadow(history, opponents, model, 10)
    hashes = {"week10_control_sha256": baseline.digest(week10.to_csv(index=False, lineterminator="\n").encode())}
    if hashes["week10_control_sha256"] != baseline.CONTROL_SHA:
        raise ValueError("Week-aware replay differs from the archived Week 10 forecast")

    for week, archive in ((11, baseline.HERE), (12, week12.HERE)):
        checked_sources(archive / "inputs")
        rows, _, _, _ = week12.forecast_window(archive / "inputs", week, model)
        digest = baseline.digest(rows.to_csv(index=False, lineterminator="\n").encode())
        name = f"shadow_week{week}_forecast.csv"
        receipt = json.loads((archive / "issued/run.json").read_bytes())
        archived = (archive / "issued" / name).read_bytes().replace(b"\r\n", b"\n")
        if digest != receipt["output_sha256"][name] or digest != baseline.digest(archived):
            raise ValueError(f"Week {week} replay differs from the issued forecast")
        if model["k"] != receipt.get("k", receipt.get("shadow_k")):
            raise ValueError(f"Frozen k differs from the Week {week} receipt")
        hashes[f"week{week}_control_sha256"] = digest
    return model, hashes


def target_window(model, cutoff):
    stats_path = INPUTS / (STATS + ".gz")
    scope = pd.read_csv(stats_path, usecols=["season", "season_type", "week"])
    if not ((scope.season == baseline.SEASON) & (scope.season_type == "REG")
            & scope.week.between(1, WEEK - 1)).all():
        raise ValueError("The archived player input must contain only 2026 REG weeks 1–13")
    history, past, upcoming, opponents = baseline.read_window(
        stats_path, INPUTS / (SCHEDULE + ".gz"), WEEK, model
    )

    completed = upcoming[upcoming.game_id == PLAYED]
    scores = ["home_score", "away_score", "result"]
    if len(completed) != 1 or completed[scores].isna().any().any():
        raise ValueError("The excluded Thursday game must have a final score")
    thursday = completed.iloc[0]
    if (thursday.away_team, thursday.home_team, thursday.gameday) != ("MIN", "NE", "2026-12-10"):
        raise ValueError("Unexpected Thursday matchup")
    targets = upcoming[upcoming.game_id != PLAYED].sort_values(["gameday", "gametime", "game_id"])
    if len(targets) != 14 or targets[scores].notna().any().any():
        raise ValueError("All 14 remaining target games must have empty scores and results")
    sunday = targets.gameday == "2026-12-13"
    if sunday.sum() != 13 or list(targets.loc[~sunday, "game_id"]) != ["2026_14_PIT_JAX"] or (
        targets.iloc[-1].gameday != "2026-12-14"
    ):
        raise ValueError("Expected 13 Sunday games and Pittsburgh at Jacksonville on Monday")
    first = targets.iloc[0]
    kickoff = datetime.fromisoformat(f"{first.gameday}T{first.gametime}").replace(
        tzinfo=ZoneInfo("America/New_York")
    ).astimezone(timezone.utc)
    if kickoff != DEADLINE or cutoff >= kickoff:
        raise ValueError("First remaining kickoff must be 18:00 UTC Sunday and follow the input cutoff")
    byes = sorted(set(history.team) - set(opponents))
    if byes != ["ARI", "DAL"]:
        raise ValueError(f"Unexpected Week 14 byes: {byes}")

    played_teams = (thursday.away_team, thursday.home_team)
    target_opponents = {team: opp for team, opp in opponents.items() if team not in played_teams}
    rows = baseline.issue_shadow(history, target_opponents, model, WEEK)
    rows.loc[rows.team.isin(played_teams), "status"] = "already_played_no_forecast"
    if not rows.forecast.notna().equals(rows.team.isin(target_opponents)):
        raise ValueError("Forecast coverage differs from the target slate")
    return history, past, targets, rows, byes, kickoff


def compare_replay(staged, hashes):
    receipt = json.loads((ISSUED / "run.json").read_bytes())
    for name in (FORECAST, CARDS):
        if baseline.digest((ISSUED / name).read_bytes()) != receipt["output_sha256"][name]:
            raise ValueError(f"Archived {name} differs from the issuance receipt")
    if hashes[FORECAST] != receipt["output_sha256"][FORECAST]:
        raise ValueError("Replayed CSV differs from the issued Week 14 forecast")

    def cards(path):
        for line in path.read_bytes().splitlines():
            entry = json.loads(line)
            del entry["response"]["data"]["card"]["generated_at"]
            yield entry

    if list(cards(staged / CARDS)) != list(cards(ISSUED / CARDS)):
        raise ValueError("Replayed player cards differ after excluding their generation timestamps")


def require_pregame(when):
    if when >= DEADLINE:
        raise ValueError("The first remaining kickoff has passed. Pregame issuance is closed.")


def run(replay_output=None):
    replay = replay_output is not None
    output = replay_output.resolve() if replay else ISSUED
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    if not replay:
        require_pregame(datetime.now(timezone.utc))
    sources = checked_sources(INPUTS)
    cutoff = max(datetime.fromisoformat(f["download_completed_utc"]) for f in sources["files"].values())
    if cutoff > datetime.now(timezone.utc):
        raise ValueError("Source retrieval time is in the future")
    with TemporaryDirectory(dir=output.parent) as temporary:
        work = Path(temporary)
        model, control_hashes = controls(work)
        history, past, targets, rows, byes, kickoff = target_window(model, cutoff)

        staged = work / "staged"
        staged.mkdir()
        rows.to_csv(staged / FORECAST, index=False, lineterminator="\n")
        opportunities = baseline.player_opportunities(history, rows[rows.forecast.notna()])
        request = work / "card_inputs.json"
        request.write_text(json.dumps({"season": baseline.SEASON, "week": WEEK, "players": opportunities},
                                      allow_nan=False), encoding="utf-8")
        subprocess.run(["node", "--import", "tsx", str(baseline.HERE / "weekly-cards.ts"),
                        str(request), str(staged / CARDS)], cwd=baseline.REPO, check=True)
        hashes = {name: baseline.digest((staged / name).read_bytes()) for name in (FORECAST, CARDS)}
        if replay:
            compare_replay(staged, hashes)
            receipt_name = "replay.json"
            receipt = {
                "mode": "offline replay", "replayed_at_utc": datetime.now(timezone.utc).isoformat(),
                "matches_issued_csv": True, "matches_cards_except_generated_at": True,
                **control_hashes, "output_sha256": hashes,
            }
        else:
            completed = datetime.now(timezone.utc)
            require_pregame(completed)
            receipt_name = "run.json"
            receipt = {
                "season": baseline.SEASON, "week": WEEK, "scope": "local experimental forecast",
                "partial_week": True,
                "partial_week_reason": "Minnesota at New England had already played on Thursday, December 10.",
                "excluded_game_ids": [PLAYED], "week13_issuance": "Never issued; no backfill.",
                "model": "as-run-r1/shadow.py predict()", "k": model["k"],
                "profile": "tiber-generic-full-ppr-v1", "generated_at_utc": completed.isoformat(),
                "sources": sources, "input_cutoff_utc": cutoff.isoformat(),
                "historical_inputs": (baseline.EVIDENCE / "inputs/RAW.sha256").relative_to(baseline.REPO).as_posix(),
                "source_checkout": subprocess.check_output(["git", "rev-parse", "HEAD"],
                                                           cwd=baseline.REPO, text=True).strip(),
                "runner_sha256": baseline.digest(Path(__file__).read_bytes()), **control_hashes,
                "first_game": targets.iloc[0].game_id, "first_kickoff_utc": kickoff.isoformat(),
                "run_finished_before_kickoff": completed < kickoff, "last_feature_week": int(history.week.max()),
                "player_weeks": len(history), "completed_games": len(past),
                "week13_games": int((past.week == WEEK - 1).sum()), "target_games": len(targets),
                "target_game_ids": targets.game_id.tolist(), "bye_teams": byes,
                "status_counts": rows.status.value_counts().to_dict(), "player_rows": len(rows),
                "population": "2026 QB/RB/WR/TE with a recorded game through Week 13, latest observed team",
                "limitations": "No availability, lineup or opponent-strength adjustment",
                "native_cards_http_200": len(opportunities),
                "native_card_note": "The CSV deducts two points per interception. The player-card API deducts one.",
                "output_sha256": hashes,
            }
        (staged / receipt_name).write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n",
                                           encoding="utf-8", newline="\n")
        if not replay:
            require_pregame(datetime.now(timezone.utc))
        staged.rename(output)
    print(f"{'Replayed' if replay else 'Issued'} {len(opportunities)} Week 14 forecasts in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, metavar="OUTPUT", help="Verify the issuance in a fresh directory")
    run(parser.parse_args().replay)
