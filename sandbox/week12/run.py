"""Issue the 2026 Week 12 sandbox forecasts using the frozen weekly model."""

import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from sandbox.week11 import run as baseline


HERE = Path(__file__).resolve().parent
WEEK = 12
FORECAST = "shadow_week12_forecast.csv"
CARDS = "weekly_player_cards.jsonl"


def forecast_window(inputs, week, model):
    history, past, upcoming, opponents = baseline.read_window(
        inputs / "stats_player_week_2026.csv.gz", inputs / "games.csv.gz", week, model
    )
    rows = baseline.issue_shadow(history, opponents, model, week)
    return rows, history, past, upcoming


def issue(output):
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    inputs = HERE / "inputs"
    sources = json.loads((inputs / "sources.json").read_bytes())
    for filename in ("stats_player_week_2026.csv", "games.csv"):
        raw = gzip.decompress((inputs / (filename + ".gz")).read_bytes())
        if baseline.digest(raw) != sources["files"][filename]["sha256"]:
            raise ValueError(f"Input digest mismatch: {filename}")
    cutoff = max(datetime.fromisoformat(f["download_completed_utc"]) for f in sources["files"].values())

    with TemporaryDirectory(dir=output.parent) as scratch:
        work = Path(scratch)
        model = baseline.replay_model(work)
        previous, _, _, _ = forecast_window(baseline.HERE / "inputs", 11, model)
        prior_bytes = previous.to_csv(index=False, lineterminator="\n").encode()
        previous_receipt = json.loads((baseline.HERE / "issued/run.json").read_bytes())
        if baseline.digest(prior_bytes) != previous_receipt["output_sha256"]["shadow_week11_forecast.csv"]:
            raise ValueError("Week 11 replay differs from the issued forecast")

        rows, history, past, games = forecast_window(inputs, WEEK, model)
        first = games.sort_values(["gameday", "gametime"]).iloc[0]
        kickoff = datetime.fromisoformat(f"{first.gameday}T{first.gametime}").replace(
            tzinfo=ZoneInfo("America/New_York")).astimezone(timezone.utc)
        if cutoff >= kickoff or games[["home_score", "away_score", "result"]].notna().any().any():
            raise ValueError("Week 12 inputs must predate kickoff and contain no target scores")

        staged = work / "issued"
        staged.mkdir()
        rows.to_csv(staged / FORECAST, index=False, lineterminator="\n")
        opportunities = baseline.player_opportunities(history, rows[rows.forecast.notna()])
        request = work / "card_inputs.json"
        request.write_text(json.dumps({"season": baseline.SEASON, "week": WEEK, "players": opportunities},
                                      allow_nan=False), encoding="utf-8")
        subprocess.run(["node", "--import", "tsx", str(baseline.HERE / "weekly-cards.ts"),
                        str(request), str(staged / CARDS)], cwd=baseline.REPO, check=True)

        completed = datetime.now(timezone.utc)
        receipt = {
            "season": baseline.SEASON, "week": WEEK, "scope": "local experimental forecast",
            "model": "as-run-r1/shadow.py predict()", "k": model["k"],
            "profile": "tiber-generic-full-ppr-v1", "generated_at_utc": completed.isoformat(),
            "sources": sources, "input_cutoff_utc": cutoff.isoformat(),
            "historical_inputs": str((baseline.EVIDENCE / "inputs/RAW.sha256").relative_to(baseline.REPO).as_posix()),
            "source_checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True,
                                                       cwd=baseline.REPO).strip(),
            "runner_sha256": baseline.digest(Path(__file__).read_bytes()),
            "week10_control_sha256": baseline.CONTROL_SHA, "week11_control_sha256": baseline.digest(prior_bytes),
            "first_game": first.game_id, "first_kickoff_utc": kickoff.isoformat(),
            "run_finished_before_kickoff": completed < kickoff, "last_feature_week": int(history.week.max()),
            "player_weeks": len(history), "completed_games": len(past),
            "week11_games": int((past.week == WEEK - 1).sum()), "target_games": len(games),
            "bye_teams": sorted(set(history.team) - set(games.home_team) - set(games.away_team)),
            "status_counts": rows.status.value_counts().to_dict(), "player_rows": len(rows),
            "population": "2026 QB/RB/WR/TE with a recorded game through Week 11, latest observed team",
            "limitations": "No availability, lineup or opponent-strength adjustment",
            "native_cards_http_200": len(opportunities),
            "native_card_note": "Separate xFPG kernel deducts one point per interception despite full-PPR profile label. The CSV deducts two.",
            "output_sha256": {name: baseline.digest((staged / name).read_bytes()) for name in (FORECAST, CARDS)},
        }
        (staged / "run.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
        staged.rename(output)
    print(f"Issued {len(opportunities)} Week 12 forecasts in {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=HERE / "issued")
    issue(parser.parse_args().output.resolve())
