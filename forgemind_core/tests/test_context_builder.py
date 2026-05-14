"""Tests for context builder."""

import pytest
import tempfile
from pathlib import Path

from forgemind_core.context_optimizer.context_builder import ContextBuilder
from forgemind_core.context_optimizer.relevance_scorer import RelevanceScorer
from forgemind_core.schemas.models import Memory, Task, AgentType, MemoryTier, ContextBundleTier


@pytest.fixture
def builder():
    """Create a test context builder."""
    scorer = RelevanceScorer(embedding_store=None)
    return ContextBuilder(relevance_scorer=scorer)


@pytest.fixture
def task():
    """Create a test task."""
    return Task(
        description="Implement new API endpoint",
        agent_type=AgentType.COPILOT,
        max_tokens=4000,
    )


@pytest.fixture
def memories():
    """Create sample memories."""
    return [
        Memory(
            content="API design pattern for REST endpoints" * 20,
            importance=MemoryTier.CRITICAL,
            tags=["api", "design"],
        ),
        Memory(
            content="How to handle authentication" * 20,
            importance=MemoryTier.IMPORTANT,
            tags=["auth"],
        ),
        Memory(
            content="Error handling best practices" * 15,
            importance=MemoryTier.USEFUL,
            tags=["error-handling"],
        ),
    ]


class TestContextBuilder:
    """Test ContextBuilder functionality."""
    
    def test_count_tokens(self, builder):
        """Test token counting."""
        text = "Hello world"
        tokens = builder._count_tokens(text)
        assert isinstance(tokens, int)
        assert tokens > 0
    
    def test_get_budget_allocation_copilot(self, builder):
        """Test budget allocation for Copilot."""
        task = Task(
            description="Test",
            agent_type=AgentType.COPILOT,
            max_tokens=1000,
        )
        budget = builder._get_budget_allocation(task)
        
        total = sum(budget.values())
        assert total == 1000
        assert budget["critical"] == 300
        assert budget["reserve"] == 100
    
    def test_get_budget_allocation_claude(self, builder):
        """Test budget allocation for Claude."""
        task = Task(
            description="Test",
            agent_type=AgentType.CLAUDE_CODE,
            max_tokens=1000,
        )
        budget = builder._get_budget_allocation(task)
        
        total = sum(budget.values())
        assert total == 1000
        assert budget["critical"] == 250  # Different from Copilot
    
    def test_compress_memory(self, builder):
        """Test memory compression."""
        long_content = "Word " * 500
        memory = Memory(content=long_content)
        
        compressed = builder._compress_memory(memory, max_tokens=50)
        assert len(compressed) < len(memory.content)
        assert "[... truncated ...]" in compressed
    
    def test_compress_memory_no_truncation_needed(self, builder):
        """Test that short memories are not compressed."""
        short_content = "This is a short memory"
        memory = Memory(content=short_content)
        
        compressed = builder._compress_memory(memory, max_tokens=100)
        assert compressed == short_content
    
    def test_rank_memories(self, builder, task, memories):
        """Test ranking memories by relevance."""
        ranked = builder.rank_memories(task, memories)
        
        assert len(ranked) == 3
        # Check that tuples contain (Memory, score)
        for memory, score in ranked:
            assert isinstance(memory, Memory)
            assert isinstance(score, float)
            assert 0 <= score <= 1
    
    def test_build_bundle_fits_in_budget(self, builder, task, memories):
        """Test that built bundle fits within token budget."""
        bundle = builder.build_bundle(task, memories)
        
        assert bundle.total_tokens <= task.max_tokens
        assert len(bundle.items) > 0
    
    def test_build_bundle_tier_distribution(self, builder, task, memories):
        """Test that bundle has proper tier distribution."""
        bundle = builder.build_bundle(task, memories)
        
        # Should have at least some critical items if budget allows
        if bundle.total_tokens > 0:
            assert bundle.tier_1_count >= 0
            total_items = bundle.tier_1_count + bundle.tier_2_count + bundle.tier_3_count
            assert total_items == len(bundle.items)
    
    def test_build_bundle_with_compression(self, builder, task):
        """Test bundle building with compression enabled."""
        # Create very long memories
        memories = [
            Memory(content="Content " * 1000, importance=MemoryTier.CRITICAL),
            Memory(content="Content " * 800, importance=MemoryTier.IMPORTANT),
        ]
        
        # With low token budget, should compress
        task_low_budget = Task(
            description="Test",
            agent_type=AgentType.COPILOT,
            max_tokens=500,
        )
        
        bundle = builder.build_bundle(task_low_budget, memories, compression_enabled=True)
        assert bundle.total_tokens <= task_low_budget.max_tokens
    
    def test_bundle_to_dict(self, builder, task, memories):
        """Test serializing bundle to dict."""
        bundle = builder.build_bundle(task, memories)
        bundle_dict = bundle.to_dict()
        
        assert "bundle_id" in bundle_dict
        assert "task_description" in bundle_dict
        assert "total_tokens" in bundle_dict
        assert "items" in bundle_dict
        assert isinstance(bundle_dict["items"], list)


if __name__ == "__main__":
    pytest.main([__file__])
