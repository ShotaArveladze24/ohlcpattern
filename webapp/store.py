"""Watchlists: folders (one per instrument type or portfolio) holding tickers, kept per person in SQLite."""
import sqlite3
import threading
from pathlib import Path

FOLDER_KINDS = {
    "stocks": "📈 Stocks", "etf": "🧺 ETFs", "crypto": "🪙 Crypto", "forex": "💱 Forex", "index": "📊 Indices",
    "futures": "⛽ Futures", "funds": "🏦 Funds", "bonds": "📜 Bonds", "portfolio": "💼 Portfolio", "other": "📁 Other",
}
MAX_FOLDERS = 50
MAX_ITEMS = 200

SCHEMA = """
CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY,
    owner TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'other',
    position INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS folders_owner ON folders(owner);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    folder_id INTEGER NOT NULL REFERENCES folders(id) ON DELETE CASCADE,
    symbol TEXT NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    exchange TEXT NOT NULL DEFAULT '',
    type TEXT NOT NULL DEFAULT '',
    added_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (folder_id, symbol)
);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.lock = threading.Lock()
        with self.conn() as c:
            c.executescript(SCHEMA)

    def conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        return c

    def _folder(self, c, owner: str, folder_id: int):
        row = c.execute("SELECT * FROM folders WHERE id = ? AND owner = ?", (folder_id, owner)).fetchone()
        if not row:
            raise LookupError("This folder does not exist.")
        return row

    @staticmethod
    def _clean_name(name: str) -> str:
        name = " ".join(str(name or "").split())[:60]
        if not name:
            raise ValueError("Give the folder a name.")
        return name

    @staticmethod
    def _clean_kind(kind: str) -> str:
        return kind if kind in FOLDER_KINDS else "other"

    def folders(self, owner: str) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM folders WHERE owner = ? ORDER BY position, id", (owner,)).fetchall()
            out = []
            for f in rows:
                items = c.execute("SELECT symbol, name, exchange, type, added_at FROM items WHERE folder_id = ? "
                                  "ORDER BY symbol", (f["id"],)).fetchall()
                out.append({"id": f["id"], "name": f["name"], "kind": f["kind"],
                            "items": [dict(i) for i in items]})
            return out

    def create_folder(self, owner: str, name: str, kind: str) -> int:
        name, kind = self._clean_name(name), self._clean_kind(kind)
        with self.lock, self.conn() as c:
            if c.execute("SELECT COUNT(*) FROM folders WHERE owner = ?", (owner,)).fetchone()[0] >= MAX_FOLDERS:
                raise ValueError(f"You can have at most {MAX_FOLDERS} folders.")
            if c.execute("SELECT 1 FROM folders WHERE owner = ? AND lower(name) = lower(?)", (owner, name)).fetchone():
                raise ValueError("You already have a folder with this name.")
            pos = c.execute("SELECT COALESCE(MAX(position), -1) + 1 FROM folders WHERE owner = ?",
                            (owner,)).fetchone()[0]
            return c.execute("INSERT INTO folders (owner, name, kind, position) VALUES (?, ?, ?, ?)",
                             (owner, name, kind, pos)).lastrowid

    def update_folder(self, owner: str, folder_id: int, name: str, kind: str) -> None:
        name, kind = self._clean_name(name), self._clean_kind(kind)
        with self.lock, self.conn() as c:
            self._folder(c, owner, folder_id)
            if c.execute("SELECT 1 FROM folders WHERE owner = ? AND lower(name) = lower(?) AND id <> ?",
                         (owner, name, folder_id)).fetchone():
                raise ValueError("You already have a folder with this name.")
            c.execute("UPDATE folders SET name = ?, kind = ? WHERE id = ?", (name, kind, folder_id))

    def delete_folder(self, owner: str, folder_id: int) -> None:
        with self.lock, self.conn() as c:
            self._folder(c, owner, folder_id)
            c.execute("DELETE FROM folders WHERE id = ?", (folder_id,))

    def add_item(self, owner: str, folder_id: int, symbol: str, name: str = "", exchange: str = "",
                 type_: str = "") -> bool:
        """True if added, False if the folder already had it."""
        with self.lock, self.conn() as c:
            self._folder(c, owner, folder_id)
            if c.execute("SELECT COUNT(*) FROM items WHERE folder_id = ?", (folder_id,)).fetchone()[0] >= MAX_ITEMS:
                raise ValueError(f"A folder holds at most {MAX_ITEMS} tickers.")
            cur = c.execute("INSERT OR IGNORE INTO items (folder_id, symbol, name, exchange, type) "
                            "VALUES (?, ?, ?, ?, ?)",
                            (folder_id, symbol, str(name)[:120], str(exchange)[:60], str(type_)[:30]))
            return cur.rowcount == 1

    def remove_item(self, owner: str, folder_id: int, symbol: str) -> None:
        with self.lock, self.conn() as c:
            self._folder(c, owner, folder_id)
            c.execute("DELETE FROM items WHERE folder_id = ? AND symbol = ?", (folder_id, symbol))

    def move_item(self, owner: str, folder_id: int, symbol: str, to_folder: int) -> None:
        with self.lock, self.conn() as c:
            self._folder(c, owner, folder_id)
            self._folder(c, owner, to_folder)
            if c.execute("SELECT 1 FROM items WHERE folder_id = ? AND symbol = ?", (to_folder, symbol)).fetchone():
                c.execute("DELETE FROM items WHERE folder_id = ? AND symbol = ?", (folder_id, symbol))
            else:
                c.execute("UPDATE items SET folder_id = ? WHERE folder_id = ? AND symbol = ?",
                          (to_folder, folder_id, symbol))
