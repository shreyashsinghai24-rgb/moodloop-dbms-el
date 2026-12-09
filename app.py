"""
MoodLoop — Adaptive Emotion-Aware Music Recommendation & Digital Wellbeing Platform
Streamlit front-end.   Run:  streamlit run app.py
"""
from __future__ import annotations

import re
import sqlite3
import uuid
from pathlib import Path
from urllib.parse import quote_plus

import pandas as pd
import streamlit as st

from emotion import EMOJI, EMOTIONS, REPLIES, UPLIFT_TARGET
from reports import REPORTS
from services import MoodLoop

DATA_DIR = Path(__file__).parent / "data"
NEGATIVE = {"sad", "stressed", "angry"}

st.set_page_config(page_title="MoodLoop", page_icon="🎧", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@500;600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
  --ml-ink: #1E1B4B;
  --ml-muted: #6B6894;
  --ml-violet: #7C3AED;
  --ml-pink: #EC4899;
  --ml-card: rgba(255, 255, 255, 0.72);
  --ml-border: rgba(124, 58, 237, 0.14);
}

/* ---------- fonts (icon spans excluded so arrows/icons still render) ---------- */
html, body, .stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea,
.stApp button, .stApp div, .stApp span:not([data-testid="stIconMaterial"]):not(.material-symbols-rounded) {
  font-family: 'Plus Jakarta Sans', system-ui, sans-serif;
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .ml-hero, .ml-song,
[data-testid="stMetricValue"] {
  font-family: 'Outfit', 'Plus Jakarta Sans', sans-serif !important;
  letter-spacing: -0.01em;
}

/* ---------- background ---------- */
.stApp {
  background:
    radial-gradient(900px 500px at 8% -10%, rgba(167, 139, 250, 0.35), transparent 60%),
    radial-gradient(800px 500px at 100% 0%, rgba(244, 114, 182, 0.28), transparent 60%),
    radial-gradient(900px 600px at 50% 110%, rgba(96, 165, 250, 0.22), transparent 60%),
    linear-gradient(180deg, #FBFAFF 0%, #F6F2FF 100%);
  background-attachment: fixed;
  color: var(--ml-ink);
}
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp p, .stApp label, .stApp li { color: var(--ml-ink); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; max-width: 1200px; }

/* ---------- sidebar ---------- */
[data-testid="stSidebar"] {
  background: linear-gradient(185deg, #1E1B4B 0%, #3B1D78 55%, #6D28D9 100%);
  border-right: none;
}
[data-testid="stSidebar"] * { color: #F5F3FF !important; }
[data-testid="stSidebar"] [role="radiogroup"] label {
  padding: 10px 14px; border-radius: 12px; margin-bottom: 4px; transition: background .2s;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(255,255,255,0.10); }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
  background: rgba(255,255,255,0.18); box-shadow: inset 3px 0 0 #F0ABFC;
}
[data-testid="stSidebar"] .stButton > button {
  background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.25);
}
[data-testid="stSidebar"] .stButton > button:hover { background: rgba(255,255,255,0.2); }

/* ---------- cards: bordered containers, metrics, expanders, forms ---------- */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]),
[data-testid="stForm"] {
  background: var(--ml-card);
  backdrop-filter: blur(12px);
  border: 1px solid var(--ml-border) !important;
  border-radius: 20px !important;
  box-shadow: 0 10px 30px -12px rgba(76, 29, 149, 0.18);
}
[data-testid="stMetric"] {
  background: var(--ml-card); border: 1px solid var(--ml-border);
  border-radius: 18px; padding: 14px 18px;
  box-shadow: 0 8px 24px -14px rgba(76, 29, 149, 0.25);
}
[data-testid="stMetricLabel"] p { color: var(--ml-muted) !important; font-weight: 600; }
[data-testid="stMetricValue"] { color: var(--ml-violet); font-weight: 700; }
[data-testid="stExpander"] details {
  border-radius: 14px; border: 1px solid var(--ml-border); background: rgba(255,255,255,0.55);
}

/* ---------- buttons ---------- */
.stButton > button, .stFormSubmitButton > button, .stLinkButton > a {
  border-radius: 999px; font-weight: 600; border: 1px solid var(--ml-border);
  transition: transform .15s ease, box-shadow .15s ease;
}
.stButton > button:hover, .stFormSubmitButton > button:hover, .stLinkButton > a:hover {
  transform: translateY(-1px); box-shadow: 0 6px 16px -8px rgba(124, 58, 237, .6);
}
.stButton > button[kind="primary"], .stFormSubmitButton > button[kind="primaryFormSubmit"],
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {
  background: linear-gradient(90deg, var(--ml-violet), var(--ml-pink)) !important;
  color: #fff !important; border: none !important;
}

