"""FilmBench synthetic runner. No research inputs, credentials or cloud calls."""
import argparse
import os
from pathlib import Path
import time

import numpy as np

from bench import Ledger
from benchlab.engine import cases, config, evaluate, examine, field, summary
from benchlab.providers import Adapter

DB = Path(__file__).resolve().parent / "cache/demo/scores.sqlite3"


def colour_reader(image, prompt, choices):
    """A transparent positive control tailored to the synthetic disk colour."""
    purple = np.all(np.asarray(image) == [72, 33, 130], axis=2)
    if "Yes" in choices:
        return "Yes" if purple.any() else "No"
    counts = purple.reshape(2, 320, 2, 320).sum(axis=(1, 3)).ravel()
    return max(choices, key=lambda c: counts["ABCD".index(c)])


def run(path, budget=1, model=None, port=1234):
    # Record the synthetic engine hash.
    cfg = config(dict(kind="local", track="demo", model=model or "disk-control",
                      budget=budget), port=port)
    cfg["protocol"] += "-synthetic"
    if model is None:
        cfg.update(kind="control", port=None)
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(path)
    rid = ledger.create(cfg)
    start = time.monotonic()
    try:
        ask = Adapter("local", model, port, synthetic=True).ask if model else colour_reader
        events = []
        for camera, index in cases("demo"):
            image, boxes = field(None, camera, index)
            steps = examine(ask, image, budget, True)
            events.append(dict(camera=camera, index=index, steps=steps,
                               score=evaluate(boxes, steps, budget)))
            ledger.update(rid, len(events))
        ledger.finish(rid, dict(events=events, stats=summary(events)),
                      elapsed=time.monotonic() - start)
    except Exception:
        ledger.finish(rid, error="Synthetic run failed")
        raise
    return ledger.history(rid)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Model ID on a loopback vision endpoint")
    parser.add_argument("--port", type=int, default=1234)
    parser.add_argument("--budget", type=int, choices=[1, 2], default=1)
    parser.add_argument("--scores", action="store_true", help="Show history only")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Invalid port")
    os.umask(0o077)
    if not args.scores:
        run(DB, args.budget, args.model, args.port)
    if not DB.exists():
        print("No synthetic runs yet.")
        return
    print("Synthetic only | ID | reader | budget | hits/positive | false alarms | zooms")
    for row in Ledger(DB).history():
        if row["state"] == "complete":
            cfg, s = row["config"], row["stats"]["demo"]
            print("demo", row["id"], cfg["model"], cfg["budget"],
                  f'{s["hit"]}/{s["positive"]}', s["other"], s["zooms"], sep=" | ")


if __name__ == "__main__":
    main()
