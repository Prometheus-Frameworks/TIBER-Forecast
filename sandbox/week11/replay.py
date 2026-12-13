"""Verify and replay the November 19 Week 11 issuance without fetching new data."""

import argparse
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run as as_issued


HERE = Path(__file__).resolve().parent
ISSUED = HERE / "issued"
RECEIPT_SHA256 = "8cf07859ad4726d791a7a1203bb66c9e798be1be01182345c1cdffcc85e9eaf1"
FORECAST = "shadow_week11_forecast.csv"
CARDS = "weekly_player_cards.jsonl"


def check_digest(path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")


def card_records(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            record = json.loads(line)
            card = record["response"]["data"]["card"]
            timestamp = datetime.fromisoformat(card.pop("generated_at"))
            if timestamp.tzinfo is None:
                raise ValueError(f"Missing timestamp offset for {card['player_id']}")
            # Keep every other field, type and array element in the comparison.
            yield json.dumps(record, sort_keys=True, allow_nan=False)


def verify_replay(directory, receipt):
    check_digest(directory / FORECAST, receipt["output_sha256"][FORECAST])
    count = 0
    for expected, actual in zip(card_records(ISSUED / CARDS), card_records(directory / CARDS), strict=True):
        count += 1
        if actual != expected:
            raise ValueError(f"Player-card request or response differs at row {count}")
    if count != receipt["native_cards_http_200"]:
        raise ValueError(f"Unexpected number of cards: {count}")

    replay = json.loads((directory / "run.json").read_bytes())
    # Each replay has its own clock, checkout, dependencies and timestamped JSONL.
    execution_fields = {"generated_at_utc", "run_finished_before_kickoff", "forecast_repo_head",
                        "versions", "output_sha256"}
    expected_metadata = {k: v for k, v in receipt.items() if k not in execution_fields}
    actual_metadata = {k: v for k, v in replay.items() if k not in execution_fields}
    if expected_metadata != actual_metadata:
        raise ValueError("Forecast metadata differs from the issued run")
    before_kickoff = datetime.fromisoformat(replay["generated_at_utc"]) < datetime.fromisoformat(replay["first_kickoff_utc"])
    if replay["run_finished_before_kickoff"] != before_kickoff:
        raise ValueError("Replay timing disagrees with its generation timestamp")
    for name in (FORECAST, CARDS):
        check_digest(directory / name, replay["output_sha256"][name])


def replay_week11(output):
    check_digest(ISSUED / "run.json", RECEIPT_SHA256)
    receipt = json.loads((ISSUED / "run.json").read_bytes())
    for name in (FORECAST, CARDS):
        check_digest(ISSUED / name, receipt["output_sha256"][name])
    for name in ("run.py", "weekly-cards.ts"):
        check_digest(HERE / name, receipt["runner_sha256"][name])

    sources = HERE / "inputs" / "sources.json"
    if json.loads(sources.read_bytes()) != receipt["inputs"]:
        raise ValueError("Input metadata differs from the issued run")
    if output is not None and output.exists():
        raise FileExistsError(f"Choose a new replay directory: {output}")

    with TemporaryDirectory(dir=output.parent if output is not None else None) as scratch:
        work = Path(scratch)
        inputs = work / "inputs"
        inputs.mkdir()
        shutil.copyfile(sources, inputs / sources.name)
        for name in ("games.csv", "stats_player_week_2026.csv"):
            raw = gzip.decompress((HERE / "inputs" / (name + ".gz")).read_bytes())
            (inputs / name).write_bytes(raw)
        # Bind only the location of the raw snapshots. The original runner
        # verifies their digests before reading any rows or calling either model.
        generated = work / "generated"
        with patch.object(as_issued, "INPUTS", inputs):
            as_issued.run(generated)
        verify_replay(generated, receipt)
        if output is not None:
            generated.rename(output)
    print("Verified the 559-row Week 10 control, the full Week 11 CSV and all 470 player-card records.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Keep the verified replay in a new directory")
    args = parser.parse_args()
    replay_week11(args.output.resolve() if args.output is not None else None)