/* ---------- inputs ---------- */
.stTextInput input, .stNumberInput input, .stTextArea textarea,
[data-baseweb="select"] > div {
  border-radius: 12px !important; background: rgba(255,255,255,0.85) !important;
}

/* ---------- tabs ---------- */
.stTabs [data-baseweb="tab-list"] { gap: 6px; }
.stTabs [data-baseweb="tab"] {
  border-radius: 999px; padding: 6px 16px; background: rgba(255,255,255,0.55);
}
.stTabs [aria-selected="true"] { background: var(--ml-violet) !important; }
.stTabs [aria-selected="true"] p { color: #fff !important; }
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] { display: none; }

/* ---------- chat ---------- */
[data-testid="stChatMessage"] {
  background: rgba(255,255,255,0.75); border: 1px solid var(--ml-border);
  border-radius: 18px; padding: 12px 16px; box-shadow: 0 6px 18px -12px rgba(76,29,149,.25);
}
[data-testid="stChatInput"] textarea { font-size: 1rem; }
[data-testid="stChatInput"] > div { border-radius: 999px !important; border: 1px solid var(--ml-border) !important; }

/* ---------- progress bars ---------- */
.stProgress > div > div > div > div { background: linear-gradient(90deg, var(--ml-violet), var(--ml-pink)); }

