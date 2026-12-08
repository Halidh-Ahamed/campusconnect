"""
Text embedding backends behind one interface: `encode(list[str]) -> L2-normalised np.ndarray`.

  minilm        sentence-transformers/all-MiniLM-L6-v2 (best quality, needs torch, ~90 MB model)
  model2vec     minishlab/potion-base-8M static embeddings (no torch, ~30 MB, very fast)
  tfidf-hash    hashed word + character n-gram TF-IDF (no model, handles unseen words)
  tfidf-labels  original fallback: TF-IDF fitted only on label/skill descriptions (legacy)

`load_embedder("auto")` tries minilm -> model2vec -> tfidf-labels.
eval/embedding_benchmark.py compares them on the labelled ideas.
"""
from __future__ import annotations

import logging
import re

import numpy as np

log = logging.getLogger("campusconnect.embeddings")

MINILM_ID = "sentence-transformers/all-MiniLM-L6-v2"
MODEL2VEC_ID = "minishlab/potion-base-8M"


def _normalise(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    n = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(n == 0, 1, n)


def stem_tokens(text: str) -> list[str]:
    """Tiny stemmer for TF-IDF: 'expenses' -> 'expense', 'farmers' -> 'farmer'."""
    out = []
    for w in re.findall(r"[a-z0-9+#]+", text.lower()):
        if len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.append(w)
    return out


def _reference_corpus() -> list[str]:
    from .ai import DOMAINS, SKILLS, TECH_CATEGORIES  # local import: avoids a cycle
    corpus = list(DOMAINS.values()) + list(TECH_CATEGORIES.values()) + list(SKILLS.values())
    return corpus + [k.lower() for k in list(DOMAINS) + list(TECH_CATEGORIES) + list(SKILLS)]


class MiniLM:
    method = MINILM_ID

    def __init__(self):
        from sentence_transformers import SentenceTransformer  # optional dependency
        self._m = SentenceTransformer(MINILM_ID)

    def encode(self, texts):
        return _normalise(self._m.encode(list(texts), normalize_embeddings=True))


class Model2Vec:
    method = MODEL2VEC_ID

    def __init__(self):
        from model2vec import StaticModel  # optional dependency
        self._m = StaticModel.from_pretrained(MODEL2VEC_ID)

    def encode(self, texts):
        return _normalise(self._m.encode(list(texts)))


class TfidfLabels:
    """Vocabulary = label/skill descriptions only (~500 terms). Words outside it are invisible."""
    method = "tfidf-labels"

    def __init__(self):
        from sklearn.feature_extraction.text import TfidfVectorizer
        self._v = TfidfVectorizer(tokenizer=stem_tokens, token_pattern=None, sublinear_tf=True).fit(_reference_corpus())

    @property
    def vocabulary_size(self) -> int:
        return len(self._v.vocabulary_)

    def encode(self, texts):
        return _normalise(self._v.transform([t.lower() for t in texts]).toarray())


class TfidfHash:
    """
    Hashed word unigrams + character 3-5-grams, IDF fitted on the reference corpus.
    No fixed vocabulary: 'Golang' in a bio and 'Golang' in a team post still match, and
    'Kubernetes'/'kubernetes-operator' share character n-grams. Unseen n-grams get the
    maximum IDF (they're rare), which is the behaviour we want.
    """
    method = "tfidf-hash"
    N_FEATURES = 2 ** 13  # chosen for RAM/speed (2^19 used 1.5 GB); quality was flat from 2^12 to 2^14

    def __init__(self):
        from scipy.sparse import hstack
        from sklearn.feature_extraction.text import HashingVectorizer, TfidfTransformer
        self._hstack = hstack
        kw = dict(n_features=self.N_FEATURES, alternate_sign=False, norm=None)
        self._word = HashingVectorizer(tokenizer=stem_tokens, token_pattern=None, **kw)
        self._char = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True, **kw)
        ref = _reference_corpus()
        self._tw = TfidfTransformer(sublinear_tf=True).fit(self._word.transform(ref))
        self._tc = TfidfTransformer(sublinear_tf=True).fit(self._char.transform(ref))

    def encode(self, texts):
        texts = list(texts)
        w = self._tw.transform(self._word.transform(texts))
        c = self._tc.transform(self._char.transform(texts))
        # Equal say for whole words and sub-word overlap
        w = _normalise(w.toarray())
        c = _normalise(c.toarray())
        return _normalise(np.hstack([w, c]))


class CachedEmbedder:
    """LRU cache in front of any backend: team and profile texts are re-encoded only when they change.
    `GET /teams` scores every team per request, so without this the same team text was embedded
    again for every viewer and every page load (audit A6)."""

    def __init__(self, inner, max_items: int = 5000):
        from collections import OrderedDict
        self.inner, self.max_items = inner, max_items
        self.method = inner.method
        self._cache: "OrderedDict[str, np.ndarray]" = OrderedDict()
        self.hits = self.misses = 0
        self.degraded_reason: str | None = None

    def encode(self, texts):
        texts = list(texts)
        todo = list(dict.fromkeys(t for t in texts if t not in self._cache))
        self.misses += len(todo)
        self.hits += len(texts) - len([t for t in texts if t in todo])
        fresh = dict(zip(todo, self.inner.encode(todo))) if todo else {}
        out = np.stack([fresh[t] if t in fresh else self._cache[t] for t in texts])
        for t in texts:  # mark as recently used, then evict the oldest beyond the limit
            if t in fresh:
                self._cache[t] = fresh[t]
            self._cache.move_to_end(t)
        while len(self._cache) > self.max_items:
            self._cache.popitem(last=False)
        return out


BACKENDS = {"minilm": MiniLM, "model2vec": Model2Vec, "tfidf-hash": TfidfHash, "tfidf-labels": TfidfLabels,
            "tfidf": TfidfLabels}
# auto: best available. tfidf-hash beat tfidf-labels on classification in the benchmark
# (73% vs 63% domain top-1) and can't fail to load, so it's the last resort.
AUTO_ORDER = ("minilm", "model2vec", "tfidf-hash")
FALLBACK = "tfidf-hash"


def load_embedder(mode: str = "auto", strict: bool = False):
    """Load a backend. Non-strict: if the requested one fails (not installed, model download
    blocked), fall back to tfidf-hash and record why, instead of silently degrading."""
    order = AUTO_ORDER if mode == "auto" else (mode,)
    errors = []
    for name in order:
        try:
            return BACKENDS[name]()
        except Exception as e:  # noqa: BLE001 - not installed / offline
            if strict:
                raise
            errors.append(f"{name}: {type(e).__name__}: {e}")
            log.warning("Embedding backend %s unavailable (%s: %s)", name, type(e).__name__, e)
    emb = BACKENDS[FALLBACK]()
    emb.degraded_reason = "; ".join(errors)[:300]
    log.warning("AI running in degraded mode on %s", FALLBACK)
    return emb
