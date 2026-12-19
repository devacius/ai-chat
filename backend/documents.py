"""Session-owned PDF passages and MiniLM vectors on a local persistent volume."""

import hashlib
import json
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import numpy as np

LIFETIME = 24 * 60 * 60


def connect():
    path = Path(os.getenv("AI_CHAT_DB", Path(__file__).parent / ".data/documents.sqlite3"))
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY, owner BLOB NOT NULL, expires INTEGER NOT NULL,
            passages TEXT NOT NULL, vectors BLOB NOT NULL
        )""")
    except sqlite3.Error:
        db.close()
        raise
    return db


def owner_key(token):
    return hashlib.sha256(token.encode()).digest()


def save(token, chunks, vectors):
    file_id = uuid4().hex
    now = int(time.time())
    matrix = np.asarray(vectors, dtype="<f4")
    if matrix.ndim != 2 or matrix.shape[0] != len(chunks) or not matrix.size:
        raise ValueError("Expected one embedding per passage")
    with closing(connect()) as db, db:
        db.execute("DELETE FROM documents WHERE expires <= ?", (now,))
        db.execute("INSERT INTO documents VALUES (?, ?, ?, ?, ?)", (
            file_id, owner_key(token), now + LIFETIME, json.dumps(chunks), matrix.tobytes()
        ))
    return file_id


def load(token, file_id):
    with closing(connect()) as db:
        row = db.execute(
            "SELECT passages, vectors FROM documents WHERE id=? AND owner=? AND expires>?",
            (file_id, owner_key(token), int(time.time())),
        ).fetchone()
    if row is None:
        return None
    chunks = json.loads(row[0])
    return chunks, np.frombuffer(row[1], dtype="<f4").reshape(len(chunks), -1)