/* ---------- custom MoodLoop classes ---------- */
.ml-hero-wrap { font-size: 3.2rem; font-weight: 800; margin: 0; line-height: 1.15; }
.ml-hero {
  font-weight: 800;
  background: linear-gradient(90deg, #6D28D9, #DB2777 60%, #F59E0B);
  -webkit-background-clip: text; background-clip: text; color: transparent !important;
}
.ml-sub { color: var(--ml-muted) !important; font-size: 1.1rem; margin-top: .3rem; }
.ml-chip {
  display: inline-block; padding: 3px 12px; border-radius: 999px; margin: 2px 6px 2px 0;
  background: linear-gradient(90deg, rgba(124,58,237,.12), rgba(236,72,153,.12));
  color: #6D28D9; font-size: .8rem; font-weight: 600;
}
.ml-song { font-weight: 700; font-size: 1.15rem; color: var(--ml-ink); }
.ml-meta { color: var(--ml-muted); font-size: .85rem; }
.ml-brand {
  font-family: 'Outfit', sans-serif; font-size: 1.7rem; font-weight: 800; letter-spacing: -0.02em;
}
</style>
""", unsafe_allow_html=True)


# ====================================================================== setup
@st.cache_resource(show_spinner="Setting up MoodLoop databases…")
def get_app() -> MoodLoop:
    ml = MoodLoop(DATA_DIR)
    ml.seed_demo()
    return ml


ml = get_app()
db = ml.db

ss = st.session_state
ss.setdefault("user", None)
ss.setdefault("session_id", uuid.uuid4().hex[:12])
ss.setdefault("pending", None)          # detection awaiting confirmation
ss.setdefault("active_detection", None)  # detection whose recs are shown


def chip(text: str) -> str:
    return f'<span class="ml-chip">{text}</span>'


# ====================================================================== auth
def auth_page():
    st.markdown('<p class="ml-hero-wrap">🎧 <span class="ml-hero">MoodLoop</span></p>'
                '<p class="ml-sub">Tell us how you feel. We\'ll find the music that fits.<br>'
                'Adaptive emotion-aware music recommendation &amp; digital wellbeing</p>',
                unsafe_allow_html=True)
    st.info("Demo accounts: **demo / demo123** (45 days of history), also **ananya** and **rahul** "
            "(same password).", icon="💡")

    tab_login, tab_reg = st.tabs(["Log in", "Create account"])
    with tab_login:
        with st.form("login"):
            u = st.text_input("Username", value="demo")
            p = st.text_input("Password", type="password", value="demo123")
            if st.form_submit_button("Log in", type="primary", use_container_width=True):
                user = db.authenticate(u, p)
                if user:
                    ss.user = user
                    ss.session_id = uuid.uuid4().hex[:12]
                    ss.pending = ss.active_detection = None
                    ml.log(user["user_id"], "login", session_id=ss.session_id)
                    st.rerun()
                else:
                    st.error("Invalid username or password.")

    with tab_reg:
        with st.form("register"):
            c1, c2 = st.columns(2)
            username = c1.text_input("Username*")
            full_name = c2.text_input("Full name*")
            email = c1.text_input("Email*")
            age = c2.number_input("Age", 10, 120, 20)
            pw = c1.text_input("Password*", type="password")
            pw2 = c2.text_input("Confirm password*", type="password")
            st.markdown("**Music preferences** — used to personalise recommendations")
            genres = st.multiselect("Favourite genres", db.names("genres"))
            languages = st.multiselect("Languages", db.names("languages"))
            artists = st.multiselect("Favourite artists", db.names("artists"))
            if st.form_submit_button("Create account", type="primary", use_container_width=True):
                if not all([username, full_name, email, pw]):
                    st.error("Please fill all required fields.")
                elif pw != pw2:
                    st.error("Passwords don't match.")
                elif len(pw) < 6:
                    st.error("Password must be at least 6 characters.")
                elif not re.fullmatch(r"[A-Za-z0-9_.]{3,30}", username):
                    st.error("Username: 3–30 letters, digits, _ or .")
                else:
                    try:
                        uid = db.create_user(username, full_name, email, pw, int(age),
                                             genres, artists, languages)
                    except sqlite3.IntegrityError as e:
                        msg = str(e)
                        st.error("Username or email already exists." if "UNIQUE" in msg
                                 else f"Invalid data: {msg}")
                    else:
                        ss.user = db.get_user(uid)
                        ml.log(uid, "register")
                        st.rerun()


# ====================================================================== chat
def render_rec_card(rec: pd.Series, uid: int):
    actions = db.rec_actions(int(rec.rec_id))
    with st.container(border=True):
        top, score_col = st.columns([4, 1])
        top.markdown(f'<div class="ml-song">{rec.rank_pos}. {rec.title}</div>'
                     f'<div class="ml-meta">{rec.artist} · {rec.genre} · {rec.language} · '
                     f'{rec.duration_sec // 60}:{rec.duration_sec % 60:02d}</div>',
                     unsafe_allow_html=True)
        score_col.metric("Match", f"{rec.score:.0%}")

        with st.expander("Why this song?"):
            st.caption(rec.explanation)
            c1, c2, c3 = st.columns(3)
            c1.progress(float(rec.emotion_match), text=f"Emotion match {rec.emotion_match:.0%}")
            c2.progress(float(rec.preference_weight), text=f"Your preferences {rec.preference_weight:.0%}")
            c3.progress(float(rec.history_score), text=f"Past response {rec.history_score:.0%}")

        rid = int(rec.rec_id)
        b = st.columns([1.2, 1, 1, 1, 1, 2.2])
        yt = "https://www.youtube.com/results?search_query=" + quote_plus(f"{rec.title} {rec.artist}")
        if b[0].button("▶ Play", key=f"play{rid}", use_container_width=True,
                       type="primary" if "play" not in actions else "secondary"):
            if "play" not in actions:
                ml.feedback(uid, rid, "play")
            ss[f"open{rid}"] = yt
            st.rerun()
        finished = bool(actions & {"complete", "skip"})
        if b[1].button("✅ Done", key=f"done{rid}", disabled=finished, use_container_width=True,
                       help="I listened to the whole song"):
            if "play" not in actions:
                ml.feedback(uid, rid, "play")
            ml.feedback(uid, rid, "complete", listened_sec=int(rec.duration_sec))
            st.rerun()
        if b[2].button("⏭ Skip", key=f"skip{rid}", disabled=finished, use_container_width=True):
            ml.feedback(uid, rid, "skip", listened_sec=0)
            st.toast("Skipped — I'll learn from that.")
            st.rerun()
        liked = bool(actions & {"like", "dislike"})
        if b[3].button("👍", key=f"like{rid}", disabled=liked, use_container_width=True):
            ml.feedback(uid, rid, "like")
            st.rerun()
        if b[4].button("👎", key=f"dis{rid}", disabled=liked, use_container_width=True,
                       help="Don't recommend this song again"):
            ml.feedback(uid, rid, "dislike")
            st.rerun()
        with b[5]:
            if "rate" in actions:
                r = db.one("SELECT rating FROM feedback WHERE rec_id=? AND action='rate'", (rid,))
                st.markdown("⭐" * int(r))
            else:
                rc1, rc2 = st.columns([2, 1])
                stars = rc1.selectbox("Rate", [5, 4, 3, 2, 1], key=f"stars{rid}",
                                      format_func=lambda x: "⭐" * x, label_visibility="collapsed")
                if rc2.button("Rate", key=f"rate{rid}", use_container_width=True):
                    ml.feedback(uid, rid, "rate", rating=int(stars))
                    st.rerun()
        if ss.get(f"open{rid}"):
            st.link_button("🎵 Open on YouTube", ss[f"open{rid}"])
        if actions:
            st.caption("Logged: " + ", ".join(sorted(actions)))


def chat_page():
    uid = ss.user["user_id"]
    st.markdown("### 💬 How are you feeling?")
    st.caption("Tell me about your day. I'll guess your mood, you confirm it, and I'll pick songs for you.")

    for m in ml.chat_history(uid, ss.session_id):
        with st.chat_message(m["role"], avatar="🧑" if m["role"] == "user" else "🎧"):
            st.write(m["text"])

    if not ml.chat_history(uid, ss.session_id):
        with st.chat_message("assistant", avatar="🎧"):
            st.write(f"Hey {ss.user['full_name'].split()[0]}! What's on your mind today?")

    # ---------- human-in-the-loop validation ----------
    p = ss.pending
    if p:
        with st.container(border=True):
            st.markdown(f"#### I sense you're feeling **{EMOJI[p['emotion']]} {p['emotion']}** "
                        f"<span class='ml-meta'>({p['confidence']:.0%} confident)</span>",
                        unsafe_allow_html=True)
            if p["evidence"]:
                st.markdown("Based on: " + "".join(chip(e) for e in p["evidence"]), unsafe_allow_html=True)
            scores = pd.Series(p["scores"]).sort_values(ascending=False)
            if _supports_horizontal():
                st.bar_chart(scores, height=170, horizontal=True)
            else:
                st.bar_chart(scores, height=170)

            c1, c2 = st.columns(2)
            confirmed = c1.selectbox(
                "Is that right? Confirm or correct it:", EMOTIONS,
                index=EMOTIONS.index(p["emotion"]),
                format_func=lambda e: f"{EMOJI[e]} {e}" + ("  (detected)" if e == p["emotion"] else ""))
            strategy = "match"
            if confirmed in NEGATIVE:
                choice = c2.radio(
                    "What would help right now?",
                    ["Music that matches how I feel",
                     f"Help me feel more {UPLIFT_TARGET[confirmed]}"],
                    help="'Uplift' follows the iso-principle: start near your mood, then gently shift it.")
                strategy = "uplift" if choice.startswith("Help") else "match"
            if st.button("🎶 Get my songs", type="primary"):
                recs = ml.confirm_and_recommend(uid, p["detection_id"], confirmed, strategy, k=6)
                corrected = confirmed != p["emotion"]
                msg = (f"Thanks for correcting me — noted as **{confirmed}**. " if corrected else "") \
                    + REPLIES[confirmed] + f" Here are {len(recs)} songs for you 👇"
                ml.bot_say(uid, ss.session_id, msg, detection_id=p["detection_id"],
                           confirmed=confirmed, corrected=corrected, strategy=strategy)
                ss.active_detection = p["detection_id"]
                ss.pending = None
                st.rerun()

    # ---------- recommendations ----------
    if ss.active_detection and not ss.pending:
        recs = db.recs_for_detection(ss.active_detection)
        if not recs.empty:
            st.markdown("#### 🎵 Your recommendations")
            for _, rec in recs.iterrows():
                render_rec_card(rec, uid)

    text = st.chat_input("e.g. I have three assignments due tomorrow and I'm exhausted")
    if text:
        res = ml.handle_message(uid, ss.session_id, text.strip())
        ss.pending = res
        ss.active_detection = None
        st.rerun()


def _supports_horizontal() -> bool:
    import inspect
    return "horizontal" in inspect.signature(st.bar_chart).parameters


# ====================================================================== history
def history_page():
    uid = ss.user["user_id"]
    st.markdown("### 📜 My history")
    t1, t2, t3 = st.tabs(["Listening history", "Mood detections", "Chat log (NoSQL)"])
    with t1:
        st.dataframe(db.q(REPORTS["1. Listening history (latest 50)"][0], {"uid": uid}),
                     use_container_width=True, hide_index=True)
    with t2:
        df = db.q("""SELECT detected_at, predicted, confidence, confirmed, validation
                     FROM v_detection_audit WHERE username = ?
                     ORDER BY detection_id DESC""", (ss.user["username"],))
        c1, c2, c3 = st.columns(3)
        done = df[df.validation != "pending"]
        c1.metric("Detections", len(df))
        c2.metric("Accepted as-is", f"{(done.validation == 'accepted').mean():.0%}" if len(done) else "–")
        c3.metric("Corrected by you", int((done.validation == "corrected").sum()))
        st.dataframe(df, use_container_width=True, hide_index=True)
    with t3:
        docs = ml.chat_history(uid, limit=100)
        st.caption(f"Stored in: {ml.docs.backend} → collection `chat_messages`")
        if not docs:
            st.info("No chat messages yet. Type how you feel on the 💬 Mood chat page and "
                    "your messages will be stored here as NoSQL documents.")
        if docs:
            st.dataframe(pd.DataFrame([{
                "time": d.get("ts"), "role": d.get("role"), "text": d.get("text"),
                "top_scores": ", ".join(f"{k} {v:.2f}" for k, v in sorted(
                    (d.get("emotion_scores") or {}).items(), key=lambda kv: -kv[1])[:3]),
            } for d in docs]), use_container_width=True, hide_index=True)
            with st.expander("Raw document example"):
                st.json({k: v for k, v in docs[0].items()})


# ====================================================================== wellbeing
def wellbeing_page():
    uid = ss.user["user_id"]
    st.markdown("### 🌱 Digital wellbeing")
    df = db.q("""
        SELECT d.detected_at, date(d.detected_at) AS day,
               CAST(strftime('%H', d.detected_at) AS INT) AS hour,
               e.name AS mood, e.valence
        FROM emotion_detections d JOIN emotions e ON e.emotion_id = d.confirmed_emotion_id
        WHERE d.user_id = ? ORDER BY d.detected_at""", (uid,))
    if df.empty:
        st.info("Chat with MoodLoop a few times and your mood insights will show up here.")
        return
    df["detected_at"] = pd.to_datetime(df.detected_at)
    now = df.detected_at.max()
    last7 = df[df.detected_at > now - pd.Timedelta(days=7)]
    prev7 = df[(df.detected_at <= now - pd.Timedelta(days=7)) & (df.detected_at > now - pd.Timedelta(days=14))]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Check-ins (7 days)", len(last7), len(last7) - len(prev7))
    neg7 = last7.mood.isin(NEGATIVE).mean() if len(last7) else 0
    negp = prev7.mood.isin(NEGATIVE).mean() if len(prev7) else 0
    c2.metric("Difficult moods (7 days)", f"{neg7:.0%}", f"{(neg7 - negp) * 100:+.0f} pts",
              delta_color="inverse")
    c3.metric("Avg mood score (7 days)", f"{last7.valence.mean():+.2f}" if len(last7) else "–",
              f"{last7.valence.mean() - prev7.valence.mean():+.2f}" if len(prev7) and len(last7) else None)
    c4.metric("Most common mood", f"{EMOJI[df.mood.mode()[0]]} {df.mood.mode()[0]}")

    if len(last7) >= 3 and neg7 >= 0.6:
        st.warning("You've had a lot of heavy days this week. Music can help, but so can talking to "
                   "someone — a friend, family member, mentor or your college counsellor. "
                   "Taking short breaks and getting some sleep matter too. 💜", icon="🌧️")

    st.markdown("##### Mood score over time  (−1 unpleasant … +1 pleasant)")
    daily = df.groupby("day").valence.mean().rename("daily mood").to_frame()
    daily["7-day average"] = daily["daily mood"].rolling(7, min_periods=1).mean()
    st.line_chart(daily, height=260)

    a, b = st.columns(2)
    with a:
        st.markdown("##### Mood mix by week")
        df["week"] = df.detected_at.dt.strftime("%Y-W%W")
        st.bar_chart(pd.crosstab(df.week, df.mood), height=280)
    with b:
        st.markdown("##### When does stress show up?")
        wd = df.assign(weekday=df.detected_at.dt.day_name().str[:3])
        order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        stress = (wd.assign(stressed=wd.mood.eq("stressed"))
                  .groupby("weekday").stressed.mean().reindex(order).fillna(0) * 100)
        st.bar_chart(stress.rename("% of check-ins stressed"), height=280)

    # insights
    tips = []
    if stress.max() > 0:
        tips.append(f"Stress peaks on **{stress.idxmax()}** ({stress.max():.0f}% of check-ins). "
                    "Maybe plan lighter tasks or a calming playlist then.")
    late = df[df.hour.isin([23, 0, 1, 2, 3])]
    if len(late) >= 3:
        tips.append(f"**{len(late)}** check-ins happened late at night (11 pm–3 am). "
                    f"{late.mood.isin(NEGATIVE).mean():.0%} of those were difficult moods — sleep helps!")
    best = db.q("""SELECT d.strategy, AVG(o.completed + o.liked) AS eff, COUNT(*) n
                   FROM v_rec_outcomes o JOIN emotion_detections d USING(detection_id)
                   WHERE o.user_id = ? AND d.confirmed_emotion_id IN
                         (SELECT emotion_id FROM emotions WHERE name IN ('sad','stressed','angry'))
                   GROUP BY d.strategy""", (uid,))
    if len(best) == 2 and best.n.min() >= 5:
        w = best.sort_values("eff").iloc[-1].strategy
        tips.append("On tough days, **" + ("mood-lifting (uplift)" if w == "uplift" else "mood-matching")
                    + "** songs have worked better for you.")
    if tips:
        st.markdown("##### 💡 Insights")
        for t in tips:
            st.markdown("- " + t)


# ====================================================================== analytics
def analytics_page():
    st.markdown("### 📊 Recommendation analytics")
    st.caption("Platform-wide, computed live from SQL views (`v_rec_outcomes`, `v_genre_effectiveness`, "
               "`v_detection_audit`).")
    k = db.q("""SELECT (SELECT COUNT(*) FROM users) users,
                       (SELECT COUNT(*) FROM emotion_detections) detections,
                       (SELECT COUNT(*) FROM recommendations) recs,
                       (SELECT COUNT(*) FROM feedback) events""").iloc[0]
    acc = db.q("""SELECT AVG(validation='accepted') a FROM v_detection_audit
                  WHERE validation <> 'pending'""").a[0]
    c = st.columns(5)
    c[0].metric("Users", int(k.users))
    c[1].metric("Emotion detections", int(k.detections))
    c[2].metric("Recommendations", int(k.recs))
    c[3].metric("Feedback events", int(k.events))
    c[4].metric("AI emotion accuracy", f"{acc:.0%}" if acc is not None else "–",
                help="Share of detections the user accepted without correcting")

    a, b = st.columns(2)
    with a:
        st.markdown("##### Mood distribution")
        md = db.q(REPORTS["4. Mood distribution (confirmed emotions)"][0])
        st.bar_chart(md.set_index("mood").sessions, height=280)
    with b:
        st.markdown("##### Skip vs completion rate by mood")
        sc = db.q(REPORTS["6. Skip & completion rate per emotion"][0])
        st.bar_chart(sc.set_index("emotion")[["completion_pct", "skip_pct"]], height=280)

    st.markdown("##### Which genres work for which mood?  (net effect = complete + like − skip − dislike)")
    ge = db.q("SELECT * FROM v_genre_effectiveness WHERE recs >= 2")
    if not ge.empty:
        piv = ge.pivot(index="genre", columns="emotion", values="net_effect")
        st.dataframe(piv.style.format("{:+.2f}", na_rep="–").map(_heat),
                     use_container_width=True)

    a, b = st.columns(2)
    with a:
        st.markdown("##### Emotion validation (predicted vs confirmed)")
        conf = db.q("""SELECT predicted, confirmed, COUNT(*) n FROM v_detection_audit
                       WHERE validation <> 'pending' GROUP BY predicted, confirmed""")
        if not conf.empty:
            st.dataframe(conf.pivot(index="predicted", columns="confirmed", values="n").fillna(0)
                         .astype(int), use_container_width=True)
    with b:
        st.markdown("##### Genres needing re-ranking")
        st.dataframe(db.q(REPORTS["7. Genres needing re-ranking (skip rate > 40% for a mood)"][0]),
                     use_container_width=True, hide_index=True)


def _heat(v):
    if pd.isna(v):
        return ""
    if v >= 0:
        return f"background-color: rgba(46, 160, 67, {min(abs(v), 1.5) / 1.8:.2f})"
    return f"background-color: rgba(218, 54, 51, {min(abs(v), 1.5) / 1.8:.2f})"


# ====================================================================== SQL reports
def reports_page():
    uid = ss.user["user_id"]
    st.markdown("### 🧮 SQL reports")
    name = st.selectbox("Report", list(REPORTS))
    sql, concept = REPORTS[name]
    st.caption(f"Concept: **{concept}**")
    st.code(sql.strip(), language="sql")
    st.dataframe(db.q(sql, {"uid": uid}), use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("#### Query console (read-only)")
    q = st.text_area("SELECT / WITH queries only", height=120,
                     value="SELECT g.name AS genre, COUNT(*) AS songs, ROUND(AVG(energy),2) AS avg_energy\n"
                           "FROM songs s JOIN genres g USING(genre_id)\nGROUP BY g.name ORDER BY songs DESC;")
    if st.button("Run query"):
        if not re.match(r"^\s*(select|with)\b", q, re.I) or ";" in q.strip().rstrip(";"):
            st.error("Only a single SELECT / WITH statement is allowed here.")
        else:
            try:
                ro = sqlite3.connect(f"file:{db.path}?mode=ro", uri=True)
                st.dataframe(pd.read_sql_query(q, ro), use_container_width=True, hide_index=True)
                ro.close()
            except Exception as e:
                st.error(f"SQL error: {e}")


# ====================================================================== database explorer
ER_DOT = """
digraph G {
  rankdir=LR; node [shape=record, fontsize=10, fontname="Helvetica"];
  users [label="{users|PK user_id\\lusername (U)\\lemail (U)\\lpassword_hash\\lage\\l}"];
  emotions [label="{emotions|PK emotion_id\\lname (U)\\lvalence\\larousal\\l}"];
  genres [label="{genres|PK genre_id\\lname (U)\\l}"];
  languages [label="{languages|PK language_id\\lname (U)\\l}"];
  artists [label="{artists|PK artist_id\\lname (U)\\l}"];
  songs [label="{songs|PK song_id\\ltitle\\lFK artist_id\\lFK genre_id\\lFK language_id\\lenergy, valence\\l}"];
  song_emotion_map [label="{song_emotion_map|PK,FK song_id\\lPK,FK emotion_id\\lsuitability\\l}"];
  user_genre_pref [label="{user_genre_pref|PK,FK user_id\\lPK,FK genre_id\\lweight\\l}"];
  user_artist_pref [label="{user_artist_pref|PK,FK user_id\\lPK,FK artist_id\\l}"];
  user_language_pref [label="{user_language_pref|PK,FK user_id\\lPK,FK language_id\\l}"];
  emotion_detections [label="{emotion_detections|PK detection_id\\lFK user_id\\lchat_doc_id → NoSQL\\lFK predicted_emotion_id\\lconfidence\\lFK confirmed_emotion_id\\lstrategy\\l}"];
  recommendations [label="{recommendations|PK rec_id\\lFK detection_id\\lFK song_id\\lrank_pos, score\\lemotion_match\\lpreference_weight\\lhistory_score\\lexplanation\\l}"];
  feedback [label="{feedback|PK feedback_id\\lFK rec_id\\laction\\lrating\\llistened_sec\\l}"];
  chat [label="{NoSQL: chat_messages|_id\\luser_id, session_id\\lrole, text\\lemotion_scores\\{\\}\\levidence[ ]\\l}", style=dashed];
  artists -> songs; genres -> songs; languages -> songs;
  songs -> song_emotion_map; emotions -> song_emotion_map;
  users -> user_genre_pref; genres -> user_genre_pref;
  users -> user_artist_pref; artists -> user_artist_pref;
  users -> user_language_pref; languages -> user_language_pref;
  users -> emotion_detections; emotions -> emotion_detections;
  chat -> emotion_detections [style=dashed];
  emotion_detections -> recommendations; songs -> recommendations;
  recommendations -> feedback;
}
"""


def database_page():
    st.markdown("### 🗄️ Database")
    c1, c2 = st.columns(2)
    c1.success(f"**SQL:** SQLite · `{Path(db.path).name}` · 3NF · FKs, CHECKs, triggers, views", icon="🧱")
    c2.success(f"**NoSQL:** {ml.docs.backend} · collections `chat_messages`, `activity_log`", icon="📄")

    t1, t2, t3, t4 = st.tabs(["ER diagram", "Tables", "Schema DDL", "NoSQL documents"])
    with t1:
        st.graphviz_chart(ER_DOT, use_container_width=True)
    with t2:
        tables = db.q("SELECT name, type FROM sqlite_master WHERE type IN ('table','view') "
                      "AND name NOT LIKE 'sqlite_%' ORDER BY type, name")
        tables["rows"] = [db.one(f'SELECT COUNT(*) FROM "{n}"') for n in tables.name]
        st.dataframe(tables, use_container_width=True, hide_index=True)
        pick = st.selectbox("Browse", tables.name)
        st.dataframe(db.q(f'SELECT * FROM "{pick}" LIMIT 200'), use_container_width=True, hide_index=True)
    with t3:
        st.code((Path(__file__).parent / "schema.sql").read_text(), language="sql")
    with t4:
        coll = st.radio("Collection", ["chat_messages", "activity_log"], horizontal=True)
        scope = st.radio("Show", ["My documents", "All users"], horizontal=True)
        total = ml.docs.count(coll)
        mine = ml.docs.count(coll, {"user_id": ss.user["user_id"]})
        st.caption(f"{total} documents in `{coll}` · {mine} belong to you")
        flt = {"user_id": ss.user["user_id"]} if scope == "My documents" else {}
        docs = ml.docs.find(coll, flt, descending=True, limit=10)
        if not docs and scope == "My documents":
            st.info("You don't have any documents here yet. Chat on the 💬 Mood chat page "
                    "(and use the song buttons for activity_log) to create some. "
                    "Showing the latest documents from all users instead.")
            docs = ml.docs.find(coll, {}, descending=True, limit=10)
        if not docs:
            st.warning("This collection is empty. The app may have just restarted; "
                       "chat on the 💬 Mood chat page to add documents.")
        if docs:
            st.dataframe(pd.DataFrame([{k: (str(v) if isinstance(v, (dict, list)) else v)
                                        for k, v in d.items()} for d in docs]),
                         use_container_width=True, hide_index=True)
            st.markdown("**Raw JSON documents**")
            for d in docs:
                st.json(d, expanded=False)


# ====================================================================== profile
def profile_page():
    uid = ss.user["user_id"]
    st.markdown("### ⚙️ Profile & preferences")
    u = db.get_user(uid)
    st.write(f"**{u['full_name']}** · @{u['username']} · {u['email']} · joined {u['created_at'][:10]}")
    prefs = db.get_preferences(uid)
    genres = st.multiselect("Favourite genres", db.names("genres"), default=list(prefs["genres"]))
    weights = {}
    if genres:
        st.caption("How much do you like each genre?")
        cols = st.columns(min(4, len(genres)))
        for i, g in enumerate(genres):
            weights[g] = cols[i % len(cols)].slider(g, 0.0, 1.0, float(prefs["genres"].get(g, 1.0)), 0.1)
    languages = st.multiselect("Languages", db.names("languages"), default=prefs["languages"])
    artists = st.multiselect("Favourite artists", db.names("artists"), default=prefs["artists"])
    if st.button("Save preferences", type="primary"):
        db.set_preferences(uid, genres, artists, languages, weights)
        ml.log(uid, "update_preferences", genres=genres, languages=languages)
        st.success("Saved — your next recommendations will use these.")

    st.divider()
    st.markdown("##### Privacy")
    st.caption("Your chats and mood data are only used to personalise your recommendations.")
    if st.button("🗑️ Delete my chat history (NoSQL)"):
        ml.docs.delete_many("chat_messages", {"user_id": uid})
        st.success("Chat messages deleted. Your mood and listening records are kept for your history.")


# ====================================================================== router
if not ss.user:
    auth_page()
    st.stop()

PAGES = {"💬 Mood chat": chat_page, "📜 My history": history_page, "🌱 Wellbeing": wellbeing_page,
         "📊 Analytics": analytics_page, "🧮 SQL reports": reports_page,
         "🗄️ Database": database_page, "⚙️ Profile": profile_page}

with st.sidebar:
    st.markdown('<div class="ml-brand">🎧 MoodLoop</div>', unsafe_allow_html=True)
    st.caption(f"Signed in as **{ss.user['full_name']}**")
    page = st.radio("Navigate", list(PAGES), label_visibility="collapsed")
    st.divider()
    if st.button("🆕 New chat session", use_container_width=True):
        ss.session_id = uuid.uuid4().hex[:12]
        ss.pending = ss.active_detection = None
        st.rerun()
    if st.button("Log out", use_container_width=True):
        ss.user = None
        ss.pending = ss.active_detection = None
        st.rerun()
    st.caption(f"SQL: SQLite  ·  NoSQL: {ml.docs.backend}")

PAGES[page]()
