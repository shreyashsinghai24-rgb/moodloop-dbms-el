# 🎧 MoodLoop
Adaptive Emotion-Aware Music Recommendation & Digital Wellbeing Platform
(DBMS Experiential Learning, RVCE 2026-27)

## Run
```bash
pip install -r requirements.txt
streamlit run app.py
```
Log in with **demo / demo123** (also `ananya`, `rahul`). On first run the app creates
`data/moodloop.db` (SQL) and `data/nosql/` (documents) and fills 45 days of demo history.
Delete the `data/` folder to start fresh.

**Optional MongoDB:** `pip install pymongo`, then set `MONGO_URI=mongodb://localhost:27017`
before running. Without it, an embedded JSON document store with the same interface is used.

## How it maps to the synopsis
| Synopsis step | Where |
|---|---|
| 1. Registration & preferences | Create-account form, ⚙️ Profile (genre weights, languages, artists) |
| 2. Conversational input | 💬 Mood chat → stored in NoSQL `chat_messages` |
| 3. Emotion detection | `moodloop/emotion.py` (7 emotions, negation, intensifiers, emojis, evidence) |
| 4. Emotion validation (human-in-the-loop) | Confirm/correct card; predicted AND confirmed kept in `emotion_detections`; trigger blocks overwriting the prediction |
| 5. Personalised recommendation | `moodloop/recommender.py`: 0.5·emotion match + 0.25·preference + 0.25·history, with match / uplift strategies |
| 6. Feedback & history | Play / Done / Skip / 👍 / 👎 / rating → SQL `feedback` + NoSQL `activity_log` |
| 7. Storage & analysis | 📊 Analytics, 🌱 Wellbeing, 🧮 SQL Lab (20 reports, live constraint/trigger/transaction/normalization/index demos, sandbox playground), 🗄️ ER diagram & schema |

## Database highlights (`schema.sql`)
* 13 tables in 3NF: lookup tables (emotions, genres, languages, artists), M:N tables
  (song_emotion_map, user_*_pref), the loop tables (emotion_detections → recommendations → feedback)
* PK/FK with ON DELETE rules, UNIQUE, CHECK constraints (ranges, rating only for 'rate' action, e-mail format)
* Triggers: prediction is immutable, a detection can be confirmed only once, no recommendations before confirmation
* Views: `v_rec_outcomes`, `v_detection_audit`, `v_genre_effectiveness`
* Reports use JOINs, GROUP BY/HAVING, subqueries, correlated subqueries, CTEs, window functions, NOT EXISTS

## Structure (all files at the top level)
```
app.py          Streamlit UI (7 pages)
emotion.py      emotion model
recommender.py  explainable recommender
db.py           SQL data-access layer
nosql_store.py  MongoDB / embedded document store
services.py     feedback-loop orchestration + demo data
reports.py      SQL report library (20 queries)
sql_lab.py      SQL Lab page: reports, constraint/trigger/transaction/normalization/index demos, playground
catalog.py      song catalogue (approximate energy/valence values)
schema.sql      DDL
```
Songs have no audio. ▶ Play logs the event and opens a YouTube search link.
