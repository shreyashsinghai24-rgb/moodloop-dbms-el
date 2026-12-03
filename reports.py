"""
Named SQL reports (shown with their SQL in the 'SQL Reports' page).
Parameter :uid is the logged-in user where used.
"""

REPORTS = {
    "1. Listening history (latest 50)": ("""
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
LIMIT 50;""", "JOIN across 7 tables"),

    "2. Users who frequently skip recommendations": ("""
SELECT u.username,
       COUNT(*)                                  AS recs_interacted,
       SUM(o.skipped)                            AS skips,
       ROUND(100.0 * SUM(o.skipped) / COUNT(*), 1) AS skip_pct
FROM v_rec_outcomes o
JOIN users u ON u.user_id = o.user_id
WHERE o.played OR o.skipped
GROUP BY u.user_id
HAVING skip_pct > (SELECT 100.0 * AVG(skipped) FROM v_rec_outcomes WHERE played OR skipped)
ORDER BY skip_pct DESC;""", "GROUP BY + HAVING with a subquery (above-average skippers)"),

    "3. Most effective songs for each emotion (top 3)": ("""
WITH song_eff AS (
    SELECT e.name AS emotion, s.title, a.name AS artist,
           COUNT(*) AS times_recommended,
           ROUND(AVG(o.completed + o.liked - o.skipped - o.disliked), 2) AS net_effect
    FROM v_rec_outcomes o
    JOIN emotions e ON e.emotion_id = o.emotion_id
    JOIN songs s    ON s.song_id = o.song_id
    JOIN artists a  ON a.artist_id = s.artist_id
    WHERE o.played OR o.skipped
    GROUP BY e.name, s.song_id
    HAVING COUNT(*) >= 2
)
SELECT * FROM (
    SELECT *, RANK() OVER (PARTITION BY emotion ORDER BY net_effect DESC,
                                                         times_recommended DESC) AS rnk
    FROM song_eff)
WHERE rnk <= 3
ORDER BY emotion, rnk;""", "CTE + window function RANK() OVER (PARTITION BY ...)"),

    "4. Mood distribution (confirmed emotions)": ("""
SELECT e.emoji || ' ' || e.name AS mood, COUNT(*) AS sessions,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct
FROM emotion_detections d
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
GROUP BY e.emotion_id
ORDER BY sessions DESC;""", "Aggregate + window total"),

    "5. AI emotion validation: predicted vs confirmed": ("""
SELECT predicted,
       COUNT(*) AS detections,
       SUM(validation = 'accepted')  AS accepted,
       SUM(validation = 'corrected') AS corrected,
       ROUND(100.0 * SUM(validation = 'accepted') / COUNT(*), 1) AS accuracy_pct,
       ROUND(AVG(confidence), 2) AS avg_confidence
FROM v_detection_audit
WHERE validation <> 'pending'
GROUP BY predicted
ORDER BY detections DESC;""", "View over predicted/confirmed (both preserved)"),

    "6. Skip & completion rate per emotion": ("""
SELECT e.name AS emotion, COUNT(*) AS recs,
       ROUND(100.0 * AVG(o.completed), 1) AS completion_pct,
       ROUND(100.0 * AVG(o.skipped), 1)   AS skip_pct,
       ROUND(100.0 * AVG(o.liked), 1)     AS like_pct
FROM v_rec_outcomes o
JOIN emotions e ON e.emotion_id = o.emotion_id
WHERE o.played OR o.skipped
GROUP BY e.name
ORDER BY completion_pct DESC;""", "Behaviour analytics"),

    "7. Genres needing re-ranking (skip rate > 40% for a mood)": ("""
SELECT emotion, genre, recs, skip_pct, completion_pct, net_effect
FROM v_genre_effectiveness
WHERE recs >= 3 AND skip_pct > 40
ORDER BY skip_pct DESC;""", "View-based filter"),

    "8. Best genre for each mood": ("""
SELECT emotion, genre, recs, completion_pct, like_pct, net_effect
FROM v_genre_effectiveness g1
WHERE recs >= 3 AND net_effect = (
    SELECT MAX(net_effect) FROM v_genre_effectiveness g2
    WHERE g2.emotion = g1.emotion AND g2.recs >= 3)
ORDER BY emotion;""", "Correlated subquery"),

    "9. Weekly mood trend (my history)": ("""
SELECT strftime('%Y-W%W', d.detected_at) AS week, e.name AS mood, COUNT(*) AS n
FROM emotion_detections d
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
WHERE d.user_id = :uid
GROUP BY week, e.name
ORDER BY week, n DESC;""", "Date functions + grouping"),

    "10. Recurring stress pattern by weekday (my history)": ("""
SELECT CASE CAST(strftime('%w', d.detected_at) AS INT)
         WHEN 0 THEN 'Sun' WHEN 1 THEN 'Mon' WHEN 2 THEN 'Tue' WHEN 3 THEN 'Wed'
         WHEN 4 THEN 'Thu' WHEN 5 THEN 'Fri' ELSE 'Sat' END AS weekday,
       COUNT(*) AS sessions,
       SUM(e.name = 'stressed') AS stressed,
       ROUND(100.0 * SUM(e.name = 'stressed') / COUNT(*), 1) AS stressed_pct
FROM emotion_detections d
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
WHERE d.user_id = :uid
GROUP BY strftime('%w', d.detected_at)
ORDER BY CAST(strftime('%w', d.detected_at) AS INT);""", "CASE + conditional aggregation"),

    "11. Match vs uplift strategy effectiveness": ("""
SELECT d.strategy, e.name AS mood, COUNT(*) AS recs,
       ROUND(100.0 * AVG(o.completed), 1) AS completion_pct,
       ROUND(100.0 * AVG(o.liked), 1) AS like_pct
FROM v_rec_outcomes o
JOIN emotion_detections d ON d.detection_id = o.detection_id
JOIN emotions e ON e.emotion_id = o.emotion_id
WHERE e.name IN ('sad', 'stressed', 'angry') AND (o.played OR o.skipped)
GROUP BY d.strategy, e.name
ORDER BY e.name, d.strategy;""", "Wellbeing experiment comparison"),

    "12. Explainable recommendation records (my latest 20)": ("""
SELECT r.created_at, e.name AS mood, d.strategy, s.title, r.rank_pos,
       r.score, r.emotion_match, r.preference_weight, r.history_score, r.explanation
FROM recommendations r
JOIN emotion_detections d ON d.detection_id = r.detection_id
JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
JOIN songs s ON s.song_id = r.song_id
WHERE d.user_id = :uid
ORDER BY r.rec_id DESC
LIMIT 20;""", "Transparency: every score component stored"),

    "13. Songs never recommended": ("""
SELECT s.title, a.name AS artist, g.name AS genre
FROM songs s
JOIN artists a USING(artist_id)
JOIN genres g  USING(genre_id)
WHERE NOT EXISTS (SELECT 1 FROM recommendations r WHERE r.song_id = s.song_id)
ORDER BY g.name;""", "NOT EXISTS anti-join"),
}
