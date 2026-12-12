"""
Relational data-access layer (SQLite).
All writes go through parameterised queries; all business rules that can be
expressed declaratively live in the schema (CHECKs, FKs, triggers).
"""
from __future__ import annotations

import hashlib
import hmac
import math
import os
import sqlite3
from pathlib import Path

import pandas as pd

from catalog import GENRE_BONUS, MOOD_TARGETS, SONGS
from emotion import EMOJI, EMOTIONS

ROOT = Path(__file__).resolve().parent
SCHEMA = ROOT / "schema.sql"

EMOTION_META = {  # name: (valence -1..1, arousal 0..1)
    "happy": (0.8, 0.6), "sad": (-0.7, 0.2), "stressed": (-0.5, 0.8),
    "angry": (-0.7, 0.9), "relaxed": (0.6, 0.15), "energetic": (0.6, 0.95),
    "neutral": (0.0, 0.4),
}


# ---------------------------------------------------------------- passwords
def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, digest_hex = stored.split("$")
    check = hash_password(password, bytes.fromhex(salt_hex)).split("$")[1]
    return hmac.compare_digest(check, digest_hex)


class MoodLoopDB:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._migrate()
        self.conn.executescript(SCHEMA.read_text())
        self._seed_catalogue()

    def _migrate(self) -> None:
        """Upgrade databases created before the role column existed."""
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(users)")]
        if cols and "role" not in cols:
            with self.conn:
                self.conn.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'user' "
                                  "CHECK (role IN ('user', 'admin'))")

    def ensure_admin(self) -> None:
        """Create the administrator account once (password from ADMIN_PASSWORD, default admin123)."""
        if self.one("SELECT COUNT(*) FROM users WHERE role = 'admin'"):
            return
        self.create_user("admin", "Administrator", "admin@moodloop.app",
                         os.environ.get("ADMIN_PASSWORD", "admin123"), role="admin")

    # ------------------------------------------------------------ helpers
    def q(self, sql: str, params: tuple | dict = ()) -> pd.DataFrame:
        return pd.read_sql_query(sql, self.conn, params=params)

    def one(self, sql: str, params: tuple = ()):
        row = self.conn.execute(sql, params).fetchone()
        return row[0] if row else None

    def _id(self, table: str, name: str) -> int:
        key = {"emotions": "emotion_id", "genres": "genre_id",
               "languages": "language_id", "artists": "artist_id"}[table]
        if table != "emotions":
            self.conn.execute(f"INSERT OR IGNORE INTO {table}(name) VALUES (?)", (name,))
        return self.one(f"SELECT {key} FROM {table} WHERE name = ?", (name,))

    def emotion_id(self, name: str) -> int:
        return self.one("SELECT emotion_id FROM emotions WHERE name = ?", (name,))

    # ------------------------------------------------------------ seeding
    def _seed_catalogue(self) -> None:
        if self.one("SELECT COUNT(*) FROM emotions"):
            return
        with self.conn:
            for e in EMOTIONS:
                v, a = EMOTION_META[e]
                self.conn.execute(
                    "INSERT INTO emotions(name, valence, arousal, emoji) VALUES (?,?,?,?)",
                    (e, v, a, EMOJI[e]))
            for (title, artist, genre, lang, dur, energy, valence, year) in SONGS:
                cur = self.conn.execute(
                    """INSERT INTO songs(title, artist_id, genre_id, language_id,
                                         duration_sec, energy, valence, release_year)
                       VALUES (?,?,?,?,?,?,?,?)""",
                    (title, self._id("artists", artist), self._id("genres", genre),
                     self._id("languages", lang), dur, energy, valence, year))
                sid = cur.lastrowid
                for emo, (tv, te) in MOOD_TARGETS.items():
                    d2 = (valence - tv) ** 2 + (energy - te) ** 2
                    suit = math.exp(-d2 / 0.08) + GENRE_BONUS.get((emo, genre), 0)
                    self.conn.execute(
                        "INSERT INTO song_emotion_map VALUES (?,?,?)",
                        (sid, self.emotion_id(emo), round(min(suit, 1.0), 4)))

    # ------------------------------------------------------------ lookups
    def names(self, table: str) -> list[str]:
        return [r[0] for r in self.conn.execute(f"SELECT name FROM {table} ORDER BY name")]

    # ------------------------------------------------------------ users
    def create_user(self, username, full_name, email, password, age=None,
                    genres=(), artists=(), languages=(), created_at=None, role="user") -> int:
        with self.conn:
            cur = self.conn.execute(
                """INSERT INTO users(username, full_name, email, password_hash, role, age, created_at)
                   VALUES (?,?,?,?,?,?, COALESCE(?, datetime('now','localtime')))""",
                (username.strip().lower(), full_name.strip(), email.strip().lower(),
                 hash_password(password), role, age, created_at))
            uid = cur.lastrowid
        self.set_preferences(uid, genres, artists, languages)
        return uid

    def authenticate(self, username: str, password: str, role: str | None = None):
        row = self.conn.execute("SELECT * FROM users WHERE username = ?",
                                (username.strip().lower(),)).fetchone()
        if row and role and row["role"] != role:
            return None
        if row and verify_password(password, row["password_hash"]):
            return dict(row)
        return None

    def list_users(self, role: str = "user") -> pd.DataFrame:
        return self.q("SELECT user_id, username, full_name FROM users WHERE role = ? ORDER BY username",
                      (role,))

    def get_user(self, user_id: int) -> dict:
        return dict(self.conn.execute("SELECT * FROM users WHERE user_id=?", (user_id,)).fetchone())

    def set_preferences(self, user_id, genres, artists, languages, genre_weights=None):
        """Replace a user's preferences atomically (single transaction)."""
        genre_weights = genre_weights or {}
        with self.conn:
            for t in ("user_genre_pref", "user_artist_pref", "user_language_pref"):
                self.conn.execute(f"DELETE FROM {t} WHERE user_id = ?", (user_id,))
            for g in genres:
                self.conn.execute("INSERT INTO user_genre_pref VALUES (?,?,?)",
                                  (user_id, self._id("genres", g), genre_weights.get(g, 1.0)))
            for a in artists:
                self.conn.execute("INSERT INTO user_artist_pref VALUES (?,?)",
                                  (user_id, self._id("artists", a)))
            for lang in languages:
                self.conn.execute("INSERT INTO user_language_pref VALUES (?,?)",
                                  (user_id, self._id("languages", lang)))

    def get_preferences(self, user_id: int) -> dict:
        g = self.q("""SELECT g.name, p.weight FROM user_genre_pref p
                      JOIN genres g USING(genre_id) WHERE p.user_id=?""", (user_id,))
        a = self.q("""SELECT ar.name FROM user_artist_pref p
                      JOIN artists ar USING(artist_id) WHERE p.user_id=?""", (user_id,))
        lang = self.q("""SELECT l.name FROM user_language_pref p
                      JOIN languages l USING(language_id) WHERE p.user_id=?""", (user_id,))
        return {"genres": dict(zip(g.name, g.weight)), "artists": list(a.name),
                "languages": list(lang.name)}

    # ------------------------------------------------------------ emotion loop
    def create_detection(self, user_id, chat_doc_id, predicted, confidence,
                         strategy="match", at=None) -> int:
        with self.conn:
            cur = self.conn.execute(
                """INSERT INTO emotion_detections(user_id, chat_doc_id, predicted_emotion_id,
                                                  confidence, strategy, detected_at)
                   VALUES (?,?,?,?,?, COALESCE(?, datetime('now','localtime')))""",
                (user_id, chat_doc_id, self.emotion_id(predicted), confidence, strategy, at))
            return cur.lastrowid

    def confirm_detection(self, detection_id, confirmed, strategy=None, at=None) -> None:
        with self.conn:
            if strategy:
                self.conn.execute("UPDATE emotion_detections SET strategy=? WHERE detection_id=?",
                                  (strategy, detection_id))
            self.conn.execute(
                """UPDATE emotion_detections
                   SET confirmed_emotion_id = ?, confirmed_at = COALESCE(?, datetime('now','localtime'))
                   WHERE detection_id = ?""",
                (self.emotion_id(confirmed), at, detection_id))

    def save_recommendations(self, detection_id, recs: list[dict], at=None) -> list[int]:
        ids = []
        with self.conn:
            for rank, r in enumerate(recs, start=1):
                cur = self.conn.execute(
                    """INSERT INTO recommendations(detection_id, song_id, rank_pos, score,
                           emotion_match, preference_weight, history_score, explanation, created_at)
                       VALUES (?,?,?,?,?,?,?,?, COALESCE(?, datetime('now','localtime')))""",
                    (detection_id, r["song_id"], rank, r["score"], r["emotion_match"],
                     r["preference_weight"], r["history_score"], r["explanation"], at))
                ids.append(cur.lastrowid)
        return ids

    def add_feedback(self, rec_id, action, rating=None, listened_sec=None, at=None) -> None:
        with self.conn:
            self.conn.execute(
                """INSERT INTO feedback(rec_id, action, rating, listened_sec, created_at)
                   VALUES (?,?,?,?, COALESCE(?, datetime('now','localtime')))""",
                (rec_id, action, rating, listened_sec, at))

    def rec_actions(self, rec_id: int) -> set[str]:
        return {r[0] for r in self.conn.execute(
            "SELECT action FROM feedback WHERE rec_id=?", (rec_id,))}

    def recs_for_detection(self, detection_id: int) -> pd.DataFrame:
        return self.q("""
            SELECT r.rec_id, r.rank_pos, r.score, r.emotion_match, r.preference_weight,
                   r.history_score, r.explanation, s.song_id, s.title, a.name AS artist,
                   g.name AS genre, l.name AS language, s.duration_sec
            FROM recommendations r
            JOIN songs s USING(song_id)
            JOIN artists a USING(artist_id)
            JOIN genres g USING(genre_id)
            JOIN languages l USING(language_id)
            WHERE r.detection_id = ? ORDER BY r.rank_pos""", (detection_id,))
