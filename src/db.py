from datetime import date, timedelta
from pathlib import Path
import sqlite3

from src.config import DB_PATH, HISTORY_DAYS
from src.filter import same_event

def init_db(path=DB_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.execute("""CREATE TABLE IF NOT EXISTS editions (
        edition TEXT PRIMARY KEY, mail_sent INTEGER NOT NULL DEFAULT 0
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS stories (
        edition TEXT, id TEXT, headline TEXT, status TEXT, url TEXT,
        PRIMARY KEY (edition, id)
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS delivery_attempts (
        edition TEXT PRIMARY KEY, token TEXT NOT NULL, state TEXT NOT NULL
    )""")
    conn.commit()
    return conn

def recent(conn, edition):
    cutoff = (date.fromisoformat(edition) - timedelta(days=HISTORY_DAYS)).isoformat()
    return conn.execute(
        "SELECT id, headline, status, url FROM stories WHERE edition >= ? AND edition < ?",
        (cutoff, edition),
    ).fetchall()

def was_covered(story, previous):
    for old_id, headline, status, url in previous:
        same = story.id == old_id or any(s.url == url for s in story.sources) or same_event(story.headline, headline)
        if same and not (status == "developing" and story.status == "confirmed"):
            return True
    return False

def save_edition(conn, digest):
    cutoff = (date.fromisoformat(digest.edition) - timedelta(days=HISTORY_DAYS)).isoformat()
    with conn:
        conn.execute("INSERT OR IGNORE INTO editions(edition) VALUES (?)", (digest.edition,))
        conn.execute("DELETE FROM stories WHERE edition = ?", (digest.edition,))
        conn.executemany("INSERT INTO stories VALUES (?, ?, ?, ?, ?)", [
            (digest.edition, s.id, s.headline, s.status, s.sources[0].url) for s in digest.email_stories()
        ])
        conn.execute("DELETE FROM stories WHERE edition < ?", (cutoff,))
        conn.execute("DELETE FROM editions WHERE edition < ?", (cutoff,))
        conn.execute("DELETE FROM delivery_attempts WHERE edition < ?", (cutoff,))

def mail_sent(conn, edition):
    row = conn.execute("SELECT mail_sent FROM editions WHERE edition = ?", (edition,)).fetchone()
    return bool(row and row[0])

def mark_mailed(conn, edition):
    with conn:
        conn.execute("INSERT OR IGNORE INTO editions(edition) VALUES (?)", (edition,))
        conn.execute("UPDATE editions SET mail_sent = 1 WHERE edition = ?", (edition,))