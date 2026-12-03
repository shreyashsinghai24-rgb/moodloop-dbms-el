"""
Explainable, database-driven recommender.

score = W_EMO * emotion_match + W_PREF * preference_weight + W_HIST * history_score

* emotion_match     - song_emotion_map suitability for the confirmed emotion
                      ("uplift" strategy blends in a calmer/happier target mood)
* preference_weight - genre weight, language and artist preferences
* history_score     - Bayesian-smoothed past response of THIS user to the song,
                      to the genre in this mood, and of ALL users to the genre
                      in this mood (collaborative signal). Starts at 0.5 and
                      learns from every play / skip / like / rating.
Every component is stored with the recommendation for transparency.
"""
from __future__ import annotations

import pandas as pd

from db import MoodLoopDB
from emotion import UPLIFT_TARGET

W_EMO, W_PREF, W_HIST = 0.50, 0.25, 0.25
POS = "(o.completed + o.liked + (COALESCE(o.rating, 3) >= 4))"
NEG = "(o.skipped + o.disliked + (COALESCE(o.rating, 3) <= 2))"


def _smooth(pos, neg, prior=1.0):
    return (pos + prior) / (pos + neg + 2 * prior)


def recommend(db: MoodLoopDB, user_id: int, emotion: str, strategy: str = "match",
              k: int = 6) -> list[dict]:
    emo_id = db.emotion_id(emotion)
    target = UPLIFT_TARGET[emotion] if strategy == "uplift" else emotion
    tgt_id = db.emotion_id(target)

    songs = db.q("""
        SELECT s.song_id, s.title, s.genre_id, g.name AS genre, s.language_id,
               l.name AS language, s.artist_id, a.name AS artist,
               m1.suitability AS suit_now, m2.suitability AS suit_target
        FROM songs s
        JOIN genres g USING(genre_id) JOIN languages l USING(language_id)
        JOIN artists a USING(artist_id)
        JOIN song_emotion_map m1 ON m1.song_id = s.song_id AND m1.emotion_id = :e
        JOIN song_emotion_map m2 ON m2.song_id = s.song_id AND m2.emotion_id = :t
    """, {"e": emo_id, "t": tgt_id})

    # ---- preferences
    gp = db.q("SELECT genre_id, weight FROM user_genre_pref WHERE user_id=?", (user_id,))
    ap = set(db.q("SELECT artist_id FROM user_artist_pref WHERE user_id=?", (user_id,)).artist_id)
    lp = set(db.q("SELECT language_id FROM user_language_pref WHERE user_id=?", (user_id,)).language_id)
    gw = dict(zip(gp.genre_id, gp.weight))
    has_prefs = bool(gw or ap or lp)

    # ---- history (three levels)
    song_hist = db.q(f"""
        SELECT o.song_id, SUM({POS}) AS pos, SUM({NEG}) AS neg
        FROM v_rec_outcomes o WHERE o.user_id = ? GROUP BY o.song_id""", (user_id,))
    genre_hist = db.q(f"""
        SELECT o.genre_id, SUM({POS}) AS pos, SUM({NEG}) AS neg
        FROM v_rec_outcomes o WHERE o.user_id = ? AND o.emotion_id = ?
        GROUP BY o.genre_id""", (user_id, emo_id))
    global_hist = db.q(f"""
        SELECT o.genre_id, SUM({POS}) AS pos, SUM({NEG}) AS neg
        FROM v_rec_outcomes o WHERE o.emotion_id = ? GROUP BY o.genre_id""", (emo_id,))
    disliked = set(db.q("""
        SELECT DISTINCT o.song_id FROM v_rec_outcomes o
        WHERE o.user_id = ? AND o.disliked = 1""", (user_id,)).song_id)
    recent = set(db.q("""
        SELECT r.song_id FROM recommendations r
        JOIN emotion_detections d USING(detection_id)
        WHERE d.user_id = ? AND d.detection_id IN (
            SELECT detection_id FROM emotion_detections WHERE user_id = ?
            ORDER BY detected_at DESC LIMIT 3)""", (user_id, user_id)).song_id)

    sh = {r.song_id: (r.pos or 0, r.neg or 0) for r in song_hist.itertuples()}
    gh = {r.genre_id: (r.pos or 0, r.neg or 0) for r in genre_hist.itertuples()}
    glh = {r.genre_id: (r.pos or 0, r.neg or 0) for r in global_hist.itertuples()}

    rows = []
    for s in songs.itertuples():
        if s.song_id in disliked:
            continue
        # emotion match (iso-principle for uplift: half "meet the mood", half "move it")
        em = s.suit_now if strategy == "match" else 0.4 * s.suit_now + 0.6 * s.suit_target

        # preference
        if has_prefs:
            pref = (0.5 * gw.get(s.genre_id, 0.15)
                    + 0.3 * (1.0 if (not lp or s.language_id in lp) else 0.0)
                    + 0.2 * (1.0 if s.artist_id in ap else 0.0))
        else:
            pref = 0.5

        # history
        sp, sn = sh.get(s.song_id, (0, 0))
        gpos, gneg = gh.get(s.genre_id, (0, 0))
        cp, cn = glh.get(s.genre_id, (0, 0))
        hist = 0.4 * _smooth(sp, sn) + 0.35 * _smooth(gpos, gneg) + 0.25 * _smooth(cp, cn, 2)

        score = W_EMO * em + W_PREF * pref + W_HIST * hist
        if s.song_id in recent:
            score *= 0.85  # novelty: don't repeat the last few sessions

        why = [f"fits a {target if strategy == 'uplift' else emotion} mood ({em:.0%})"]
        if strategy == "uplift" and target != emotion:
            why[0] = f"gently shifts {emotion} → {target} ({em:.0%})"
        if s.genre_id in gw:
            why.append(f"you like {s.genre}")
        if s.artist_id in ap:
            why.append(f"favourite artist {s.artist}")
        if lp and s.language_id in lp:
            why.append(f"in {s.language}")
        if gpos + gneg:
            why.append(f"your past {s.genre} picks when {emotion}: {int(gpos)}👍 / {int(gneg)}👎")
        elif cp + cn >= 3:
            why.append(f"{s.genre} works for others when {emotion} "
                       f"({_smooth(cp, cn, 2):.0%} positive)")
        if sp + sn:
            why.append(f"you've responded to this song before ({int(sp)}👍/{int(sn)}👎)")
        if s.song_id in recent:
            why.append("recently played, slightly lowered")

        rows.append({"song_id": int(s.song_id), "title": s.title, "artist": s.artist,
                     "genre": s.genre, "language": s.language, "artist_id": s.artist_id,
                     "score": round(min(max(score, 0), 1), 4),
                     "emotion_match": round(min(em, 1), 4),
                     "preference_weight": round(min(pref, 1), 4),
                     "history_score": round(hist, 4),
                     "explanation": " · ".join(why)})

    rows.sort(key=lambda r: -r["score"])

    # diversity: at most 1 per artist, 2 per genre
    picked, per_artist, per_genre = [], {}, {}
    for r in rows:
        if per_artist.get(r["artist_id"], 0) >= 1 or per_genre.get(r["genre"], 0) >= 2:
            continue
        picked.append(r)
        per_artist[r["artist_id"]] = per_artist.get(r["artist_id"], 0) + 1
        per_genre[r["genre"]] = per_genre.get(r["genre"], 0) + 1
        if len(picked) == k:
            break
    return picked


def to_frame(recs: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(recs)
