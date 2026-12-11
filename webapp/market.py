"""Yahoo Finance through yfinance: ticker search, historical prices and last quotes, with small caches.

yfinance imitates a browser (curl_cffi), which Yahoo needs: plain HTTP clients get "429 Too Many Requests".
"""
import re
import threading
import time

import pandas as pd
import yfinance as yf

PERIODS = {"5d": 5, "1mo": 31, "3mo": 92, "6mo": 183, "ytd": 366, "1y": 366, "2y": 731, "5y": 1827,
           "10y": 3653, "max": 10**6}
INTERVALS = {"1d": None, "1wk": None, "1mo": None, "1h": 730, "30m": 60, "15m": 60, "5m": 60}
INTRADAY = {"1h", "30m", "15m", "5m"}
SYMBOL = re.compile(r"^[A-Za-z0-9.\-=^_&]{1,24}$")

_lock = threading.Lock()  # one call to Yahoo at a time: gentle on its rate limits
_cache: dict = {}


def _cached(key, seconds: float, make):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < seconds:
        return hit[1]
    with _lock:
        hit = _cache.get(key)
        if hit and time.time() - hit[0] < seconds:
            return hit[1]
        value = make()
    _cache[key] = (time.time(), value)
    if len(_cache) > 500:  # forget the oldest
        for k in sorted(_cache, key=lambda k: _cache[k][0])[:100]:
            _cache.pop(k, None)
    return value


def check_symbol(symbol: str) -> str:
    symbol = (symbol or "").strip().upper()
    if not SYMBOL.match(symbol):
        raise ValueError("That is not a valid ticker symbol.")
    return symbol


def check_range(period: str, interval: str) -> tuple[str, str]:
    if period not in PERIODS:
        raise ValueError("Unknown period.")
    if interval not in INTERVALS:
        raise ValueError("Unknown interval.")
    limit = INTERVALS[interval]
    if limit and PERIODS[period] > limit:
        raise ValueError(f"Yahoo keeps {interval} candles only for the last {limit} days: "
                         f"choose a shorter period or a longer interval.")
    return period, interval


def search(query: str) -> list[dict]:
    query = (query or "").strip()[:60]
    if len(query) < 1:
        return []

    def make():
        found = yf.Search(query, max_results=12, news_count=0, lists_count=0, include_research=False).quotes
        out = []
        for q in found:
            if not q.get("symbol"):
                continue
            out.append({"symbol": q["symbol"], "name": q.get("longname") or q.get("shortname") or q["symbol"],
                        "exchange": q.get("exchDisp") or q.get("exchange") or "",
                        "type": q.get("typeDisp") or (q.get("quoteType") or "").title()})
        return out

    return _cached(("search", query.lower()), 600, make)


def history(symbol: str, period: str, interval: str) -> tuple[pd.DataFrame, dict]:
    """(Date, Open, High, Low, Close, Adj Close, Volume) and {symbol, currency, name, exchange, timezone}."""
    symbol = check_symbol(symbol)
    period, interval = check_range(period, interval)

    def make():
        t = yf.Ticker(symbol)
        h = t.history(period=period, interval=interval, auto_adjust=False, actions=False)
        try:
            meta = t.history_metadata or {}
        except Exception:
            meta = {}
        return h, meta

    h, meta = _cached(("history", symbol, period, interval), 300, make)
    if h is None or h.empty:
        raise ValueError(f"Yahoo Finance has no {interval} prices for {symbol} over {period}.")
    fmt = "%Y-%m-%d %H:%M" if interval in INTRADAY else "%Y-%m-%d"
    df = pd.DataFrame({
        "Date": [d.strftime(fmt) for d in h.index],
        "Open": h["Open"].astype(float).values, "High": h["High"].astype(float).values,
        "Low": h["Low"].astype(float).values, "Close": h["Close"].astype(float).values,
    })
    if "Adj Close" in h:
        df["Adj Close"] = h["Adj Close"].astype(float).values
    if "Volume" in h:
        df["Volume"] = h["Volume"].fillna(0).astype("int64").values
    df = df.dropna(subset=["Open", "High", "Low", "Close"]).reset_index(drop=True)
    info = {"symbol": symbol, "currency": meta.get("currency") or "",
            "name": meta.get("longName") or meta.get("shortName") or symbol,
            "exchange": meta.get("fullExchangeName") or meta.get("exchangeName") or "",
            "timezone": meta.get("exchangeTimezoneName") or "", "period": period, "interval": interval}
    return df, info


def quotes(symbols: list[str]) -> dict:
    """{symbol: {price, change, change_pct, date}} from the last two daily closes (cached one minute)."""
    symbols = sorted({check_symbol(s) for s in symbols if s})[:100]
    out, missing = {}, []
    for s in symbols:
        hit = _cache.get(("quote", s))
        if hit and time.time() - hit[0] < 60:
            out[s] = hit[1]
        else:
            missing.append(s)
    if missing:
        with _lock:
            data = yf.download(missing, period="5d", interval="1d", group_by="ticker", auto_adjust=False,
                               progress=False, threads=True)
        for s in missing:
            q = None
            try:
                closes = (data[s]["Close"] if len(missing) > 1 or isinstance(data.columns, pd.MultiIndex)
                          else data["Close"]).dropna()
                if isinstance(closes, pd.DataFrame):
                    closes = closes.iloc[:, 0]
                if len(closes):
                    price = float(closes.iloc[-1])
                    prev = float(closes.iloc[-2]) if len(closes) > 1 else None
                    q = {"price": price, "date": closes.index[-1].strftime("%Y-%m-%d"),
                         "change": None if prev is None else price - prev,
                         "change_pct": None if not prev else (price - prev) / prev * 100}
            except (KeyError, IndexError, TypeError):
                q = None
            _cache[("quote", s)] = (time.time(), q)
            out[s] = q
    return out
