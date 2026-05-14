"""Tests for session tracker."""

import pytest
import tempfile
from pathlib import Path

from forgemind_core.session_engine.session_tracker import SessionTracker
from forgemind_core.schemas.models import AgentType, Session


@pytest.fixture
def temp_db():
    """Create temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_sessions.db"
        yield str(db_path)


@pytest.fixture
def tracker(temp_db):
    """Create a test session tracker."""
    return SessionTracker(db_path=temp_db)


class TestSessionTracker:
    """Test SessionTracker functionality."""
    
    def test_create_session(self, tracker):
        """Test creating a new session."""
        session = tracker.create_session(AgentType.COPILOT)
        
        assert session is not None
        assert session.agent_type == AgentType.COPILOT
        assert session.start_time is not None
        assert session.is_active
    
    def test_get_current_session(self, tracker):
        """Test getting current session."""
        created = tracker.create_session(AgentType.CLAUDE_CODE)
        current = tracker.get_current_session()
        
        assert current is not None
        assert current.id == created.id
    
    def test_end_session(self, tracker):
        """Test ending a session."""
        session = tracker.create_session(AgentType.COPILOT)
        ended = tracker.end_session(session.id, summary="Test summary")
        
        assert ended is not None
        assert ended.end_time is not None
        assert not ended.is_active
        assert ended.summary == "Test summary"
    
    def test_session_duration(self, tracker):
        """Test session duration calculation."""
        import time
        
        session = tracker.create_session(AgentType.COPILOT)
        time.sleep(0.1)  # Short delay
        ended = tracker.end_session(session.id)
        
        assert ended.duration_seconds is not None
        assert ended.duration_seconds >= 0.1
    
    def test_record_memory_usage(self, tracker):
        """Test recording memory usage."""
        session = tracker.create_session(AgentType.COPILOT)
        memory_ids = ["mem_1", "mem_2", "mem_3"]
        
        tracker.record_memory_usage(session.id, memory_ids)
        current = tracker.get_current_session()
        
        assert "mem_1" in current.memories_used
        assert "mem_2" in current.memories_used
        assert "mem_3" in current.memories_used
    
    def test_get_session_history(self, tracker):
        """Test retrieving session history."""
        # Create multiple sessions
        tracker.create_session(AgentType.COPILOT)
        tracker.end_session(tracker.get_current_session().id)
        
        tracker.create_session(AgentType.CLAUDE_CODE)
        tracker.end_session(tracker.get_current_session().id)
        
        history = tracker.get_session_history()
        assert len(history) >= 2
    
    def test_get_session_history_filtered_by_agent(self, tracker):
        """Test filtering session history by agent type."""
        # Create Copilot sessions
        for _ in range(2):
            tracker.create_session(AgentType.COPILOT)
            tracker.end_session(tracker.get_current_session().id)
        
        # Create Claude session
        tracker.create_session(AgentType.CLAUDE_CODE)
        tracker.end_session(tracker.get_current_session().id)
        
        copilot_history = tracker.get_session_history(agent_type=AgentType.COPILOT)
        assert all(s.agent_type == AgentType.COPILOT for s in copilot_history)
    
    def test_summarize_session(self, tracker):
        """Test session summarization."""
        session = tracker.create_session(AgentType.COPILOT)
        tracker.record_memory_usage(session.id, ["mem_1", "mem_2"])
        tracker.end_session(session.id, summary="Did important work")
        
        summary = tracker.summarize_session(session.id)
        
        assert "Session Summary" in summary
        assert AgentType.COPILOT.value in summary
        assert "Memories Used" in summary
    
    def test_get_session_stats(self, tracker):
        """Test getting overall session statistics."""
        # Create a few sessions
        tracker.create_session(AgentType.COPILOT)
        tracker.end_session(tracker.get_current_session().id)

        tracker.create_session(AgentType.CLAUDE_CODE)
        tracker.end_session(tracker.get_current_session().id)

        stats = tracker.get_session_stats()
        assert stats['total_sessions'] >= 2
        assert 'sessions_by_agent' in stats


if __name__ == "__main__":
    pytest.main([__file__])
