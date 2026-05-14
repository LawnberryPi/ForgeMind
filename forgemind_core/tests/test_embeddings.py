"""Tests for embedding store."""

import numpy as np
import pytest

import forgemind_core.semantic_index.embeddings as embeddings_module


class FakeModel:
    """Minimal fake embedding model for deterministic tests."""

    def __init__(self):
        self.encode_calls = 0

    @staticmethod
    def _vectorize(text: str) -> np.ndarray:
        ascii_sum = float(sum(ord(ch) for ch in text) % 97)
        return np.array([
            float(len(text)),
            ascii_sum,
            float(text.lower().count("a") + 1),
        ], dtype=float)

    def encode(self, texts, convert_to_tensor=False):
        self.encode_calls += 1
        if isinstance(texts, list):
            return np.vstack([self._vectorize(t) for t in texts])
        return self._vectorize(texts)


def _fake_cos_sim(a, b):
    """Numpy cosine similarity replacement."""
    a = np.array(a, dtype=float)
    b = np.array(b, dtype=float)

    if a.ndim == 1:
        a = a.reshape(1, -1)
    if b.ndim == 1:
        b = b.reshape(1, -1)

    a_norm = np.linalg.norm(a, axis=1, keepdims=True)
    b_norm = np.linalg.norm(b, axis=1, keepdims=True)
    denom = np.clip(a_norm * b_norm.T, 1e-12, None)
    return (a @ b.T) / denom


@pytest.fixture
def store(tmp_path, monkeypatch):
    """Create embedding store with fake model/util."""
    fake_model = FakeModel()

    monkeypatch.setattr(embeddings_module, "SentenceTransformer", lambda *args, **kwargs: fake_model)
    monkeypatch.setattr(embeddings_module.util, "cos_sim", _fake_cos_sim)

    emb_store = embeddings_module.EmbeddingStore(
        cache_dir=str(tmp_path / "cache"),
        db_path=str(tmp_path / "embeddings.db"),
    )
    return emb_store


class TestEmbeddingStore:
    """Test EmbeddingStore functionality."""

    def test_embed_text_uses_cache_when_text_id_provided(self, store):
        first = store.embed_text("alpha", text_id="m1")
        second = store.embed_text("alpha changed", text_id="m1")

        assert np.array_equal(first, second)
        assert store.model.encode_calls == 1

    def test_compute_similarity_returns_normalized_score(self, store):
        same = store.compute_similarity("cache me", "cache me")
        different = store.compute_similarity("cache me", "totally different")

        assert 0 <= same <= 1
        assert 0 <= different <= 1
        assert same >= different

    def test_search_returns_sorted_top_k_results(self, store):
        candidates = ["apple pie", "banana split", "apple tart", "orange juice"]
        results = store.search("apple", candidates, top_k=2)

        assert len(results) == 2
        assert results[0][1] >= results[1][1]
        assert all(candidate in candidates for candidate, _ in results)

    def test_batch_embed_caches_and_clear_cache_resets_stats(self, store):
        embeddings = store.batch_embed(
            ["first", "second"],
            text_ids=["id1", "id2"],
        )

        assert len(embeddings) == 2

        stats = store.get_cache_stats()
        assert stats["cached_embeddings"] == 2
        assert stats["cache_size_bytes"] > 0

        store.clear_cache()
        after_clear = store.get_cache_stats()
        assert after_clear["cached_embeddings"] == 0

    def test_get_cached_embedding_returns_none_for_missing_id(self, store):
        assert store._get_cached_embedding("does-not-exist") is None


if __name__ == "__main__":
    pytest.main([__file__])
