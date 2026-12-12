"""
SQL report library for the SQL Lab.

Each report: id, title, category, question (what it answers), concepts (DBMS
topics it demonstrates), sql, and an optional chart spec (kind, x, y).
Parameter :uid is the logged-in user where used.
"""

CATEGORIES = [
    "🔗 Joins",
    "📊 Aggregation & grouping",
    "🪆 Subqueries & set operations",
    "🚀 CTEs & window functions",
    "👁️ Views",
]

REPORT_LIST = [
    # ------------------------------------------------------------------ JOINS
    dict(id="listening_history", category="🔗 Joins",
         title="Listening history of the selected user",
         question="What did the user listen to, in which mood, and what did they do with each song?",
         concepts=["INNER JOIN (7 tables)", "ORDER BY", "LIMIT"],
         sql="""
SELECT f.created_at AS time, s.title, a.name AS artist, g.name AS genre,
       e.name AS mood, f.action, f.rating
FROM feedback f
JOIN recommendations r     ON r.rec_id = f.rec_id
JOIN emotion_detections d  ON d.detection_id = r.detection_id
JOIN emotions e            ON e.emotion_id = d.confirmed_emotion_id
JOIN songs s               ON s.song_id = r.song_id
JOIN artists a             ON a.artist_id = s.artist_id
JOIN genres g              ON g.genre_id = s.genre_id
WHERE d.user_id = :uid
ORDER BY f.created_at DESC
LIMIT 50;"""),

    dict(id="song_popularity", category="🔗 Joins",
         title="How often each song was recommended (including never)",
         question="Which songs get recommended most, and which are never picked?",
         concepts=["LEFT OUTER JOIN", "COUNT on nullable column", "GROUP BY"],
         sql="""
SELECT s.title, a.name AS artist, g.name AS genre,
       COUNT(r.rec_id) AS times_recommended
FROM songs s
JOIN artists a ON a.artist_id = s.artist_id
JOIN genres  g ON g.genre_id  = s.genre_id
LEFT JOIN recommendations r ON r.song_id = s.song_id
GROUP BY s.song_id
ORDER BY times_recommended DESC;""",
         chart=("bar", "title", "times_recommended")),

    dict(id="taste_twins", category="🔗 Joins",
         title="Users who share a favourite genre",
         question="Which pairs of users have similar taste?",
         concepts=["SELF JOIN", "GROUP_CONCAT", "u1 < u2 to avoid duplicate pairs"],
         sql="""
SELECT u1.username AS user_1, u2.username AS user_2,
       COUNT(*) AS shared_genres,
       GROUP_CONCAT(g.name, ', ') AS genres
FROM user_genre_pref p1
JOIN user_genre_pref p2 ON p1.genre_id = p2.genre_id AND p1.user_id < p2.user_id
JOIN users u1  ON u1.user_id = p1.user_id
JOIN users u2  ON u2.user_id = p2.user_id
JOIN genres g  ON g.genre_id = p1.genre_id
GROUP BY p1.user_id, p2.user_id
ORDER BY shared_genres DESC;"""),

    # ------------------------------------------------------------------ AGGREGATION
    dict(id="mood_distribution", category="📊 Aggregation & grouping",
         title="Mood distribution",
         question="How often is each mood confirmed across all users?",
         concepts=["COUNT", "GROUP BY", "window total SUM() OVER ()"],
         sql="""
SELECT e.emoji || ' ' || e.name AS mood, COUNT(*) AS sessions,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM emotion_detections d
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
GROUP BY e.emotion_id
ORDER BY sessions DESC;""",
         chart=("bar", "mood", "sessions")),

    dict(id="skip_completion", category="📊 Aggregation & grouping",
         title="Skip & completion rate per mood",
         question="For each mood, how many recommended songs are finished, skipped or liked?",
         concepts=["AVG of 0/1 flags = percentage", "GROUP BY", "view v_rec_outcomes"],
         sql="""
SELECT e.name AS emotion, COUNT(*) AS recs,
       ROUND(100.0 * AVG(o.completed), 1) AS completion_pct,
       ROUND(100.0 * AVG(o.skipped), 1)   AS skip_pct,
       ROUND(100.0 * AVG(o.liked), 1)     AS like_pct
FROM v_rec_outcomes o
JOIN emotions e ON e.emotion_id = o.emotion_id
WHERE o.played OR o.skipped
GROUP BY e.name
ORDER BY completion_pct DESC;""",
         chart=("bar", "emotion", ["completion_pct", "skip_pct"])),

    dict(id="frequent_skippers", category="📊 Aggregation & grouping",
         title="Users who skip more than average",
         question="Which users skip recommendations more often than the average user?",
         concepts=["GROUP BY + HAVING", "scalar subquery in HAVING"],
         sql="""
SELECT u.username,
       COUNT(*)                                    AS songs_heard,
       SUM(o.skipped)                              AS skips,
       ROUND(100.0 * SUM(o.skipped) / COUNT(*), 1) AS skip_pct
FROM v_rec_outcomes o
JOIN users u ON u.user_id = o.user_id
WHERE o.played OR o.skipped
GROUP BY u.user_id
HAVING skip_pct > (SELECT 100.0 * AVG(skipped)
                   FROM v_rec_outcomes WHERE played OR skipped)
ORDER BY skip_pct DESC;"""),

    dict(id="energy_buckets", category="📊 Aggregation & grouping",
         title="Songs by energy level and language",
         question="How is the catalogue spread across calm, medium and high-energy music?",
         concepts=["CASE expression", "conditional aggregation SUM(cond)", "GROUP BY"],
         sql="""
SELECT CASE WHEN s.energy < 0.35 THEN '1. Calm'
            WHEN s.energy < 0.70 THEN '2. Medium'
            ELSE '3. High energy' END       AS energy_level,
       COUNT(*)                             AS songs,
       SUM(l.name = 'English')              AS english,
       SUM(l.name = 'Hindi')                AS hindi,
       SUM(l.name = 'Kannada')              AS kannada,
       SUM(l.name = 'Tamil')                AS tamil,
       SUM(l.name = 'Instrumental')         AS instrumental,
       ROUND(AVG(s.valence), 2)             AS avg_valence
FROM songs s JOIN languages l ON l.language_id = s.language_id
GROUP BY energy_level
ORDER BY energy_level;""",
         chart=("bar", "energy_level", "songs")),

    dict(id="stress_weekday", category="📊 Aggregation & grouping",
         title="Stress pattern by weekday (selected user)",
         question="On which days of the week is the user most often stressed?",
         concepts=["date function strftime", "CASE", "conditional aggregation"],
         sql="""
SELECT CASE CAST(strftime('%w', d.detected_at) AS INT)
         WHEN 0 THEN '7 Sun' WHEN 1 THEN '1 Mon' WHEN 2 THEN '2 Tue' WHEN 3 THEN '3 Wed'
         WHEN 4 THEN '4 Thu' WHEN 5 THEN '5 Fri' ELSE '6 Sat' END AS weekday,
       COUNT(*)                   AS check_ins,
       SUM(e.name = 'stressed')   AS stressed,
       ROUND(100.0 * SUM(e.name = 'stressed') / COUNT(*), 1) AS stressed_pct
FROM emotion_detections d
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
WHERE d.user_id = :uid
GROUP BY weekday
ORDER BY weekday;""",
         chart=("bar", "weekday", "stressed_pct")),

    # ------------------------------------------------------------------ SUBQUERIES & SETS
    dict(id="best_genre", category="🪆 Subqueries & set operations",
         title="Best genre for each mood",
         question="Which single genre works best for each emotion?",
         concepts=["CORRELATED SUBQUERY", "view v_genre_effectiveness"],
         sql="""
SELECT emotion, genre, recs, completion_pct, like_pct, net_effect
FROM v_genre_effectiveness g1
WHERE recs >= 3
  AND net_effect = (SELECT MAX(net_effect)
                    FROM v_genre_effectiveness g2
                    WHERE g2.emotion = g1.emotion AND g2.recs >= 3)
ORDER BY emotion;"""),

    dict(id="never_recommended", category="🪆 Subqueries & set operations",
         title="Songs never recommended",
         question="Which songs in the catalogue have never been suggested to anyone?",
         concepts=["NOT EXISTS (anti-join)"],
         sql="""
SELECT s.title, a.name AS artist, g.name AS genre, l.name AS language
FROM songs s
JOIN artists a   ON a.artist_id   = s.artist_id
JOIN genres g    ON g.genre_id    = s.genre_id
JOIN languages l ON l.language_id = s.language_id
WHERE NOT EXISTS (SELECT 1 FROM recommendations r WHERE r.song_id = s.song_id)
ORDER BY g.name;"""),

    dict(id="liked_by_lofi_fans", category="🪆 Subqueries & set operations",
         title="Songs liked by Lo-fi fans",
         question="What else do people who prefer Lo-fi end up liking?",
         concepts=["IN (subquery)", "nested subquery", "DISTINCT"],
         sql="""
SELECT DISTINCT s.title, g.name AS genre
FROM v_rec_outcomes o
JOIN songs s  ON s.song_id  = o.song_id
JOIN genres g ON g.genre_id = s.genre_id
WHERE o.liked = 1
  AND o.user_id IN (SELECT user_id FROM user_genre_pref
                    WHERE genre_id = (SELECT genre_id FROM genres WHERE name = 'Lo-fi'))
ORDER BY g.name, s.title;"""),

    dict(id="genre_set_ops", category="🪆 Subqueries & set operations",
         title="Genres the user likes that Rahul doesn't (and shared ones)",
         question="How does the selected user's taste compare with Rahul's?",
         concepts=["EXCEPT", "INTERSECT", "UNION ALL"],
         sql="""
SELECT 'only this user' AS relation, g.name AS genre FROM (
    SELECT genre_id FROM user_genre_pref WHERE user_id = :uid
    EXCEPT
    SELECT genre_id FROM user_genre_pref
    WHERE user_id = (SELECT user_id FROM users WHERE username = 'rahul')
) x JOIN genres g USING (genre_id)
UNION ALL
SELECT 'both', g.name FROM (
    SELECT genre_id FROM user_genre_pref WHERE user_id = :uid
    INTERSECT
    SELECT genre_id FROM user_genre_pref
    WHERE user_id = (SELECT user_id FROM users WHERE username = 'rahul')
) y JOIN genres g USING (genre_id)
ORDER BY relation, genre;"""),

    # ------------------------------------------------------------------ CTE & WINDOW
    dict(id="top_songs_per_mood", category="🚀 CTEs & window functions",
         title="Top 3 songs for each mood",
         question="Which songs do people respond to best in each mood?",
         concepts=["CTE (WITH)", "RANK() OVER (PARTITION BY ...)", "HAVING"],
         sql="""
WITH song_eff AS (
    SELECT e.name AS emotion, s.title, a.name AS artist,
           COUNT(*) AS times_heard,
           ROUND(AVG(o.completed + o.liked - o.skipped - o.disliked), 2) AS net_effect
    FROM v_rec_outcomes o
    JOIN emotions e ON e.emotion_id = o.emotion_id
    JOIN songs s    ON s.song_id    = o.song_id
    JOIN artists a  ON a.artist_id  = s.artist_id
    WHERE o.played OR o.skipped
    GROUP BY e.name, s.song_id
    HAVING COUNT(*) >= 2
)
SELECT * FROM (
    SELECT *, RANK() OVER (PARTITION BY emotion
                           ORDER BY net_effect DESC, times_heard DESC) AS rnk
    FROM song_eff)
WHERE rnk <= 3
ORDER BY emotion, rnk;"""),

    dict(id="mood_change_lag", category="🚀 CTEs & window functions",
         title="Mood change from one check-in to the next (selected user)",
         question="Did the user's mood get better or worse than at the previous check-in?",
         concepts=["LAG() window function", "CTE", "CASE"],
         sql="""
WITH timeline AS (
    SELECT d.detected_at, e.name AS mood, e.valence,
           LAG(e.name)    OVER (ORDER BY d.detected_at) AS previous_mood,
           LAG(e.valence) OVER (ORDER BY d.detected_at) AS previous_valence
    FROM emotion_detections d
    JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
    WHERE d.user_id = :uid
)
SELECT detected_at, previous_mood, mood,
       CASE WHEN previous_valence IS NULL      THEN '—'
            WHEN valence > previous_valence    THEN '⬆ better'
            WHEN valence < previous_valence    THEN '⬇ worse'
            ELSE '→ same' END AS change
FROM timeline
ORDER BY detected_at DESC
LIMIT 30;"""),

    dict(id="running_total", category="🚀 CTEs & window functions",
         title="Daily check-ins with a running total (selected user)",
         question="How has the user's use of MoodLoop grown day by day?",
         concepts=["SUM() OVER (ORDER BY ...) running total", "AVG() OVER rolling window"],
         sql="""
WITH daily AS (
    SELECT date(detected_at) AS day, COUNT(*) AS check_ins
    FROM emotion_detections
    WHERE user_id = :uid
    GROUP BY day
)
SELECT day, check_ins,
       SUM(check_ins) OVER (ORDER BY day)                              AS running_total,
       ROUND(AVG(check_ins) OVER (ORDER BY day ROWS 6 PRECEDING), 2)   AS avg_last_7_days
FROM daily
ORDER BY day;""",
         chart=("line", "day", "running_total")),

    dict(id="calendar_recursive", category="🚀 CTEs & window functions",
         title="Last 14 days calendar, including missed days (selected user)",
         question="Which recent days did the user check in, and which were missed?",
         concepts=["RECURSIVE CTE (generates dates)", "LEFT JOIN", "COALESCE"],
         sql="""
WITH RECURSIVE days(day, n) AS (
    SELECT date((SELECT MAX(detected_at) FROM emotion_detections WHERE user_id = :uid)), 0
    UNION ALL
    SELECT date(day, '-1 day'), n + 1 FROM days WHERE n < 13
),
counts AS (
    SELECT date(d.detected_at) AS day, COUNT(*) AS check_ins,
           GROUP_CONCAT(e.emoji, ' ') AS moods
    FROM emotion_detections d
    JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
    WHERE d.user_id = :uid
    GROUP BY day
)
SELECT days.day, COALESCE(c.check_ins, 0) AS check_ins, COALESCE(c.moods, '— missed') AS moods
FROM days LEFT JOIN counts c ON c.day = days.day
ORDER BY days.day;""",
         chart=("bar", "day", "check_ins")),

    # ------------------------------------------------------------------ VIEWS
    dict(id="ai_validation", category="👁️ Views",
         title="AI emotion validation (predicted vs confirmed)",
         question="How accurate is the emotion detector, per emotion?",
         concepts=["VIEW v_detection_audit", "conditional aggregation"],
         sql="""
SELECT predicted,
       COUNT(*)                      AS detections,
       SUM(validation = 'accepted')  AS accepted,
       SUM(validation = 'corrected') AS corrected,
       ROUND(100.0 * SUM(validation = 'accepted') / COUNT(*), 1) AS accuracy_pct,
       ROUND(AVG(confidence), 2)     AS avg_confidence
FROM v_detection_audit
WHERE validation <> 'pending'
GROUP BY predicted
ORDER BY detections DESC;""",
         chart=("bar", "predicted", "accuracy_pct")),

    dict(id="genre_rerank", category="👁️ Views",
         title="Genres needing re-ranking",
         question="Which genres are skipped more than 40% of the time for a mood?",
         concepts=["VIEW v_genre_effectiveness", "WHERE filter on a view"],
         sql="""
SELECT emotion, genre, recs, skip_pct, completion_pct, net_effect
FROM v_genre_effectiveness
WHERE recs >= 3 AND skip_pct > 40
ORDER BY skip_pct DESC;"""),

    dict(id="strategy_compare", category="👁️ Views",
         title="Match vs uplift strategy on tough days",
         question="On sad, stressed or angry days, which strategy works better?",
         concepts=["VIEW v_rec_outcomes", "JOIN + GROUP BY two columns"],
         sql="""
SELECT e.name AS mood, d.strategy, COUNT(*) AS songs,
       ROUND(100.0 * AVG(o.completed), 1) AS completion_pct,
       ROUND(100.0 * AVG(o.liked), 1)     AS like_pct
FROM v_rec_outcomes o
JOIN emotion_detections d ON d.detection_id = o.detection_id
JOIN emotions e           ON e.emotion_id   = o.emotion_id
WHERE e.name IN ('sad', 'stressed', 'angry') AND (o.played OR o.skipped)
GROUP BY e.name, d.strategy
ORDER BY e.name, d.strategy;"""),

    dict(id="explainable_recs", category="👁️ Views",
         title="Explainable recommendation records (selected user)",
         question="Why was each of the user's latest songs recommended?",
         concepts=["stored score components", "multi-table JOIN"],
         sql="""
SELECT r.created_at, e.name AS mood, d.strategy, s.title, r.rank_pos,
       r.score, r.emotion_match, r.preference_weight, r.history_score, r.explanation
FROM recommendations r
JOIN emotion_detections d ON d.detection_id = r.detection_id
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
JOIN songs s ON s.song_id = r.song_id
WHERE d.user_id = :uid
ORDER BY r.rec_id DESC
LIMIT 20;"""),
]

BY_ID = {r["id"]: r for r in REPORT_LIST}


def sql(report_id: str) -> str:
    return BY_ID[report_id]["sql"]
