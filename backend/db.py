"""SQLite kayıtları: şema, ekleme, okuma."""
import sqlite3

DB = "runs/detections.db"


def open_db(path=DB):
    db = sqlite3.connect(path)
    # area: kutu/kare, vlm_level: 0 none / 1 minor / 2 major, source: video | citizen
    db.execute("""CREATE TABLE IF NOT EXISTS detections (
        video TEXT, track_id INT, cls TEXT, conf REAL, frames INT, t_sec REAL,
        lat REAL, lon REAL, area REAL, crop TEXT, vlm_level INT,
        source TEXT DEFAULT 'video', device TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")
    return db


def insert(db, **row):
    db.execute(f"INSERT INTO detections ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))


def fetch(where, args=(), path=DB):
    """Koşula uyan kayıtlar, sözlük olarak. where sabit metin olmalı; kullanıcı girdisi yalnızca args ile verilir."""
    db = open_db(path)
    db.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in db.execute(f"SELECT rowid AS id, * FROM detections WHERE {where}", args)]
    finally:
        db.close()
