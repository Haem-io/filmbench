"""Offline smoke test for the microscope, adapter, scoring and local history."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from demo import run, Ledger
from benchlab.engine import config, evaluate, RunError



def reject(fn):
    try:
        fn()
    except RunError:
        return
    raise AssertionError("Expected rejection")


with TemporaryDirectory() as tmp:
    path = Path(tmp) / "test.sqlite3"
    for budget in (1, 2):
        row = run(path, budget)
        assert row["stats"]["demo"] == dict(n=4, positive=3, reached=3, hit=3,
                                             other=0, zooms=3 + budget)
        assert len(row["events"]) == 4 and row["done"] == 4
    with patch("demo.Adapter.ask", side_effect=["A", "Yes"] * 4):
        row = run(path, model="mock")
    assert row["stats"]["demo"]["other"] == 3
    with patch("demo.Adapter.ask", side_effect=RunError("invalid")):
        reject(lambda: run(path, model="broken"))
    assert [r["state"] for r in Ledger(path).history()] == ["failed"] + ["complete"] * 3
    reject(lambda: evaluate([], [["A", False], ["A", True]], 2))
    reject(lambda: config(dict(kind="local",track="film",budget=1)))
print("Synthetic navigation, scoring and disposable history passed.")
