"""
Orchestrates the complete MoodLoop feedback loop across the SQL and NoSQL stores:

 chat text ─► NoSQL chat_messages ─► emotion model ─► SQL emotion_detections (predicted)
           ─► user confirms/corrects ─► SQL confirmed_emotion ─► recommender
           ─► SQL recommendations ─► play/skip/like/rate ─► SQL feedback + NoSQL activity_log
           └──────────────── history feeds the next recommendation ◄───────────────┘
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

from db import MoodLoopDB
from emotion import REPLIES, detect_emotion
from nosql_store import get_doc_store
from recommender import recommend


class MoodLoop:
    def __init__(self, data_dir: str | Path):
        data_dir = Path(data_dir)
        self.db = MoodLoopDB(data_dir / "moodloop.db")
        self.docs = get_doc_store(data_dir)

    # ------------------------------------------------------------ chat
    def handle_message(self, user_id: int, session_id: str, text: str, at: str | None = None) -> dict:
        result = detect_emotion(text)
        doc_id = self.docs.insert("chat_messages", {
            "user_id": user_id, "session_id": session_id, "role": "user", "text": text,
            "emotion_scores": result["scores"], "evidence": result["evidence"],
            **({"ts": at} if at else {}),
        })
        det_id = self.db.create_detection(user_id, doc_id, result["emotion"],
                                          result["confidence"], at=at)
        self.docs.update("chat_messages", doc_id, {"detection_id": det_id})
        return {"detection_id": det_id, "doc_id": doc_id, **result}

    def bot_say(self, user_id: int, session_id: str, text: str, at: str | None = None, **extra):
        self.docs.insert("chat_messages", {"user_id": user_id, "session_id": session_id,
                                           "role": "assistant", "text": text, **extra,
                                           **({"ts": at} if at else {})})

    def confirm_and_recommend(self, user_id: int, detection_id: int, emotion: str,
                              strategy: str = "match", k: int = 6, at: str | None = None):
        self.db.confirm_detection(detection_id, emotion, strategy, at=at)
        recs = recommend(self.db, user_id, emotion, strategy, k)
        rec_ids = self.db.save_recommendations(detection_id, recs, at=at)
        for r, rid in zip(recs, rec_ids):
            r["rec_id"] = rid
        return recs

    def feedback(self, user_id: int, rec_id: int, action: str, rating=None,
                 listened_sec=None, at: str | None = None):
        self.db.add_feedback(rec_id, action, rating, listened_sec, at=at)
        self.docs.insert("activity_log", {"user_id": user_id, "event": action, "rec_id": rec_id,
                                          "rating": rating, "listened_sec": listened_sec,
                                          **({"ts": at} if at else {})})

    def log(self, user_id: int, event: str, **ctx):
        self.docs.insert("activity_log", {"user_id": user_id, "event": event, **ctx})

    def chat_history(self, user_id: int, session_id: str | None = None, limit: int | None = None):
        flt = {"user_id": user_id}
        if session_id:
            flt["session_id"] = session_id
        return self.docs.find("chat_messages", flt, sort="ts", descending=bool(limit), limit=limit)

    # ------------------------------------------------------------ demo data
    def seed_demo(self, days: int = 45, seed: int = 7) -> None:
        """Create demo users with realistic multi-week history using the real pipeline."""
        if self.db.one("SELECT COUNT(*) FROM users WHERE username='demo'"):
            return
        rnd = random.Random(seed)
        start = datetime.now() - timedelta(days=days)
        profiles = [
            ("demo", "Demo Student", "demo@moodloop.app", ["Lo-fi", "Bollywood", "Indie", "Classical"],
             ["Arijit Singh", "Prateek Kuhad"], ["Hindi", "English", "Instrumental"],
             {"stressed": 0.32, "happy": 0.16, "relaxed": 0.14, "sad": 0.12, "energetic": 0.12,
              "neutral": 0.08, "angry": 0.06}),
            ("ananya", "Ananya Rao", "ananya@moodloop.app", ["Pop", "Sandalwood", "Acoustic", "Indie", "Bollywood"],
             ["Vijay Prakash"], ["Kannada", "English"],
             {"happy": 0.3, "relaxed": 0.2, "stressed": 0.18, "sad": 0.12, "energetic": 0.1,
              "neutral": 0.06, "angry": 0.04}),
            ("rahul", "Rahul Verma", "rahul@moodloop.app", ["Rock", "Hip-Hop", "EDM", "Metal", "Bollywood"],
             ["Linkin Park", "Eminem"], ["English", "Hindi", "Instrumental"],
             {"energetic": 0.3, "angry": 0.18, "stressed": 0.18, "happy": 0.14, "neutral": 0.1,
              "sad": 0.06, "relaxed": 0.04}),
        ]
        texts = {
            "stressed": ["DBMS internals tomorrow and I haven't finished the syllabus",
                         "So many deadlines this week, I feel overwhelmed",
                         "really anxious about my placement interview",
                         "can't sleep, too much pressure from assignments",
                         "lab record submission and viva on the same day 😩"],
            "happy": ["I got selected for the internship!!", "Had an awesome day with friends 😊",
                      "Feeling great, finally finished the project", "Cleared my exam, so happy"],
            "sad": ["Feeling low today, I miss home", "I failed my test and feel really down",
                    "Kind of lonely this evening", "had a breakup, heartbroken 💔"],
            "relaxed": ["Lazy sunday, just chilling with some tea", "Rainy evening, feeling calm",
                        "On vacation, very peaceful"],
            "energetic": ["Heading to the gym, let's go 💪", "Feeling pumped for the match tonight",
                          "Super motivated and productive today"],
            "neutral": ["nothing much, regular day", "it's okay I guess", "meh, bored"],
            "angry": ["So annoyed at my teammate, he did nothing", "I'm fed up with this unfair grading 😡",
                      "really frustrated, the code keeps crashing"],
        }
        emos = list(texts)
        taste: dict = {}
        for (uname, full, email, genres, artists, langs, mix) in profiles:
            uid = self.db.create_user(uname, full, email, "demo123", rnd.randint(19, 22),
                                      genres, artists, langs,
                                      created_at=start.strftime("%Y-%m-%d %H:%M:%S"))
            for day in range(days):
                for _ in range(rnd.choice([0, 1, 1, 1, 2])):
                    hour = rnd.choice([8, 10, 13, 16, 19, 21, 22, 23, 0, 1])
                    when = start + timedelta(days=day, hours=hour, minutes=rnd.randint(0, 59))
                    at = when.strftime("%Y-%m-%d %H:%M:%S")
                    true_emo = rnd.choices(list(mix), weights=list(mix.values()))[0]
                    # weekday exam stress pattern for the demo user
                    if uname == "demo" and when.weekday() in (0, 1) and rnd.random() < 0.5:
                        true_emo = "stressed"
                    text = rnd.choice(texts[true_emo])
                    sess = f"s-{uname}-{day}-{hour}"
                    res = self.handle_message(uid, sess, text, at=at)
                    confirmed = true_emo if rnd.random() < 0.9 else rnd.choice(emos)
                    strategy = "uplift" if confirmed in ("sad", "stressed", "angry") and rnd.random() < 0.4 else "match"
                    self.bot_say(uid, sess, REPLIES[confirmed], at=at)
                    recs = self.confirm_and_recommend(uid, res["detection_id"], confirmed,
                                                      strategy, 5, at=at)
                    for r in recs:
                        t = (when + timedelta(minutes=rnd.randint(1, 30))).strftime("%Y-%m-%d %H:%M:%S")
                        key = (uname, r["genre"], confirmed)
                        if key not in taste:  # hidden per-user genre/mood affinity
                            taste[key] = rnd.uniform(-0.35, 0.25)
                        p_good = (0.05 + 0.6 * r["emotion_match"] + 0.15 * r["preference_weight"]
                                  + taste[key])
                        if rnd.random() < 0.15:
                            continue  # ignored
                        self.feedback(uid, r["rec_id"], "play", at=t)
                        if rnd.random() < p_good:
                            self.feedback(uid, r["rec_id"], "complete", listened_sec=200, at=t)
                            if rnd.random() < 0.45:
                                self.feedback(uid, r["rec_id"], "like", at=t)
                            if rnd.random() < 0.3:
                                self.feedback(uid, r["rec_id"], "rate", rating=rnd.choice([4, 5, 5]), at=t)
                        else:
                            self.feedback(uid, r["rec_id"], "skip", listened_sec=rnd.randint(5, 40), at=t)
                            if rnd.random() < 0.12:
                                self.feedback(uid, r["rec_id"], "dislike", at=t)
                            elif rnd.random() < 0.15:
                                self.feedback(uid, r["rec_id"], "rate", rating=rnd.choice([1, 2]), at=t)
