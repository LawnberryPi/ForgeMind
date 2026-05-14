"""Tests for memory store."""

import pytest
import json
import tempfile
from pathlib import Path
from datetime import datetime, timedelta

from forgemind_core.memory_core.memory_store import MemoryStore
from forgemind_core.schemas.models import Memory, AgentType, MemoryTier


@pytest.fixture
def temp_db():
    """Create temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        yield str(db_path)


@pytest.fixture
def store(temp_db):
    """Create a test memory store."""
    return MemoryStore(db_path=temp_db)


@pytest.fixture
def sample_memory():
    """Create a sample memory for testing."""
    return Memory(
        content="Fix websocket reconnect bug",
        importance=MemoryTier.CRITICAL,
        agent_type=AgentType.COPILOT,
        tags=["websocket", "bug", "networking"],
    )


class TestMemoryStore:
    """Test MemoryStore CRUD operations."""
    
    def test_add_memory(self, store, sample_memory):
        """Test adding a memory."""
        memory_id = store.add_memory(sample_memory)
        assert memory_id == sample_memory.id
        
        # Verify memory is stored
        retrieved = store.get_memory(memory_id)
        assert retrieved is not None
        assert retrieved.content == sample_memory.content
    
    def test_get_memory(self, store, sample_memory):
        """Test retrieving a memory."""
        store.add_memory(sample_memory)
        retrieved = store.get_memory(sample_memory.id)
        
        assert retrieved.id == sample_memory.id
        assert retrieved.content == sample_memory.content
        assert retrieved.importance == sample_memory.importance
    
    def test_get_nonexistent_memory(self, store):
        """Test retrieving a nonexistent memory."""
        result = store.get_memory("nonexistent")
        assert result is None
    
    def test_update_memory(self, store, sample_memory):
        """Test updating a memory."""
        store.add_memory(sample_memory)
        
        # Update
        store.update_memory(sample_memory.id, {
            'reuse_count': 5,
            'importance': MemoryTier.IMPORTANT,
        })
        
        updated = store.get_memory(sample_memory.id)
        assert updated.reuse_count == 5
        assert updated.importance == MemoryTier.IMPORTANT
    
    def test_delete_memory(self, store, sample_memory):
        """Test deleting a memory."""
        store.add_memory(sample_memory)
        
        # Delete
        success = store.delete_memory(sample_memory.id)
        assert success is True
        
        # Verify deletion
        retrieved = store.get_memory(sample_memory.id)
        assert retrieved is None
    
    def test_query_memories_by_tags(self, store):
        """Test querying memories by tags."""
        m1 = Memory(content="Bug 1", tags=["websocket", "bug"])
        m2 = Memory(content="Bug 2", tags=["api", "bug"])
        m3 = Memory(content="Doc", tags=["documentation"])
        
        store.add_memory(m1)
        store.add_memory(m2)
        store.add_memory(m3)
        
        results = store.query_memories(tags=["bug"])
        assert len(results) == 2
    
    def test_query_memories_by_importance(self, store):
        """Test querying memories by importance."""
        m1 = Memory(content="Critical", importance=MemoryTier.CRITICAL)
        m2 = Memory(content="Important", importance=MemoryTier.IMPORTANT)
        
        store.add_memory(m1)
        store.add_memory(m2)
        
        critical = store.query_memories(importance=MemoryTier.CRITICAL)
        assert len(critical) == 1
        assert critical[0].content == "Critical"
    
    def test_query_memories_by_agent_type(self, store):
        """Test querying memories by agent type."""
        m1 = Memory(content="Copilot note", agent_type=AgentType.COPILOT)
        m2 = Memory(content="Claude note", agent_type=AgentType.CLAUDE_CODE)
        
        store.add_memory(m1)
        store.add_memory(m2)
        
        copilot_mems = store.query_memories(agent_type=AgentType.COPILOT)
        assert len(copilot_mems) == 1
        assert copilot_mems[0].content == "Copilot note"
    
    def test_export_to_json(self, store, sample_memory):
        """Test exporting memories to JSON."""
        store.add_memory(sample_memory)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            export_path = Path(tmpdir) / "export.json"
            store.export_to_json(str(export_path))
            
            # Verify file exists and is valid JSON
            assert export_path.exists()
            with open(export_path) as f:
                data = json.load(f)
            
            assert data['memory_count'] == 1
            assert data['memories'][0]['id'] == sample_memory.id
    
    def test_import_from_json(self, store, sample_memory):
        """Test importing memories from JSON."""
        store.add_memory(sample_memory)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            # Export
            export_path = Path(tmpdir) / "export.json"
            store.export_to_json(str(export_path))
            
            # Create new store and import
            with tempfile.TemporaryDirectory() as tmpdir2:
                db_path = Path(tmpdir2) / "test2.db"
                store2 = MemoryStore(db_path=str(db_path))
                count = store2.import_from_json(str(export_path))
                
                assert count == 1
                retrieved = store2.get_memory(sample_memory.id)
                assert retrieved is not None
                assert retrieved.content == sample_memory.content


if __name__ == "__main__":
    pytest.main([__file__])
