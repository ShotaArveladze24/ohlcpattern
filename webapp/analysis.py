"""Turns price data (a CSV upload or a Yahoo Finance series) into candles and the patterns ohlcpattern finds."""
import io
import threading

import pandas as pd

from ohlcpattern.candlestick import CandlestickPatterns

KINDS = {"full": "All patterns", "reversal": "Reversal", "continue": "Continuation"}
MAX_CANDLES = 3000
DATE_COLUMNS = ("date", "datetime", "time", "timestamp", "open time", "open_time", "day")
WORK = threading.Semaphore(1)  # one analysis at a time: the Pi has few cores


def frame_from_csv(raw: bytes) -> pd.DataFrame:
    """Open, High, Low, Close (+ Volume, Date) from a CSV, whatever the case of its column names."""
    try:
        df = pd.read_csv(io.BytesIO(raw), sep=None, engine="python")
    except Exception as e:  # pandas raises many kinds
        raise ValueError(f"This file could not be read as CSV ({e.__class__.__name__}).") from None
    cols = {str(c).strip().lower(): c for c in df.columns}
    missing = [n for n in ("open", "high", "low", "close") if n not in cols]
    if missing:
        raise ValueError("The file needs the columns Open, High, Low and Close (missing: "
                         + ", ".join(m.capitalize() for m in missing) + ").")
    out = pd.DataFrame({n.capitalize(): pd.to_numeric(df[cols[n]], errors="coerce")
                        for n in ("open", "high", "low", "close")})
    if "volume" in cols:
        out["Volume"] = pd.to_numeric(df[cols["volume"]], errors="coerce")
    date_col = next((cols[n] for n in DATE_COLUMNS if n in cols), None)
    if date_col is not None:
        dates = df[date_col]
        if pd.api.types.is_numeric_dtype(dates):  # epoch seconds or milliseconds (Binance exports)
            unit = "ms" if dates.dropna().abs().median() > 1e11 else "s"
            dates = pd.to_datetime(dates, unit=unit, errors="coerce").dt.strftime("%Y-%m-%d %H:%M")
        out["Date"] = dates.astype(str)
    else:
        out["Date"] = [str(i + 1) for i in range(len(out))]
    return clean(out)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    out = df.dropna(subset=["Open", "High", "Low", "Close"]).reset_index(drop=True)
    if len(out) < 6:
        raise ValueError("There are fewer than 6 usable candles.")
    return out


def direction(name: str) -> str:
    if any(w in name for w in ("bullish", "rising", "morning", "bottom")):
        return "up"
    if any(w in name for w in ("bearish", "falling", "evening", "dark", "top")):
        return "down"
    return ""


def label(name: str) -> str:
    name = name[3:] if name.startswith("is_") else name
    return name.replace("_", " ").capitalize()


def analyze(df: pd.DataFrame, kind: str, last: int) -> dict:
    """{candles: [[date, o, h, l, c, candle shape]], found: [[index, [pattern…]]], patterns: {name: info}, total}"""
    kind = kind if kind in KINDS else "full"
    last = max(20, min(MAX_CANDLES, int(last)))
    total = len(df)
    df = df.tail(last).reset_index(drop=True)
    finder = CandlestickPatterns(df[["Date", "Open", "High", "Low", "Close"]])
    finder._add(kind)
    with WORK:
        result = finder.pattern_modeling()
    candles, found, counts = [], [], {}
    for i, row in enumerate(result.itertuples(index=False)):
        candles.append([row.Date, float(row.Open), float(row.High), float(row.Low), float(row.Close),
                        str(row.candlestick or "")])
        names = [n.strip() for n in str(row.model or "").split(",") if n.strip()]
        if names:
            found.append([i, names])
            for n in names:
                counts[n] = counts.get(n, 0) + 1
    patterns = {n: {"label": label(n), "dir": direction(n), "count": c}
                for n, c in sorted(counts.items(), key=lambda kv: -kv[1])}
    return {"candles": candles, "found": found, "patterns": patterns, "total": total, "kind": kind}
