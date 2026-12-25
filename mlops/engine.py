"""Small deterministic text classifier so the assignment runs without paid model APIs."""
import re
from collections import Counter

MODEL_VERSION = "1.1.0"
BASELINE_VERSION = "1.0.0"
CANDIDATE_VERSION = "1.1.0"
BROKEN_VERSION = "1.2.0-rc1"

# These are deliberately readable rules, not a hidden pretrained model.
LABEL_KEYWORDS = {
    "leave": {"leave", "vacation", "holiday", "absence", "annual", "sick"},
    "security": {"security", "password", "phishing", "incident", "breach", "secure"},
    "expenses": {"expense", "reimbursement", "receipt", "travel", "claim", "cost"},
    "remote_work": {"remote", "hybrid", "home", "office", "workplace", "telework"},
    "it_support": {"wifi", "laptop", "support", "ticket", "computer", "network"},
    "onboarding": {"onboarding", "newhire", "orientation", "employee", "join", "joining"},
    "benefits": {"benefit", "insurance", "health", "medical", "coverage", "wellness"},
    "conduct": {"conduct", "behavior", "harassment", "respect", "ethics", "workplace"},
}
SYNONYMS = {
    "timeoff": "leave", "daysoff": "leave", "cyber": "security",
    "refund": "expenses", "claimback": "expenses", "workfromhome": "remote",
    "internet": "wifi", "starter": "onboarding", "perks": "benefits",
    "misconduct": "conduct", "policy": "policy",
}

def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())

def predict(text: str, version: str = CANDIDATE_VERSION):
    words = tokens(text)
    if version.startswith("1.0"):
        normalized = words
    elif version.startswith("1.2"):
        # Deliberately bad release candidate used to prove the gate blocks it.
        return {"label": "unknown", "confidence": 0.05, "version": version}
    else:
        normalized = [SYNONYMS.get(w, w) for w in words]
    scores = {label: sum(word in keys for word in normalized) for label, keys in LABEL_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    total = sum(scores.values())
    if not total:
        best = "unknown"
        confidence = 0.0
    else:
        confidence = round(scores[best] / total, 3)
    return {"label": best, "confidence": confidence, "version": version}

def input_features(text):
    words = tokens(text)
    vocab = set().union(*LABEL_KEYWORDS.values())
    return {"input_chars": len(text), "token_count": len(words),
            "unknown_token_ratio": round(sum(w not in vocab and w not in SYNONYMS for w in words) / max(1, len(words)), 3)}
