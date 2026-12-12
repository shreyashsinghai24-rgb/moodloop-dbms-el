"""
SQL Lab page: reports, live DBMS concept demonstrations and a safe SQL playground.

Everything that changes data runs on an in-memory SANDBOX copy of the database,
so the real data is never modified.
"""
from __future__ import annotations

import re
import sqlite3
import time

import pandas as pd
import streamlit as st

from reports import CATEGORIES, REPORT_LIST

ss = st.session_state


# ============================================================ helpers
def _chips(items) -> str:
    return "".join(f'<span class="ml-chip">{c}</span>' for c in items)


def _sandbox(db, fresh: bool = False) -> sqlite3.Connection:
    """In-memory copy of the live database (changes here never touch real data)."""
    if fresh or "sql_sandbox" not in ss:
        mem = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        db.conn.backup(mem)
        mem.execute("PRAGMA foreign_keys = ON")
        ss.sql_sandbox = mem
    return ss.sql_sandbox


def _fresh_copy(db) -> sqlite3.Connection:
    mem = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    db.conn.backup(mem)
    mem.execute("PRAGMA foreign_keys = ON")
    return mem


def _split_statements(script: str) -> list[str]:
    stmts, buf = [], ""
    for line in script.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            if buf.strip():
                stmts.append(buf.strip())
            buf = ""
    if buf.strip():
        stmts.append(buf.strip())
    return stmts


def _plan(conn, query: str, params=None) -> pd.DataFrame:
    rows = conn.execute("EXPLAIN QUERY PLAN " + query, params or {}).fetchall()
    return pd.DataFrame([r[-1] for r in rows], columns=["query plan step"])


def _show_chart(df: pd.DataFrame, chart):
    kind, x, y = chart
    if df.empty or x not in df.columns:
        return
    cols = y if isinstance(y, list) else [y]
    data = df[[x] + cols].set_index(x)
    if len(data) > 20:
        data = data.head(20)
    (st.line_chart if kind == "line" else st.bar_chart)(data, height=320)


