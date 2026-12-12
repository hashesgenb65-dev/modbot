import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent / "data" / "warnings.db"


class WarningStore:
    """Small SQLite store for member warnings, scoped per server."""

    def __init__(self, path=DEFAULT_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS warnings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
                    moderator_id INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_warnings_user ON warnings (guild_id, user_id)"
            )

    def _connect(self):
        return sqlite3.connect(self.path)

    def add(self, guild_id, user_id, moderator_id, reason):
        """Store a warning and return the member's total warning count."""
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO warnings (guild_id, user_id, moderator_id, reason, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (guild_id, user_id, moderator_id, reason, now),
            )
            row = db.execute(
                "SELECT COUNT(*) FROM warnings WHERE guild_id = ? AND user_id = ?",
                (guild_id, user_id),
            ).fetchone()
        return row[0]

    def list(self, guild_id, user_id):
        """Return (id, moderator_id, reason, created_at) rows, newest first."""
        with closing(self._connect()) as db:
            return db.execute(
                "SELECT id, moderator_id, reason, created_at FROM warnings "
                "WHERE guild_id = ? AND user_id = ? ORDER BY id DESC",
                (guild_id, user_id),
            ).fetchall()

    def remove(self, guild_id, warning_id):
        """Delete one warning in this server. Returns True if it existed."""
        with closing(self._connect()) as db, db:
            cur = db.execute(
                "DELETE FROM warnings WHERE guild_id = ? AND id = ?",
                (guild_id, warning_id),
            )
            return cur.rowcount > 0

    def clear(self, guild_id, user_id):
        """Delete all of a member's warnings. Returns how many were removed."""
        with closing(self._connect()) as db, db:
            cur = db.execute(
                "DELETE FROM warnings WHERE guild_id = ? AND user_id = ?",
                (guild_id, user_id),
            )
            return cur.rowcount
