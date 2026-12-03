"""
Emotion-analysis component.

A transparent lexicon-based classifier (no external model download needed) that
handles phrases, negation ("not happy"), intensifiers ("really stressed"),
diminishers ("a bit sad") and emojis. It returns a probability per emotion,
the top emotion, a confidence value and the words that triggered it so the UI
can explain *why* it guessed that mood.

It is deliberately swappable: any function returning the same dict (e.g. a
HuggingFace transformer) can replace `detect_emotion`.
"""
from __future__ import annotations

import math
import re

EMOTIONS = ["happy", "sad", "stressed", "angry", "relaxed", "energetic", "neutral"]

EMOJI = {
    "happy": "😊", "sad": "😢", "stressed": "😰", "angry": "😠",
    "relaxed": "😌", "energetic": "⚡", "neutral": "😐",
}

# Multi-word phrases are matched before single words.
LEXICON: dict[str, dict[str, float]] = {
    "happy": {
        "happy": 2, "glad": 1.5, "joy": 2, "joyful": 2, "great": 1.2, "awesome": 1.5,
        "amazing": 1.5, "wonderful": 1.5, "excited": 1.2, "cheerful": 2, "delighted": 2,
        "good": 0.8, "love": 1, "loved": 1, "fantastic": 1.5, "grateful": 1.5,
        "proud": 1.5, "yay": 2, "celebrate": 1.5, "celebrating": 1.5, "fun": 1.2,
        "smile": 1.2, "smiling": 1.2, "laugh": 1.2, "blessed": 1.5, "content": 1,
        "got selected": 2.5, "passed": 1.5, "won": 1.5, "best day": 2.5, "feeling good": 2,
        "nailed it": 2, "placement": 0.8, "birthday": 1,
    },
    "sad": {
        "sad": 2, "unhappy": 2, "down": 1, "depressed": 2.5, "lonely": 2, "alone": 1.2,
        "cry": 2, "crying": 2, "cried": 2, "heartbroken": 2.5, "miss": 1.2, "missing": 1.2,
        "hurt": 1.5, "upset": 1.5, "gloomy": 2, "hopeless": 2.5, "empty": 1.5, "lost": 1,
        "failed": 1.5, "fail": 1.2, "breakup": 2.5, "broke up": 2.5, "disappointed": 2,
        "low": 1, "blue": 0.8, "tears": 2, "grief": 2.5, "sorrow": 2.5, "rejected": 2,
        "feeling low": 2.5, "let down": 2, "homesick": 2,
    },
    "stressed": {
        "stressed": 2.5, "stress": 2, "anxious": 2.5, "anxiety": 2.5, "worried": 2,
        "worry": 2, "nervous": 2, "pressure": 1.8, "overwhelmed": 2.5, "tense": 2,
        "panic": 2.5, "deadline": 1.8, "deadlines": 1.8, "exam": 1.5, "exams": 1.5,
        "assignment": 1.2, "assignments": 1.2, "tired": 1, "exhausted": 1.5, "burnout": 2.5,
        "burnt out": 2.5, "can't sleep": 2, "cannot sleep": 2, "too much work": 2.5,
        "restless": 1.8, "scared": 1.5, "afraid": 1.5, "viva": 1.2, "interview": 1,
        "submission": 1.2, "backlog": 1.5, "fear": 1.5, "headache": 1,
    },
    "angry": {
        "angry": 2.5, "mad": 2, "furious": 3, "annoyed": 2, "irritated": 2, "hate": 2,
        "frustrated": 2, "frustrating": 2, "rage": 3, "pissed": 2.5, "unfair": 1.8,
        "fed up": 2.5, "sick of": 2, "argument": 1.5, "fight": 1.5, "fought": 1.5,
        "yelled": 2, "shouted": 2, "betrayed": 2, "disgusted": 2, "outraged": 3,
    },
    "relaxed": {
        "relaxed": 2.5, "calm": 2, "peaceful": 2.5, "chill": 2, "chilling": 2,
        "rest": 1.2, "resting": 1.5, "lazy": 1.2, "cozy": 1.8, "comfortable": 1.5,
        "serene": 2.5, "unwind": 2, "unwinding": 2, "rainy": 1, "rain": 0.8,
        "sunday": 1, "weekend": 0.8, "breeze": 1.2, "tea": 0.8, "coffee": 0.5,
        "slow": 0.8, "quiet": 1.2, "meditate": 2, "meditating": 2, "at ease": 2,
        "laid back": 2, "free": 0.8, "holiday": 1.2, "vacation": 1.2, "sleepy": 1,
    },
    "energetic": {
        "energetic": 2.5, "energy": 1.5, "pumped": 2.5, "hyped": 2.5, "workout": 2,
        "gym": 2, "run": 1.2, "running": 1.5, "dance": 2, "dancing": 2, "party": 2,
        "motivated": 2, "productive": 1.5, "active": 1.5, "fired up": 2.5, "lets go": 2,
        "let's go": 2, "ready": 1, "power": 1, "strong": 1, "unstoppable": 2.5,
        "road trip": 2, "drive": 1, "cricket": 1, "football": 1, "match": 0.6,
    },
    "neutral": {
        "okay": 1.2, "ok": 1.2, "fine": 1.2, "normal": 1.5, "nothing much": 2,
        "usual": 1.2, "meh": 1.5, "so so": 1.5, "alright": 1, "average": 1.2,
        "bored": 1.2, "boring": 1.2, "nothing special": 2, "regular day": 2,
    },
}

