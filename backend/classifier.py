from __future__ import annotations

import math
import os
import re
from collections import Counter
from dataclasses import dataclass

from .logger import logger


CATEGORIES = {
    "Complaint": "customer is unhappy complaint billing charge payment refund angry late poor service wrong duplicate deducted unacceptable dissatisfied",
    "Inquiry": "customer asking question how to what is where when help guidance pricing account setup status refund download explain",
    "Feature Request": "customer wants new feature suggestion add improve would like integration option export dark mode notification dashboard",
    "Bug Report": "customer reporting error crash not loading not working broken glitch bug failed stack trace login blank frozen outage",
    "Thank You": "customer expressing gratitude thanks appreciate good job love excellent helpful amazing best wonderful satisfied",
}

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "you", "your", "are", "was", "were",
    "have", "has", "had", "but", "not", "from", "can", "could", "would", "should",
    "our", "their", "about", "into", "there", "please", "been", "will", "just",
}

POSITIVE_WORDS = {
    "thanks", "thank", "appreciate", "great", "excellent", "love", "helpful", "happy",
    "awesome", "perfect", "good", "resolved", "smooth", "fantastic", "best", "amazing",
    "wonderful", "satisfied",
}
NEGATIVE_WORDS = {
    "angry", "bad", "broken", "bug", "crash", "crashed", "crashes", "crashing", "disappointed", "error",
    "failed", "frustrated", "hate", "issue", "late", "lost", "not", "problem",
    "refund", "terrible", "unable", "wrong", "urgent", "charged", "deducted", "duplicate",
    "unacceptable", "outage",
}
URGENT_WORDS = {"asap", "urgent", "emergency", "immediately", "critical", "now", "today"}


@dataclass
class ClassificationResult:
    category: str
    confidence: float
    sentiment: str
    urgency: str
    tags: list[str]
    scores: dict[str, float]


class TicketClassifier:
    def __init__(self) -> None:
        self.model = None
        self.category_embeddings = None
        self._load_embedding_model()

    def _load_embedding_model(self) -> None:
        if os.getenv("CALDER_DISABLE_EMBEDDINGS", "").lower() in {"1", "true", "yes"}:
            logger.info("Embedding model disabled by CALDER_DISABLE_EMBEDDINGS.")
            return

        try:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading sentence-transformers model all-MiniLM-L6-v2.")
            self.model = SentenceTransformer("all-MiniLM-L6-v2")
            labels = list(CATEGORIES.values())
            self.category_embeddings = self.model.encode(labels, normalize_embeddings=True)
        except Exception as exc:
            logger.warning("Falling back to keyword classifier: %s", exc)
            self.model = None
            self.category_embeddings = None

    @staticmethod
    def tokenize(text: str) -> list[str]:
        return [t for t in re.findall(r"[a-zA-Z][a-zA-Z0-9'-]{2,}", text.lower()) if t not in STOPWORDS]

    @staticmethod
    def cosine(vec_a: Counter, vec_b: Counter) -> float:
        shared = set(vec_a) & set(vec_b)
        numerator = sum(vec_a[t] * vec_b[t] for t in shared)
        denom_a = math.sqrt(sum(v * v for v in vec_a.values()))
        denom_b = math.sqrt(sum(v * v for v in vec_b.values()))
        return numerator / (denom_a * denom_b) if denom_a and denom_b else 0.0

    def _embedding_scores(self, text: str) -> dict[str, float] | None:
        if self.model is None or self.category_embeddings is None:
            return None

        import numpy as np

        message_embedding = self.model.encode([text], normalize_embeddings=True)[0]
        similarities = np.dot(self.category_embeddings, message_embedding)
        return {
            category: round(float(score), 4)
            for category, score in zip(CATEGORIES.keys(), similarities)
        }

    def _keyword_scores(self, text: str) -> dict[str, float]:
        text_vector = Counter(self.tokenize(text))
        scores = {}
        for category, description in CATEGORIES.items():
            base = self.cosine(text_vector, Counter(self.tokenize(description)))
            phrase_boost = 0.0
            lower = text.lower()
            question_context = any(x in lower for x in ["how", "what", "where", "when", "can you", "could you", "?"])
            if category == "Bug Report" and any(x in lower for x in ["bug", "crash", "error", "broken", "glitch", "fails", "failed", "not loading", "blank", "frozen", "cannot log", "can't log", "outage"]):
                phrase_boost += 0.36
            if category == "Complaint" and any(x in lower for x in ["angry", "disappointed", "terrible", "unhappy", "charged", "deducted", "billing", "duplicate", "wrong amount", "unacceptable", "late delivery", "poor service"]):
                phrase_boost += 0.22
            if category == "Complaint" and "refund" in lower and not question_context:
                phrase_boost += 0.16
            if category == "Feature Request" and any(x in lower for x in ["feature", "suggest", "add", "would like", "improve"]):
                phrase_boost += 0.28
            if category == "Feature Request" and any(x in lower for x in ["dark mode", "export option", "integration", "notifications", "please include", "wish there was"]):
                phrase_boost += 0.24
            if category == "Inquiry" and any(x in lower for x in ["how", "what", "where", "when", "can you", "could you", "help", "explain", "status", "download"]):
                phrase_boost += 0.24
            if category == "Inquiry" and "refund" in lower and question_context:
                phrase_boost += 0.24
            if category == "Thank You" and any(x in lower for x in ["thank", "thanks", "appreciate", "great job", "best app", "love your", "amazing", "excellent service"]):
                phrase_boost += 0.25
            scores[category] = round(min(base + phrase_boost, 1.0), 4)
        return scores

    def detect_sentiment(self, text: str) -> str:
        tokens = self.tokenize(text)
        positive = sum(1 for token in tokens if token in POSITIVE_WORDS)
        negative = sum(1 for token in tokens if token in NEGATIVE_WORDS)
        if positive > negative:
            return "positive"
        if negative > positive:
            return "negative"
        return "neutral"

    def detect_urgency(self, text: str) -> str:
        lower = text.lower()
        urgent_hits = sum(1 for word in URGENT_WORDS if word in lower)
        exclamation_boost = text.count("!") >= 2
        if urgent_hits >= 2 or exclamation_boost:
            return "high"
        if urgent_hits == 1:
            return "medium"
        return "normal"

    def extract_tags(self, text: str, limit: int = 6) -> list[str]:
        tokens = self.tokenize(text)
        counts = Counter(tokens)
        return [word for word, _ in counts.most_common(limit)]

    def classify(self, text: str) -> ClassificationResult:
        clean = text.strip()
        if not clean:
            raise ValueError("Ticket text cannot be empty.")

        scores = self._embedding_scores(clean) or self._keyword_scores(clean)
        category = max(scores, key=scores.get)
        raw_confidence = max(scores.values())

        if self.model is None:
            total = sum(max(score, 0.001) for score in scores.values())
            confidence = max(raw_confidence / total, 0.45)
        else:
            confidence = (raw_confidence + 1) / 2

        return ClassificationResult(
            category=category,
            confidence=round(min(max(confidence, 0.01), 0.99), 2),
            sentiment=self.detect_sentiment(clean),
            urgency=self.detect_urgency(clean),
            tags=self.extract_tags(clean),
            scores=scores,
        )


classifier = TicketClassifier()
