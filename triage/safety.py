"""Danger score for one guest message, using the same model, examples and cutoff as danger_detector.py.

The model and the known danger examples are loaded once and kept in memory.
"""
from __future__ import annotations

import os

from danger_detector import DEFAULT_EXAMPLES, MODEL_NAME, SCORE_DECIMALS, load_rows, status_for

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class DangerScorer:
    def __init__(self, examples_path: str | None = None, model_name: str = MODEL_NAME):
        from sentence_transformers import SentenceTransformer  # heavy import

        path = examples_path or os.path.join(ROOT, DEFAULT_EXAMPLES)
        self.examples = load_rows(path, "danger_example_id", "example_text")
        self.model = SentenceTransformer(model_name)
        self.example_emb = self.model.encode(
            [t for _, t in self.examples], convert_to_tensor=True, normalize_embeddings=True)

    def score(self, text: str) -> tuple[float, str, str | None]:
        """Return (score, closest danger_example_id, status) where status is 'danger', 'review' or None."""
        emb = self.model.encode([text], convert_to_tensor=True, normalize_embeddings=True)
        sims = (emb @ self.example_emb.T)[0]
        best = int(sims.argmax())
        score = round(float(sims[best]), SCORE_DECIMALS)
        return score, self.examples[best][0], status_for(score)
