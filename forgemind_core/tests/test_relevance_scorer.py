"""Tests for relevance scorer."""

import pytest
from datetime import datetime, timedelta, timezone

from forgemind_core.context_optimizer.relevance_scorer import RelevanceScorer, ScoringWeights
from forgemind_core.schemas.models import Memory, Task, AgentType, MemoryTier


class TestRelevanceScorer:
    """Test RelevanceScorer functionality."""
    
    @pytest.fixture
    def scorer(self):
        """Create a test scorer without embedding store."""
        return RelevanceScorer(embedding_store=None)
    
    @pytest.fixture
    def task(self):
        """Create a test task."""
        return Task(
            description="Fix websocket reconnect issue",
            agent_type=AgentType.COPILOT,
            max_tokens=8000,
        )
    
    def test_importance_score(self, scorer):
        """Test importance scoring."""
        critical = Memory(content="Critical", importance=MemoryTier.CRITICAL)
        important = Memory(content="Important", importance=MemoryTier.IMPORTANT)
        useful = Memory(content="Useful", importance=MemoryTier.USEFUL)
        supplemental = Memory(content="Supplemental", importance=MemoryTier.SUPPLEMENTAL)
        
        assert scorer.compute_importance_score(critical) == 1.0
        assert scorer.compute_importance_score(important) == 0.8
        assert scorer.compute_importance_score(useful) == 0.6
        assert scorer.compute_importance_score(supplemental) == 0.4
    
    def test_freshness_score(self, scorer):
        """Test freshness scoring."""
        now = datetime.now(timezone.utc)
        
        fresh = Memory(content="Fresh", created_at=now)
        old = Memory(content="Old", created_at=now - timedelta(days=365))
        very_old = Memory(content="Very old", created_at=now - timedelta(days=730))
        
        fresh_score = scorer.compute_freshness_score(fresh, now)
        old_score = scorer.compute_freshness_score(old, now)
        very_old_score = scorer.compute_freshness_score(very_old, now)
        
        assert fresh_score > old_score
        assert old_score > very_old_score
        assert 0 <= fresh_score <= 1
    
    def test_reuse_frequency_score(self, scorer):
        """Test reuse frequency scoring."""
        unused = Memory(content="Unused", reuse_count=0)
        used_once = Memory(content="Used once", reuse_count=1)
        used_many = Memory(content="Used many", reuse_count=100)
        
        assert scorer.compute_reuse_frequency_score(unused) == 0.0
        assert 0 < scorer.compute_reuse_frequency_score(used_once) < 1
        assert scorer.compute_reuse_frequency_score(used_many) == 1.0
    
    def test_semantic_similarity_without_embedding_store(self, scorer):
        """Test that semantic similarity defaults when no embedding store."""
        similarity = scorer.compute_semantic_similarity("task", "memory content")
        assert similarity == 0.5  # Default fallback
    
    def test_final_score_calculation(self, scorer, task):
        """Test final score calculation."""
        memory = Memory(
            content="Fix websocket reconnect",
            importance=MemoryTier.CRITICAL,
            reuse_count=5,
        )
        
        score = scorer.compute_final_score(task, memory)
        assert 0 <= score <= 1
    
    def test_score_memories(self, scorer, task):
        """Test scoring multiple memories."""
        memories = [
            Memory(content="Memory 1", importance=MemoryTier.CRITICAL),
            Memory(content="Memory 2", importance=MemoryTier.IMPORTANT),
            Memory(content="Memory 3", importance=MemoryTier.USEFUL),
        ]
        
        scored = scorer.score_memories(task, memories)
        assert len(scored) == 3
        
        # Should be sorted by score descending
        scores = [score for _, score in scored]
        assert scores == sorted(scores, reverse=True)
    
    def test_weights_validation(self):
        """Test that weights must sum to 1.0."""
        valid_weights = ScoringWeights(
            semantic_similarity_weight=0.4,
            importance_weight=0.3,
            freshness_weight=0.2,
            reuse_frequency_weight=0.1,
        )
        valid_weights.validate()  # Should not raise

        invalid_weights = ScoringWeights(
            semantic_similarity_weight=0.4,
            importance_weight=0.3,
            freshness_weight=0.1,
            reuse_frequency_weight=0.05,
        )
        with pytest.raises(ValueError):
            invalid_weights.validate()
    
    def test_update_weights(self, scorer):
        """Test updating scorer weights."""
        new_weights = ScoringWeights(
            semantic_similarity_weight=0.5,
            importance_weight=0.2,
            freshness_weight=0.2,
            reuse_frequency_weight=0.1,
        )
        scorer.update_weights(new_weights)
        assert scorer.weights == new_weights


if __name__ == "__main__":
    pytest.main([__file__])