# ============================================================ overview
def _overview(db):
    objs = db.q("SELECT type, COUNT(*) n FROM sqlite_master "
                "WHERE name NOT LIKE 'sqlite_%' GROUP BY type")
    n = dict(zip(objs.type, objs.n))
    tables = db.q("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
    total_rows = sum(db.one(f'SELECT COUNT(*) FROM "{t}"') for t in tables.name)
    c = st.columns(5)
    c[0].metric("Tables", n.get("table", 0))
    c[1].metric("Views", n.get("view", 0))
    c[2].metric("Triggers", n.get("trigger", 0))
    c[3].metric("Indexes", n.get("index", 0))
    c[4].metric("Total rows", f"{total_rows:,}")


# ============================================================ 1. reports
def _reports_tab(db, uid):
    cat = st.radio("Topic", CATEGORIES, horizontal=True, label_visibility="collapsed")
    reports = [r for r in REPORT_LIST if r["category"] == cat]
    titles = [r["title"] for r in reports]
    pick = st.selectbox(f"{len(reports)} reports in this topic", titles)
    r = reports[titles.index(pick)]

    with st.container(border=True):
        st.markdown(f"#### {r['title']}")
        st.markdown(f"❓ *{r['question']}*")
        st.markdown("**Concepts:** " + _chips(r["concepts"]), unsafe_allow_html=True)

        t0 = time.perf_counter()
        try:
            df = db.q(r["sql"], {"uid": uid})
            err = None
        except Exception as e:  # pragma: no cover - shown to user
            df, err = pd.DataFrame(), str(e)
        ms = (time.perf_counter() - t0) * 1000

        m1, m2, m3 = st.columns(3)
        m1.metric("Rows returned", len(df))
        m2.metric("Columns", len(df.columns))
        m3.metric("Execution time", f"{ms:.1f} ms")

        tabs = ["📋 Result", "🧾 SQL"] + (["📈 Chart"] if r.get("chart") else []) + ["🔍 Query plan"]
        t = st.tabs(tabs)
        with t[0]:
            if err:
                st.error(err)
            elif df.empty:
                st.info("No rows yet. Use the app a bit more (or log in as demo) to fill this report.")
            else:
                st.dataframe(df, use_container_width=True, hide_index=True)
                st.download_button("⬇️ Download CSV", df.to_csv(index=False).encode(),
                                   f"{r['id']}.csv", "text/csv")
        with t[1]:
            st.code(r["sql"].strip(), language="sql", line_numbers=True)
        i = 2
        if r.get("chart"):
            with t[2]:
                _show_chart(df, r["chart"])
            i = 3
        with t[i]:
            st.caption("How SQLite executes this query (look for **USING INDEX** — that means an index is used).")
            try:
                st.dataframe(_plan(db.conn, r["sql"].strip().rstrip(";"), {"uid": uid}),
                             use_container_width=True, hide_index=True)
            except Exception as e:
                st.warning(f"Plan not available: {e}")


# ============================================================ 2. constraints & triggers
CONSTRAINT_DEMOS = [
    ("CHECK — rating must be 1 to 5",
     "INSERT INTO feedback (rec_id, action, rating)\nVALUES (1, 'rate', 7);"),
    ("CHECK — action must be a known value",
     "INSERT INTO feedback (rec_id, action)\nVALUES (1, 'dance');"),
    ("CHECK — email must look like an email",
     "INSERT INTO users (username, full_name, email, password_hash)\n"
     "VALUES ('test_user', 'Test', 'not-an-email', 'x');"),
    ("CHECK — role must be 'user' or 'admin'",
     "INSERT INTO users (username, full_name, email, password_hash, role)\n"
     "VALUES ('hacker', 'Hacker', 'h@x.com', 'x', 'superuser');"),
    ("UNIQUE — username already taken",
     "INSERT INTO users (username, full_name, email, password_hash)\n"
     "VALUES ('demo', 'Copy Cat', 'copy@cat.com', 'x');"),
    ("FOREIGN KEY — genre does not exist",
     "INSERT INTO user_genre_pref (user_id, genre_id, weight)\nVALUES (1, 9999, 0.5);"),
    ("PRIMARY KEY — duplicate (song, emotion) pair",
     "INSERT INTO song_emotion_map (song_id, emotion_id, suitability)\nVALUES (1, 1, 0.5);"),
    ("NOT NULL — song without an artist",
     "INSERT INTO songs (title, artist_id, genre_id, language_id, duration_sec, energy, valence)\n"
     "VALUES ('Mystery', NULL, 1, 1, 200, 0.5, 0.5);"),
    ("✅ Valid insert — all constraints satisfied",
     "INSERT INTO users (username, full_name, email, password_hash, age)\n"
     "VALUES ('new_student', 'New Student', 'new@rvce.edu.in', 'x', 20);"),
]

TRIGGER_DEMOS = [
    ("trg_protect_prediction", "The AI's predicted emotion can never be changed (audit trail).",
     "UPDATE emotion_detections\nSET predicted_emotion_id = 1\nWHERE detection_id = 1;"),
    ("trg_confirm_once", "A detection can be confirmed only once.",
     "UPDATE emotion_detections\nSET confirmed_emotion_id = 2\nWHERE detection_id = 1;"),
    ("trg_rec_requires_confirmation", "No songs can be recommended before the user confirms the mood.",
     "-- create an unconfirmed detection, then try to recommend for it\n"
     "INSERT INTO emotion_detections (user_id, chat_doc_id, predicted_emotion_id, confidence)\n"
     "VALUES (1, 'demo-doc', 2, 0.7);\n"
     "INSERT INTO recommendations (detection_id, song_id, rank_pos, score, emotion_match,\n"
     "                             preference_weight, history_score, explanation)\n"
     "VALUES (last_insert_rowid(), 1, 1, 0.8, 0.8, 0.8, 0.8, 'test');"),
    ("trg_confirm_time", "Confirming a mood automatically stamps confirmed_at.",
     "INSERT INTO emotion_detections (user_id, chat_doc_id, predicted_emotion_id, confidence)\n"
     "VALUES (1, 'demo-doc-2', 3, 0.6);\n"
     "UPDATE emotion_detections SET confirmed_emotion_id = 3\n"
     "WHERE detection_id = last_insert_rowid();\n"
     "SELECT detection_id, predicted_emotion_id, confirmed_emotion_id, confirmed_at\n"
     "FROM emotion_detections ORDER BY detection_id DESC LIMIT 1;"),
]


def _run_demo(db, script: str):
    """Run on a throwaway copy; return (ok, message, dataframe)."""
    conn = _fresh_copy(db)
    df = None
    try:
        for stmt in _split_statements(script):
            cur = conn.execute(stmt)
            if cur.description:
                df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
        return True, "Statement succeeded.", df
    except sqlite3.Error as e:
        return False, str(e), None
    finally:
        conn.close()


def _constraints_tab(db):
    st.markdown("Each button runs the SQL on a **temporary copy** of the database, so you can safely "
                "watch the database **reject bad data**. Real data is never changed.")
    a, b = st.columns(2)
    with a:
        st.markdown("##### 🛡️ Integrity constraints")
        for i, (title, script) in enumerate(CONSTRAINT_DEMOS):
            with st.expander(title):
                st.code(script, language="sql")
                if st.button("Run", key=f"cons{i}"):
                    ok, msg, _ = _run_demo(db, script)
                    (st.success if ok else st.error)(("✅ " if ok else "⛔ Rejected by the database: ") + msg)
    with b:
        st.markdown("##### ⚙️ Triggers")
        trig = dict(db.q("SELECT name, sql FROM sqlite_master WHERE type='trigger'")
                    .itertuples(index=False, name=None))
        for i, (name, why, script) in enumerate(TRIGGER_DEMOS):
            with st.expander(f"{name}"):
                st.caption(why)
                st.markdown("**Trigger definition**")
                st.code(trig.get(name, "").strip(), language="sql")
                st.markdown("**Try it**")
                st.code(script, language="sql")
                if st.button("Run", key=f"trig{i}"):
                    ok, msg, df = _run_demo(db, script)
                    if ok:
                        st.success("✅ " + msg + (" The trigger filled in confirmed_at:" if df is not None else ""))
                        if df is not None:
                            st.dataframe(df, hide_index=True, use_container_width=True)
                    else:
                        st.error("⛔ Blocked by trigger: " + msg)


# ============================================================ 3. transactions
def _transactions_tab(db):
    st.markdown("A **transaction** groups several statements so they **all succeed or all fail** "
                "(Atomicity in ACID). Registering a user saves the user *and* their preferences in one "
                "transaction, so a half-created account can never exist.")
    scenario = st.radio("Scenario", ["❌ Second insert fails → ROLLBACK", "✅ Everything valid → COMMIT"],
                        horizontal=True)
    bad = scenario.startswith("❌")
    genre_sql = "9999  -- ❌ no such genre" if bad else "(SELECT genre_id FROM genres WHERE name = 'Lo-fi')"
    script = f"""BEGIN TRANSACTION;

INSERT INTO users (username, full_name, email, password_hash)
VALUES ('txn_student', 'Txn Student', 'txn@rvce.edu.in', 'x');

INSERT INTO user_genre_pref (user_id, genre_id, weight)
VALUES (last_insert_rowid(), {genre_sql}, 1.0);

COMMIT;"""
    st.code(script, language="sql")

    if st.button("▶ Run transaction", type="primary"):
        conn = _fresh_copy(db)
        before = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        log = [("Users before", before)]
        try:
            conn.execute("BEGIN")
            log.append(("BEGIN", "transaction started"))
            conn.execute("INSERT INTO users (username, full_name, email, password_hash) "
                         "VALUES ('txn_student','Txn Student','txn@rvce.edu.in','x')")
            log.append(("INSERT users", "✅ ok (not yet permanent)"))
            gid = 9999 if bad else conn.execute("SELECT genre_id FROM genres WHERE name='Lo-fi'").fetchone()[0]
            conn.execute("INSERT INTO user_genre_pref (user_id, genre_id, weight) "
                         "VALUES (last_insert_rowid(), ?, 1.0)", (gid,))
            log.append(("INSERT user_genre_pref", "✅ ok"))
            conn.execute("COMMIT")
            log.append(("COMMIT", "✅ both rows saved permanently"))
        except sqlite3.Error as e:
            log.append(("INSERT user_genre_pref", f"⛔ {e}"))
            conn.execute("ROLLBACK")
            log.append(("ROLLBACK", "↩️ the user insert was undone too"))
        after = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        log.append(("Users after", after))
        conn.close()
        st.dataframe(pd.DataFrame(log, columns=["step", "result"]), hide_index=True,
                     use_container_width=True)
        if after == before:
            st.info("User count is unchanged: the transaction was **atomic**, nothing was half-saved.")
        else:
            st.success("Both inserts were committed together.")

    with st.expander("ACID properties in MoodLoop"):
        st.markdown("""
| Property | How MoodLoop uses it |
|---|---|
| **Atomicity** | Registration, confirmation and saving recommendations run in single transactions (`with conn:` in `db.py`). |
| **Consistency** | CHECK, UNIQUE, FOREIGN KEY constraints and triggers reject any invalid state. |
| **Isolation** | SQLite serialises writes, so two writes never interleave. |
| **Durability** | Once committed, data is written to `moodloop.db` on disk. |
""")


# ============================================================ 4. normalization
def _normalization_tab(db):
    st.markdown("How the song data moves from an **unnormalised** table to **3NF**, using real rows "
                "from MoodLoop.")
    unf = db.q("""
        SELECT s.title, a.name AS artist, g.name AS genre, l.name AS language,
               GROUP_CONCAT(e.name, ', ') AS suitable_moods
        FROM songs s JOIN artists a USING(artist_id) JOIN genres g USING(genre_id)
        JOIN languages l USING(language_id)
        JOIN song_emotion_map m ON m.song_id = s.song_id AND m.suitability >= 0.5
        JOIN emotions e ON e.emotion_id = m.emotion_id
        GROUP BY s.song_id LIMIT 5""")
    st.markdown("##### 0️⃣ Unnormalised (UNF)")
    st.caption("Problems: `suitable_moods` holds **many values in one cell**; artist, genre and language "
               "names are **repeated** in every row (update anomaly: renaming an artist means editing many rows).")
    st.dataframe(unf, hide_index=True, use_container_width=True)

    st.markdown("##### 1️⃣ First Normal Form (1NF) — atomic values")
    st.caption("Split the multi-valued moods into separate rows: one value per cell.")
    st.dataframe(unf.assign(suitable_moods=unf.suitable_moods.str.split(", "))
                 .explode("suitable_moods").rename(columns={"suitable_moods": "mood"}).head(8),
                 hide_index=True, use_container_width=True)

    st.markdown("##### 2️⃣ Second Normal Form (2NF) — no partial dependency")
    st.caption("Key of the 1NF table is (title, mood). Artist, genre and language depend on the **title "
               "only** (part of the key), so they move to a separate `songs` table. The mood link becomes "
               "`song_emotion_map(song_id, emotion_id, suitability)`.")
    st.dataframe(db.q("SELECT * FROM song_emotion_map LIMIT 6"), hide_index=True, use_container_width=True)

    st.markdown("##### 3️⃣ Third Normal Form (3NF) — no transitive dependency")
    st.caption("Names of artists, genres and languages are stored **once** in lookup tables; `songs` keeps "
               "only foreign keys. No non-key column depends on another non-key column.")
    c = st.columns(4)
    for col, t in zip(c, ["songs", "artists", "genres", "languages"]):
        col.markdown(f"**{t}**")
        col.dataframe(db.q(f"SELECT * FROM {t} LIMIT 5"), hide_index=True, use_container_width=True)

    with st.expander("Functional dependencies (all tables)"):
        st.markdown("""
- `user_id → username, full_name, email, password_hash, role, age, created_at`
- `song_id → title, artist_id, genre_id, language_id, duration_sec, energy, valence, release_year`
- `artist_id → name` · `genre_id → name` · `language_id → name` · `emotion_id → name, valence, arousal, emoji`
- `(song_id, emotion_id) → suitability`
- `(user_id, genre_id) → weight`
- `detection_id → user_id, chat_doc_id, predicted_emotion_id, confidence, confirmed_emotion_id, strategy, detected_at, confirmed_at`
- `rec_id → detection_id, song_id, rank_pos, score, emotion_match, preference_weight, history_score, explanation`
- `feedback_id → rec_id, action, rating, listened_sec, created_at`

Every determinant is a candidate key → the schema is in **3NF** (in fact **BCNF**).
""")


# ============================================================ 5. indexes
def _indexes_tab(db):
    st.markdown("An **index** lets the database jump straight to matching rows instead of reading the "
                "whole table. Compare the same query with and without the index.")
    st.dataframe(db.q("""SELECT name AS index_name, tbl_name AS on_table, sql AS definition
                         FROM sqlite_master WHERE type='index' AND sql IS NOT NULL"""),
                 hide_index=True, use_container_width=True)

    q_idx = "SELECT * FROM emotion_detections WHERE user_id = 1 ORDER BY detected_at"
    q_no = "SELECT * FROM emotion_detections NOT INDEXED WHERE user_id = 1 ORDER BY detected_at"

    def bench(q, n=300):
        t = time.perf_counter()
        for _ in range(n):
            db.conn.execute(q).fetchall()
        return (time.perf_counter() - t) * 1000 / n

    a, b = st.columns(2)
    with a:
        st.markdown("**✅ With index** `idx_det_user`")
        st.code(q_idx + ";", language="sql")
        st.dataframe(_plan(db.conn, q_idx), hide_index=True, use_container_width=True)
    with b:
        st.markdown("**🐢 Without index** (`NOT INDEXED`)")
        st.code(q_no + ";", language="sql")
        st.dataframe(_plan(db.conn, q_no), hide_index=True, use_container_width=True)
    if st.button("⏱️ Measure speed (300 runs each)"):
        ti, tn = bench(q_idx), bench(q_no)
        c1, c2, c3 = st.columns(3)
        c1.metric("With index", f"{ti:.3f} ms")
        c2.metric("Without index", f"{tn:.3f} ms")
        c3.metric("Speed-up", f"{tn / ti:.1f}×" if ti else "–")
        st.caption("The gap grows as the table grows — with millions of rows an index is the difference "
                   "between milliseconds and seconds.")


# ============================================================ 6. playground
EXAMPLES = {
    "Songs per genre": "SELECT g.name AS genre, COUNT(*) AS songs, ROUND(AVG(s.energy), 2) AS avg_energy\n"
                       "FROM songs s JOIN genres g USING (genre_id)\nGROUP BY g.name\nORDER BY songs DESC;",
    "Happiest songs": "SELECT title, valence, energy\nFROM songs\nORDER BY valence DESC\nLIMIT 10;",
    "Each user's favourite genres": "SELECT u.username, GROUP_CONCAT(g.name, ', ') AS genres\n"
                                    "FROM users u JOIN user_genre_pref p USING (user_id)\n"
                                    "JOIN genres g USING (genre_id)\nGROUP BY u.username;",
    "INSERT a new song (sandbox)": "INSERT INTO songs (title, artist_id, genre_id, language_id,\n"
                                   "                   duration_sec, energy, valence, release_year)\n"
                                   "VALUES ('My New Song', 1, 1, 1, 210, 0.6, 0.7, 2026);\n\n"
                                   "SELECT * FROM songs ORDER BY song_id DESC LIMIT 3;",
    "UPDATE a genre weight (sandbox)": "UPDATE user_genre_pref SET weight = 0.3\n"
                                       "WHERE user_id = 1 AND genre_id = (SELECT genre_id FROM genres WHERE name = 'Lo-fi');\n\n"
                                       "SELECT * FROM user_genre_pref WHERE user_id = 1;",
    "DELETE a user — CASCADE (sandbox)": "SELECT COUNT(*) AS prefs_before FROM user_genre_pref WHERE user_id = 3;\n\n"
                                         "DELETE FROM users WHERE username = 'rahul';\n\n"
                                         "SELECT COUNT(*) AS prefs_after FROM user_genre_pref WHERE user_id = 3;",
}


def _playground_tab(db):
    mode = st.radio("Run on", ["🔒 Live database (SELECT only)", "🧪 Sandbox copy (any SQL, incl. INSERT / UPDATE / DELETE)"],
                    horizontal=True)
    sandbox = mode.startswith("🧪")
    ex = st.selectbox("Load an example", list(EXAMPLES))
    if ss.get("pg_example") != ex:
        ss.pg_example = ex
        ss.pg_sql = EXAMPLES[ex]
    q = st.text_area("SQL", key="pg_sql", height=180)

    c1, c2 = st.columns([1, 4])
    run = c1.button("▶ Run", type="primary", use_container_width=True)
    if sandbox and c2.button("↺ Reset sandbox to live data"):
        _sandbox(db, fresh=True)
        st.toast("Sandbox reset.")
    if sandbox:
        st.caption("The sandbox is a private in-memory copy of the database. Changes stay until you reset it "
                   "and never affect the real app.")

    if not run:
        return
    stmts = _split_statements(q)
    if not stmts:
        st.warning("Type a SQL statement first.")
        return
    if not sandbox:
        if len(stmts) > 1 or not re.match(r"^\s*(select|with)\b", stmts[0], re.I):
            st.error("The live database only accepts a single SELECT / WITH query. "
                     "Switch to 🧪 Sandbox to try INSERT, UPDATE or DELETE.")
            return
        conn = sqlite3.connect(f"file:{db.path}?mode=ro", uri=True)
    else:
        conn = _sandbox(db)

    t0 = time.perf_counter()
    results = []
    try:
        for s in stmts:
            before = conn.total_changes
            cur = conn.execute(s)
            if cur.description:
                results.append((s, pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])))
            else:
                results.append((s, conn.total_changes - before))
    except sqlite3.Error as e:
        st.error(f"⛔ SQL error: {e}")
    ms = (time.perf_counter() - t0) * 1000
    if not sandbox:
        conn.close()

    st.caption(f"Ran {len(results)} statement(s) in {ms:.1f} ms")
    for i, (s, res) in enumerate(results, 1):
        first = s.splitlines()[0][:80]
        if isinstance(res, pd.DataFrame):
            st.markdown(f"**{i}.** `{first}` → {len(res)} row(s)")
            st.dataframe(res, hide_index=True, use_container_width=True)
            st.download_button("⬇️ CSV", res.to_csv(index=False).encode(), f"query_{i}.csv",
                               "text/csv", key=f"dl{i}")
        else:
            st.success(f"**{i}.** `{first}` → {res} row(s) affected")


# ============================================================ page
def render(db, uid):
    st.markdown("### 🧮 SQL Lab")
    st.caption("Reports, live demonstrations of DBMS concepts, and a safe place to run your own SQL.")
    _overview(db)
    t = st.tabs(["📑 Reports", "🛡️ Constraints & triggers", "🔁 Transactions",
                 "📐 Normalization", "⚡ Indexes", "🧪 SQL playground"])
    with t[0]:
        _reports_tab(db, uid)
    with t[1]:
        _constraints_tab(db)
    with t[2]:
        _transactions_tab(db)
    with t[3]:
        _normalization_tab(db)
    with t[4]:
        _indexes_tab(db)
    with t[5]:
        _playground_tab(db)
