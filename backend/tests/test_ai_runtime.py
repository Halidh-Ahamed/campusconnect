"""Embedding cache, startup warm-up, health reporting and non-silent fallback (audit A6, A7)."""
import numpy as np

from app.embeddings import CachedEmbedder, load_embedder


class Counting:
    method = "counting"

    def __init__(self):
        self.calls = []

    def encode(self, texts):
        self.calls.append(list(texts))
        return np.eye(8)[[hash(t) % 8 for t in texts]].astype(np.float32)


def test_cache_avoids_re_encoding_and_keeps_order():
    inner = Counting()
    emb = CachedEmbedder(inner)
    a = emb.encode(["x", "y"])
    b = emb.encode(["y", "x", "z"])
    assert inner.calls == [["x", "y"], ["z"]]           # only the new text was encoded
    assert np.array_equal(a[0], b[1]) and np.array_equal(a[1], b[0])


def test_cache_is_bounded():
    emb = CachedEmbedder(Counting(), max_items=3)
    emb.encode(["a", "b", "c", "d"])
    assert len(emb._cache) == 3 and "a" not in emb._cache


def test_unavailable_backend_falls_back_loudly(caplog):
    # Ask for a backend that can't load here, non-strict: we get tfidf-hash plus a recorded reason
    from app import embeddings
    embeddings.BACKENDS["broken"] = lambda: (_ for _ in ()).throw(RuntimeError("model download blocked"))
    try:
        emb = load_embedder("broken")
        assert emb.method == "tfidf-hash" and "model download blocked" in emb.degraded_reason
        assert "AI running in degraded mode" in caplog.text
    finally:
        del embeddings.BACKENDS["broken"]


def test_health_reports_ai_backend(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["ai"]["backend"]
    assert body["ai"]["cache_items"] > 0  # warm-up at startup already embedded labels/calibration texts
