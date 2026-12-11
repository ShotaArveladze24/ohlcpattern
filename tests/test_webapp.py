"""Tests of the web app's storage and analysis (no network: Yahoo Finance is not called)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "webapp"))

analysis = pytest.importorskip("analysis")
store_mod = pytest.importorskip("store")

SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "VN30F1M_5minutes.csv"


def sample_head(rows: int) -> bytes:
    lines = SAMPLE.read_text(encoding="utf-8").splitlines()[: rows + 1]
    return ("\n".join(lines) + "\n").encode()


def test_csv_columns_any_case():
    raw = sample_head(60).decode().replace("Open,High,Low,Close", "open,HIGH,low,Close").encode()
    df = analysis.frame_from_csv(raw)
    assert list(df.columns[:4]) == ["Open", "High", "Low", "Close"]
    assert len(df) == 60


def test_csv_missing_column():
    with pytest.raises(ValueError, match="Low"):
        analysis.frame_from_csv(b"Date,Open,High,Close\n2020-01-01,1,2,1.5\n")


def test_epoch_milliseconds_become_dates():
    rows = "\n".join(f"{1700000000000 + i * 60000},1,2,0.5,{1 + i % 2}" for i in range(10))
    df = analysis.frame_from_csv(("time,open,high,low,close\n" + rows).encode())
    assert df["Date"][0].startswith("2023-11-14")


def test_analyze_shape():
    df = analysis.frame_from_csv(sample_head(400))
    r = analysis.analyze(df, "full", 300)
    assert len(r["candles"]) == 300 and r["total"] == 400
    for i, names in r["found"]:
        assert 0 <= i < 300 and names and all(n in r["patterns"] for n in names)
    assert all(p["dir"] in ("up", "down", "") for p in r["patterns"].values())


def test_watchlists(tmp_path):
    s = store_mod.Store(tmp_path / "w.db")
    a = s.create_folder("tg:1", "Italian stocks", "stocks")
    b = s.create_folder("tg:1", "Crypto", "crypto")
    s.create_folder("tg:2", "Italian stocks", "stocks")  # another person may use the same name
    with pytest.raises(ValueError):
        s.create_folder("tg:1", "italian STOCKS", "etf")
    assert s.add_item("tg:1", a, "ENI.MI", "Eni S.p.A.", "Milan", "Equity") is True
    assert s.add_item("tg:1", a, "ENI.MI") is False
    s.add_item("tg:1", a, "BTC-USD")
    s.move_item("tg:1", a, "BTC-USD", b)
    mine = {f["name"]: [i["symbol"] for i in f["items"]] for f in s.folders("tg:1")}
    assert mine == {"Italian stocks": ["ENI.MI"], "Crypto": ["BTC-USD"]}
    with pytest.raises(LookupError):  # nobody touches someone else's folders
        s.add_item("tg:2", a, "AAPL")
    s.update_folder("tg:1", b, "Crypto portfolio", "portfolio")
    s.delete_folder("tg:1", a)
    assert [(f["name"], f["kind"]) for f in s.folders("tg:1")] == [("Crypto portfolio", "portfolio")]
    assert [f["name"] for f in s.folders("tg:2")] == ["Italian stocks"]
