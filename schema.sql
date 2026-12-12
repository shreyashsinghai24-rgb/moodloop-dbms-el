-- =====================================================================
--  MoodLoop : Relational (SQL) schema  -- normalised to 3NF
--  Engine   : SQLite 3 (portable to MySQL/PostgreSQL with minor changes)
-- =====================================================================
PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- 1. LOOKUP / MASTER TABLES  (remove repeating text -> 2NF/3NF)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS emotions (
    emotion_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE,
    valence      REAL    NOT NULL CHECK (valence BETWEEN -1 AND 1),   -- pleasant vs unpleasant
    arousal      REAL    NOT NULL CHECK (arousal BETWEEN 0 AND 1),    -- calm vs activated
    emoji        TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS genres (
    genre_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS languages (
    language_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS artists (
    artist_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL UNIQUE
);

-- ---------------------------------------------------------------------
-- 2. USERS
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT    NOT NULL UNIQUE
                           CHECK (length(username) BETWEEN 3 AND 30),
    full_name      TEXT    NOT NULL,
    email          TEXT    NOT NULL UNIQUE CHECK (email LIKE '%_@_%._%'),
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'user'
                           CHECK (role IN ('user', 'admin')),      -- role-based access control
    age            INTEGER CHECK (age IS NULL OR age BETWEEN 10 AND 120),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------------
-- 3. SONG CATALOGUE
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS songs (
    song_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT    NOT NULL,
    artist_id     INTEGER NOT NULL REFERENCES artists(artist_id)   ON DELETE RESTRICT,
    genre_id      INTEGER NOT NULL REFERENCES genres(genre_id)     ON DELETE RESTRICT,
    language_id   INTEGER NOT NULL REFERENCES languages(language_id) ON DELETE RESTRICT,
    duration_sec  INTEGER NOT NULL CHECK (duration_sec > 0),
    energy        REAL    NOT NULL CHECK (energy  BETWEEN 0 AND 1),
    valence       REAL    NOT NULL CHECK (valence BETWEEN 0 AND 1),
    release_year  INTEGER CHECK (release_year BETWEEN 1500 AND 2100),
    UNIQUE (title, artist_id)
);

-- Mood-to-music mapping (M:N between songs and emotions)
CREATE TABLE IF NOT EXISTS song_emotion_map (
    song_id      INTEGER NOT NULL REFERENCES songs(song_id)       ON DELETE CASCADE,
    emotion_id   INTEGER NOT NULL REFERENCES emotions(emotion_id) ON DELETE CASCADE,
    suitability  REAL    NOT NULL CHECK (suitability BETWEEN 0 AND 1),
    PRIMARY KEY (song_id, emotion_id)
);

-- ---------------------------------------------------------------------
-- 4. USER PREFERENCES  (multi-valued attributes -> separate tables, 1NF)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS user_genre_pref (
    user_id   INTEGER NOT NULL REFERENCES users(user_id)   ON DELETE CASCADE,
    genre_id  INTEGER NOT NULL REFERENCES genres(genre_id) ON DELETE CASCADE,
    weight    REAL    NOT NULL DEFAULT 1.0 CHECK (weight BETWEEN 0 AND 1),
    PRIMARY KEY (user_id, genre_id)
);

CREATE TABLE IF NOT EXISTS user_artist_pref (
    user_id    INTEGER NOT NULL REFERENCES users(user_id)     ON DELETE CASCADE,
    artist_id  INTEGER NOT NULL REFERENCES artists(artist_id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, artist_id)
);

CREATE TABLE IF NOT EXISTS user_language_pref (
    user_id      INTEGER NOT NULL REFERENCES users(user_id)         ON DELETE CASCADE,
    language_id  INTEGER NOT NULL REFERENCES languages(language_id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, language_id)
);

-- ---------------------------------------------------------------------
-- 5. EMOTION ANALYSIS  (human-in-the-loop: predicted AND confirmed kept)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS emotion_detections (
    detection_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id               INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    chat_doc_id           TEXT    NOT NULL,           -- id of the chat document in the NoSQL store
    predicted_emotion_id  INTEGER NOT NULL REFERENCES emotions(emotion_id),
    confidence            REAL    NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    confirmed_emotion_id  INTEGER          REFERENCES emotions(emotion_id),  -- NULL until user responds
    strategy              TEXT    NOT NULL DEFAULT 'match'
                                  CHECK (strategy IN ('match', 'uplift')),
    detected_at           TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    confirmed_at          TEXT
);

-- ---------------------------------------------------------------------
-- 6. RECOMMENDATIONS  (explainable: every score component is stored)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS recommendations (
    rec_id             INTEGER PRIMARY KEY AUTOINCREMENT,
    detection_id       INTEGER NOT NULL REFERENCES emotion_detections(detection_id) ON DELETE CASCADE,
    song_id            INTEGER NOT NULL REFERENCES songs(song_id),
    rank_pos           INTEGER NOT NULL CHECK (rank_pos >= 1),
    score              REAL    NOT NULL CHECK (score BETWEEN 0 AND 1),
    emotion_match      REAL    NOT NULL CHECK (emotion_match BETWEEN 0 AND 1),
    preference_weight  REAL    NOT NULL CHECK (preference_weight BETWEEN 0 AND 1),
    history_score      REAL    NOT NULL CHECK (history_score BETWEEN 0 AND 1),
    explanation        TEXT    NOT NULL,
    created_at         TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    UNIQUE (detection_id, song_id),
    UNIQUE (detection_id, rank_pos)
);

-- ---------------------------------------------------------------------
-- 7. FEEDBACK / LISTENING BEHAVIOUR
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    rec_id         INTEGER NOT NULL REFERENCES recommendations(rec_id) ON DELETE CASCADE,
    action         TEXT    NOT NULL
                           CHECK (action IN ('play','complete','skip','like','dislike','rate')),
    rating         INTEGER CHECK (rating BETWEEN 1 AND 5),
    listened_sec   INTEGER CHECK (listened_sec IS NULL OR listened_sec >= 0),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK ((action = 'rate' AND rating IS NOT NULL) OR (action <> 'rate' AND rating IS NULL))
);

-- ---------------------------------------------------------------------
-- 8. INDEXES
-- ---------------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_det_user      ON emotion_detections(user_id, detected_at);
CREATE INDEX IF NOT EXISTS idx_rec_detection ON recommendations(detection_id);
CREATE INDEX IF NOT EXISTS idx_rec_song      ON recommendations(song_id);
CREATE INDEX IF NOT EXISTS idx_fb_rec        ON feedback(rec_id, action);
CREATE INDEX IF NOT EXISTS idx_song_genre    ON songs(genre_id);

-- ---------------------------------------------------------------------
-- 9. TRIGGERS
-- ---------------------------------------------------------------------
-- The AI prediction is immutable: confirming/correcting must never overwrite it.
CREATE TRIGGER IF NOT EXISTS trg_protect_prediction
BEFORE UPDATE OF predicted_emotion_id, confidence ON emotion_detections
BEGIN
    SELECT RAISE(ABORT, 'Predicted emotion is immutable (human-in-the-loop audit trail)');
END;

-- A detection can only be confirmed once.
CREATE TRIGGER IF NOT EXISTS trg_confirm_once
BEFORE UPDATE OF confirmed_emotion_id ON emotion_detections
WHEN OLD.confirmed_emotion_id IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Emotion already confirmed for this detection');
END;

-- Stamp the confirmation time automatically.
CREATE TRIGGER IF NOT EXISTS trg_confirm_time
AFTER UPDATE OF confirmed_emotion_id ON emotion_detections
WHEN NEW.confirmed_at IS NULL
BEGIN
    UPDATE emotion_detections SET confirmed_at = datetime('now','localtime')
    WHERE detection_id = NEW.detection_id;
END;

-- Recommendations may only be generated for confirmed detections.
CREATE TRIGGER IF NOT EXISTS trg_rec_requires_confirmation
BEFORE INSERT ON recommendations
WHEN (SELECT confirmed_emotion_id FROM emotion_detections
      WHERE detection_id = NEW.detection_id) IS NULL
BEGIN
    SELECT RAISE(ABORT, 'Cannot recommend before the user confirms the emotion');
END;

-- ---------------------------------------------------------------------
-- 10. VIEWS  (analytics layer)
-- ---------------------------------------------------------------------
-- One row per recommendation with its outcome flags
CREATE VIEW IF NOT EXISTS v_rec_outcomes AS
SELECT  r.rec_id, r.detection_id, d.user_id, r.song_id, s.genre_id,
        d.confirmed_emotion_id AS emotion_id, r.score, r.created_at,
        COALESCE(MAX(f.action = 'play'), 0)     AS played,
        COALESCE(MAX(f.action = 'complete'), 0) AS completed,
        COALESCE(MAX(f.action = 'skip'), 0)     AS skipped,
        COALESCE(MAX(f.action = 'like'), 0)     AS liked,
        COALESCE(MAX(f.action = 'dislike'), 0)  AS disliked,
        MAX(f.rating)              AS rating
FROM recommendations r
JOIN emotion_detections d ON d.detection_id = r.detection_id
JOIN songs s              ON s.song_id      = r.song_id
LEFT JOIN feedback f      ON f.rec_id       = r.rec_id
GROUP BY r.rec_id;

-- Predicted vs confirmed (AI accuracy)
CREATE VIEW IF NOT EXISTS v_detection_audit AS
SELECT  d.detection_id, u.username, d.detected_at,
        pe.name AS predicted, ROUND(d.confidence, 2) AS confidence,
        ce.name AS confirmed,
        CASE WHEN d.confirmed_emotion_id IS NULL THEN 'pending'
             WHEN d.confirmed_emotion_id = d.predicted_emotion_id THEN 'accepted'
             ELSE 'corrected' END AS validation
FROM emotion_detections d
JOIN users u     ON u.user_id     = d.user_id
JOIN emotions pe ON pe.emotion_id = d.predicted_emotion_id
LEFT JOIN emotions ce ON ce.emotion_id = d.confirmed_emotion_id;

-- Genre effectiveness per emotion (drives re-ranking)
CREATE VIEW IF NOT EXISTS v_genre_effectiveness AS
SELECT  e.name AS emotion, g.name AS genre,
        COUNT(*)                                   AS recs,
        ROUND(AVG(o.completed) * 100, 1)           AS completion_pct,
        ROUND(AVG(o.skipped)   * 100, 1)           AS skip_pct,
        ROUND(AVG(o.liked)     * 100, 1)           AS like_pct,
        ROUND(AVG(o.rating), 2)                    AS avg_rating,
        ROUND(AVG(o.completed + o.liked - o.skipped - o.disliked), 3) AS net_effect
FROM v_rec_outcomes o
JOIN emotions e ON e.emotion_id = o.emotion_id
JOIN genres   g ON g.genre_id   = o.genre_id
WHERE o.played OR o.skipped OR o.liked OR o.disliked OR o.completed
GROUP BY e.name, g.name;
