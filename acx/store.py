"""Transaction-scoped, workspace-isolated SQLite repository."""

import hashlib
import json
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


class Store:
    def __init__(self, db, workspace):
        self.db = db
        self.workspace = workspace

    def all(self, kind):
        rows = self.db.execute(
            "SELECT data FROM records WHERE workspace=? AND kind=? ORDER BY rowid DESC",
            (self.workspace, kind),
        )
        return [json.loads(row[0]) for row in rows]

    def get(self, kind, key):
        row = self.db.execute(
            "SELECT data FROM records WHERE workspace=? AND kind=? AND id=?",
            (self.workspace, kind, key),
        ).fetchone()
        if not row:
            raise ValueError("记录不存在或当前工作空间无权访问")
        return json.loads(row[0])

    def put(self, kind, fields, key=None):
        key = key or secrets.token_hex(8)
        item = {**fields, "id": key, "updated": now()}
        self.db.execute(
            "INSERT INTO records VALUES(?,?,?,?) ON CONFLICT(workspace,kind,id) DO UPDATE SET data=excluded.data",
            (self.workspace, kind, key, json.dumps(item, ensure_ascii=False)),
        )
        return item

    def remove(self, kind, key):
        self.get(kind, key)
        self.db.execute(
            "DELETE FROM records WHERE workspace=? AND kind=? AND id=?",
            (self.workspace, kind, key),
        )

    def log(self, message):
        self.put("logs", {"name": message})

    def config(self, group):
        return next((x for x in self.all("settings") if x["id"] == group), {})


def token_hash(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Database:
    def __init__(self, folder):
        self.folder = Path(folder).expanduser()
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.path = self.folder / "acx.sqlite3"
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS records(workspace TEXT, kind TEXT, id TEXT, data TEXT NOT NULL,
                    PRIMARY KEY(workspace,kind,id));
                CREATE TABLE IF NOT EXISTS access(token TEXT PRIMARY KEY, workspace TEXT, adapter TEXT, scopes TEXT);
            """)
        if os.name != "nt":
            os.chmod(self.path, 0o600)

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        try:
            with db:
                yield db
        finally:
            db.close()
