"""Session tracking and management."""

import logging
import json
from datetime import datetime, timezone
from pathlib import Path
from contextlib import contextmanager
from typing import List, Optional, Dict, Any
import sqlite3

from forgemind_core.schemas.models import Session, AgentType

logger = logging.getLogger(__name__)


class SessionTracker:
    """Tracks AI agent sessions and memory usage."""
    
    def __init__(self, db_path: str = ".forgemind/sessions.db"):
        """Initialize session tracker."""
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._current_session: Optional[Session] = None
        self._initialize_db()
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()
    
    def _initialize_db(self):
        """Initialize database schema."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS sessions (
                    id TEXT PRIMARY KEY,
                    agent_type TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    summary TEXT,
                    memories_used TEXT NOT NULL,
                    handoff_state TEXT NOT NULL
                )
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sessions_start_time
                ON sessions(start_time)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sessions_agent_type
                ON sessions(agent_type)
            ''')
            conn.commit()
            logger.info(f"Session database initialized at {self.db_path}")
    
    def create_session(self, agent_type: AgentType) -> Session:
        """Create and start a new session."""
        session = Session(agent_type=agent_type)
        self._current_session = session
        
        logger.info(f"Created session {session.id} for {agent_type.value}")
        return session
    
    def get_current_session(self) -> Optional[Session]:
        """Get the currently active session."""
        return self._current_session
    
    def record_memory_usage(
        self,
        session_id: str,
        memory_ids: List[str],
    ) -> None:
        """Record memories used in a context bundle for a session.
        
        Args:
            session_id: ID of the session
            memory_ids: List of memory IDs that were used
        """
        if self._current_session and self._current_session.id == session_id:
            self._current_session.memories_used.extend(memory_ids)
        
        logger.debug(f"Recorded {len(memory_ids)} memory usages for session {session_id}")
    
    def end_session(
        self,
        session_id: str,
        handoff_state: Optional[Dict[str, Any]] = None,
        summary: str = "",
    ) -> Optional[Session]:
        """End a session and save it."""
        session = self._current_session
        if session is None or session.id != session_id:
            logger.warning(f"No active session matching {session_id}")
            return None
        
        session.end_time = datetime.now(timezone.utc)
        if handoff_state:
            session.handoff_state = handoff_state
        if summary:
            session.summary = summary
        
        # Save session to database
        self._save_session(session)
        self._current_session = None
        
        logger.info(
            f"Ended session {session_id} for {session.agent_type.value} "
            f"(duration: {session.duration_seconds:.1f}s, "
            f"memories: {len(session.memories_used)})"
        )
        
        return session
    
    def _save_session(self, session: Session) -> None:
        """Save a session to the database."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO sessions
                (id, agent_type, start_time, end_time, summary, memories_used, handoff_state)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                session.id,
                session.agent_type.value,
                session.start_time.isoformat(),
                session.end_time.isoformat() if session.end_time else None,
                session.summary,
                json.dumps(session.memories_used),
                json.dumps(session.handoff_state),
            ))
            conn.commit()
    
    def get_session_history(
        self,
        agent_type: Optional[AgentType] = None,
        limit: int = 50,
    ) -> List[Session]:
        """Retrieve historical sessions."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            if agent_type:
                cursor.execute('''
                    SELECT * FROM sessions
                    WHERE agent_type = ?
                    ORDER BY start_time DESC
                    LIMIT ?
                ''', (agent_type.value, limit))
            else:
                cursor.execute('''
                    SELECT * FROM sessions
                    ORDER BY start_time DESC
                    LIMIT ?
                ''', (limit,))
            
            rows = cursor.fetchall()
            sessions = [self._row_to_session(row) for row in rows]
            
            logger.info(f"Retrieved {len(sessions)} sessions")
            return sessions
    
    def summarize_session(self, session_id: str) -> str:
        """Generate a summary of a session.
        
        In production, could use a summarization model.
        For MVP, returns simple statistics.
        """
        # Find session
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM sessions WHERE id = ?', (session_id,))
            row = cursor.fetchone()
            
            if row is None:
                return ""
            
            session = self._row_to_session(row)
        
        duration = session.duration_seconds or 0
        unique_memories = len(set(session.memories_used))
        
        summary = (
            f"Session Summary:\n"
            f"- Agent: {session.agent_type.value}\n"
            f"- Duration: {duration:.1f}s\n"
            f"- Memories Used: {len(session.memories_used)} (unique: {unique_memories})\n"
            f"- Session ID: {session.id}\n"
        )
        
        if session.summary:
            summary += f"- Notes: {session.summary}\n"
        
        return summary
    
    def get_session_stats(self) -> Dict[str, Any]:
        """Get overall session statistics."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute('SELECT COUNT(*) as count FROM sessions')
            total_sessions = cursor.fetchone()['count']
            
            cursor.execute('SELECT COUNT(*) as count FROM sessions WHERE end_time IS NULL')
            active_sessions = cursor.fetchone()['count']
            
            cursor.execute('''
                SELECT agent_type, COUNT(*) as count
                FROM sessions
                GROUP BY agent_type
            ''')
            sessions_by_agent = {row['agent_type']: row['count'] for row in cursor.fetchall()}
        
        return {
            'total_sessions': total_sessions,
            'active_sessions': active_sessions,
            'sessions_by_agent': sessions_by_agent,
        }
    
    @staticmethod
    def _row_to_session(row: sqlite3.Row) -> Session:
        """Convert database row to Session object."""
        return Session(
            id=row['id'],
            agent_type=AgentType(row['agent_type']),
            start_time=datetime.fromisoformat(row['start_time']),
            end_time=datetime.fromisoformat(row['end_time']) if row['end_time'] else None,
            summary=row['summary'] or "",
            memories_used=json.loads(row['memories_used']),
            handoff_state=json.loads(row['handoff_state']),
        )
