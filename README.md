# 📈 ohlcpattern

> **This fork adds a web app** (`webapp/`): search a ticker on Yahoo Finance, download its historical prices,
> see the candlestick patterns ohlcpattern finds on a chart, and keep watchlists in folders (one per instrument type
> or portfolio). See [Web app](#-web-app) below. The library itself is unchanged.

**ohlcpattern** is a modern, high-performance Python library for detecting candlestick patterns in financial data. Built with `pandas` and designed for speed and ease of use, it helps traders and quantitative analysts model and identify over 40+ different market signals.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.8+](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![Linting: Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

---

## ✨ Key Features

- 🚀 **Fast Pattern Detection**: Optimized with `pandas` for handling large historical datasets.
- 🧩 **Comprehensive Coverage**: Support for 40+ single, double, and triple candlestick patterns.
- 🛠️ **Modern Package Structure**: Uses `src` layout and `pyproject.toml` for standard installation.
- 🧪 **Test-Driven Development**: High reliability with `pytest` integration.
- 🧹 **Clean Code**: Linted and formatted with `ruff` for maximum readability.

---

## 📦 Installation

To install the library with `pip`:

```bash
pip install ohlcpattern
```

To install the library with `uv`:

```bash
uv sync
```

For development, install with optional dependencies using `pip`:

```bash
git clone https://github.com/yourusername/ohlcpattern.git
cd ohlcpattern
pip install -e ".[dev]"
```

Or use `uv`:

```bash
git clone https://github.com/yourusername/ohlcpattern.git
cd ohlcpattern
uv sync --extra dev
```

---

## 🚀 Quick Start

Ensure your `pandas` DataFrame contains the standard `Open`, `High`, `Low`, and `Close` columns.

```python
import pandas as pd
from ohlcpattern.candlestick import CandlestickPatterns

# 1. Load your dataset
df = pd.read_csv('market_data.csv', index_col='Date', parse_dates=True)

# 2. Initialize pattern detector
csp = CandlestickPatterns(df)

# 3. Add detection categories (reversal, continue, or full)
csp._add('reversal')

# 4. Generate modeling result
modeling_data = csp.pattern_modeling()

# 5. Filter for detected patterns
detected = modeling_data[modeling_data.model != '']
print(detected[['Open', 'High', 'Low', 'Close', 'model']])
```

---

## 🖥️ CLI

The package exposes a command-line interface named `ohlcpattern`.

```bash
ohlcpattern --help
ohlcpattern --version
ohlcpattern extract market_data.csv --output patterns.csv
ohlcpattern extract --help
```

If you prefer running it through `uv`:

```bash
uv run ohlcpattern --help
uv run ohlcpattern --version
uv run ohlcpattern extract market_data.csv --output patterns.csv
uv run ohlcpattern extract --help
```

The `extract` command expects a CSV file with `Open`, `High`, `Low`, and `Close` columns. If `--output` is omitted, it prints a preview of detected patterns to the terminal.

---

## 🕯️ Supported Patterns

We support a wide variety of patterns across multiple categories:

### Reversal Patterns
| Bullish | Bearish |
| :--- | :--- |
| Hammer | Shooting Star |
| Inverted Hammer | Hanging Man |
| Bullish Engulfing | Bearish Engulfing |
| Morning Star | Evening Star |
| Piercing Pattern | Dark Cloud Cover |
| Bullish Harami | Bearish Harami |
| Tweezers Bottom | Tweezers Top |

### Continuation Patterns
- **Gaps**: Bullish Gap, Bearish Gap
- **Advanced**: Rising/Falling Three Methods, Fair Value Gaps (FVG)
- **Lines**: Separating Lines, Neck Patterns

---

## 🛠️ Development

We use `ruff` and `pytest` for quality insurance.

### Running Tests
```bash
uv run pytest src tests
```

### Linting & Formatting
```bash
uv run ruff check src
uv run ruff format src
```

---

## 📄 License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for more details.

---

---

## 🌐 Web app

`webapp/` is a small web app on top of the library (Python standard library server + pandas + yfinance):

- **Analyze**: search a ticker on Yahoo Finance (stocks, ETFs, indices, crypto, forex, futures), choose the period and
  the interval (1 day to 5 minutes), and get a candlestick chart with the patterns found (▲ bullish, ▼ bearish), the
  list of candles with a pattern, and CSV downloads of the price series and of the patterns. The bundled sample and
  your own CSV files work too.
- **Watchlists**: folders of tickers, one per instrument type (📈 stocks, 🧺 ETFs, 🪙 crypto, 💱 forex…) or per
  portfolio, with the last close and the day's change. Add, move and remove tickers, rename and delete folders.
- **Guide**: the pattern cheat sheets of the library.

```bash
python -m venv .venv && .venv/bin/pip install -r webapp/requirements.txt
.venv/bin/python webapp/serve.py            # http://127.0.0.1:8006
```

Watchlists are kept in `data/webapp.db` (SQLite). The pages are in English, Italian or Spanish
(`webapp/i18n.py`, `webapp/locales/`): the language chosen in the hub, else the browser's. The app listens on 127.0.0.1 only. It was written to run behind
Pineapple Hub on a Raspberry Pi: with `HUB_SECRET` in `.env`, it answers only requests carrying it in `X-Hub-Secret`
and keeps one set of watchlists per person (`X-Hub-User`). Prices come from Yahoo Finance through
[yfinance](https://github.com/ranaroussi/yfinance), for personal use, subject to Yahoo's terms.