EMOJI_LEX = {
    "😊": "happy", "😀": "happy", "😁": "happy", "😄": "happy", "🥳": "happy", "❤️": "happy",
    "😢": "sad", "😭": "sad", "💔": "sad", "😞": "sad", "😔": "sad",
    "😰": "stressed", "😟": "stressed", "😩": "stressed", "😫": "stressed", "🤯": "stressed",
    "😠": "angry", "😡": "angry", "🤬": "angry",
    "😌": "relaxed", "🧘": "relaxed", "☕": "relaxed",
    "⚡": "energetic", "💪": "energetic", "🔥": "energetic", "🏃": "energetic",
    "😐": "neutral", "🙂": "neutral",
}

NEGATORS = {"not", "no", "never", "dont", "don't", "isnt", "isn't", "wasnt", "wasn't",
            "aint", "ain't", "cant", "can't", "hardly", "barely", "nor", "without"}
INTENSIFIERS = {"very": 1.5, "really": 1.5, "so": 1.4, "extremely": 1.8, "too": 1.4,
                "super": 1.6, "totally": 1.5, "completely": 1.6, "absolutely": 1.7,
                "incredibly": 1.8, "highly": 1.4, "damn": 1.5}
DIMINISHERS = {"bit": 0.6, "little": 0.6, "slightly": 0.5, "somewhat": 0.7,
               "kinda": 0.7, "kind": 0.8, "sort": 0.8, "mildly": 0.5}

# Where a negated emotion's weight goes ("not happy" -> sad, "not stressed" -> relaxed)
NEGATION_FLIP = {"happy": "sad", "sad": "neutral", "stressed": "relaxed", "angry": "neutral",
                 "relaxed": "stressed", "energetic": "neutral", "neutral": "neutral"}

_TOKEN_RE = re.compile(r"[a-z']+")


def _phrase_index() -> list[tuple[list[str], str, float]]:
    items = []
    for emo, words in LEXICON.items():
        for phrase, w in words.items():
            items.append((phrase.split(), emo, w))
    items.sort(key=lambda t: -len(t[0]))  # longest phrases first
    return items


_PHRASES = _phrase_index()


def detect_emotion(text: str) -> dict:
    """Return {'emotion', 'confidence', 'scores', 'evidence'}."""
    lowered = text.lower()
    tokens = _TOKEN_RE.findall(lowered.replace("’", "'"))
    raw = {e: 0.0 for e in EMOTIONS}
    evidence: list[str] = []
    used = [False] * len(tokens)

    i = 0
    while i < len(tokens):
        hit = None
        for words, emo, w in _PHRASES:
            n = len(words)
            if tokens[i:i + n] == words and not any(used[i:i + n]):
                hit = (n, emo, w, " ".join(words))
                break
        if not hit:
            i += 1
            continue
        n, emo, w, phrase = hit
        for k in range(i, i + n):
            used[k] = True

        window = tokens[max(0, i - 3):i]
        mult = 1.0
        for t in window:
            mult *= INTENSIFIERS.get(t, 1.0) * DIMINISHERS.get(t, 1.0)
        negated = any(t in NEGATORS for t in window)
        target = NEGATION_FLIP[emo] if negated else emo
        weight = w * mult * (0.8 if negated else 1.0)
        raw[target] += weight
        evidence.append(f"not {phrase}" if negated else phrase)
        i += n

    for ch, emo in EMOJI_LEX.items():
        c = lowered.count(ch)
        if c:
            raw[emo] += 2.0 * c
            evidence.append(ch)

    if "!" in text and raw["happy"] + raw["energetic"] + raw["angry"] > 0:
        top = max(("happy", "energetic", "angry"), key=lambda e: raw[e])
        raw[top] *= 1.15

    total = sum(raw.values())
    if total == 0:
        scores = {e: (0.40 if e == "neutral" else 0.10) for e in EMOTIONS}
        return {"emotion": "neutral", "confidence": 0.40, "scores": scores, "evidence": []}

    # Softmax over evidence strength with a small prior on neutral
    raw["neutral"] += 0.3
    temp = 1.2
    exps = {e: math.exp(v / temp) for e, v in raw.items()}
    z = sum(exps.values())
    scores = {e: round(v / z, 4) for e, v in exps.items()}
    emotion = max(scores, key=scores.get)
    return {"emotion": emotion, "confidence": round(scores[emotion], 3),
            "scores": scores, "evidence": evidence}


# Supportive chatbot replies -------------------------------------------------
REPLIES = {
    "happy": "Love that energy! Let's keep the good vibes going.",
    "sad": "I'm sorry you're feeling this way. It's okay to take it slow — music can keep you company.",
    "stressed": "That sounds like a lot to carry. Let's find something to help you breathe a little easier.",
    "angry": "That sounds really frustrating. Want something to let it out, or something to cool down?",
    "relaxed": "Sounds peaceful. Let's keep that calm going.",
    "energetic": "You're fired up! Let's match that pace.",
    "neutral": "Got it — a regular kind of day. Let me find something that fits.",
}

# "Uplift" strategy (iso-principle): start near the mood, then steer toward a target
UPLIFT_TARGET = {"sad": "relaxed", "stressed": "relaxed", "angry": "relaxed",
                 "neutral": "happy", "happy": "happy", "relaxed": "relaxed",
                 "energetic": "energetic"}
