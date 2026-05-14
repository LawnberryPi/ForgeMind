"""Memory storage layer for persistent memory management."""

import sqlite3
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Dict, Any
from contextlib import contextmanager

from forgemind_core.schemas.models import Memory, AgentType, MemoryTier

logger = logging.getLogger(__name__)


class MemoryStore:
    """SQLite-backed storage for ForgeMind memories."""
    
    def __init__(self, db_path: str = ".forgemind/memory.db"):
        """Initialize memory store with SQLite database."""
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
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
        """Initialize database schema if not already done."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Memories table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    content TEXT NOT NULL,
                    agent_type TEXT NOT NULL,
                    importance TEXT NOT NULL,
                    tags TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_accessed_at TEXT NOT NULL,
                    reuse_count INTEGER NOT NULL DEFAULT 0,
                    metadata TEXT NOT NULL,
                    FOREIGN KEY(importance) REFERENCES memory_tiers(name)
                )
            ''')
            
            # Sessions table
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
            
            # Indexes for performance
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_created_at
                ON memories(created_at)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_agent_type
                ON memories(agent_type)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_memories_importance
                ON memories(importance)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sessions_agent_type
                ON sessions(agent_type)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_sessions_start_time
                ON sessions(start_time)
            ''')
            
            conn.commit()
            logger.info(f"Database initialized at {self.db_path}")
    
    def add_memory(self, memory: Memory) -> str:
        """Add a new memory and return its ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO memories
                (id, content, agent_type, importance, tags, created_at, 
                 last_accessed_at, reuse_count, metadata)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                memory.id,
                memory.content,
                memory.agent_type.value,
                memory.importance.value,
                json.dumps(memory.tags),
                memory.created_at.isoformat(),
                memory.last_accessed_at.isoformat(),
                memory.reuse_count,
                json.dumps(memory.metadata),
            ))
            conn.commit()
            logger.info(f"Added memory {memory.id}")
            return memory.id
    
    def get_memory(self, memory_id: str) -> Optional[Memory]:
        """Retrieve a memory by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM memories WHERE id = ?', (memory_id,))
            row = cursor.fetchone()
            
            if row is None:
                return None
            
            return self._row_to_memory(row)
    
    def query_memories(
        self,
        tags: Optional[List[str]] = None,
        agent_type: Optional[AgentType] = None,
        importance: Optional[MemoryTier] = None,
        limit: int = 100,
    ) -> List[Memory]:
        """Query memories with optional filters."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            query = 'SELECT * FROM memories WHERE 1=1'
            params: List[Any] = []
            
            if agent_type is not None:
                query += ' AND agent_type = ?'
                params.append(agent_type.value)
            
            if importance is not None:
                query += ' AND importance = ?'
                params.append(importance.value)
            
            query += ' ORDER BY created_at DESC LIMIT ?'
            params.append(limit)
            
            cursor.execute(query, params)
            rows = cursor.fetchall()
            
            memories = [self._row_to_memory(row) for row in rows]
            
            # Filter by tags if specified
            if tags:
                memories = [
                    m for m in memories
                    if any(tag in m.tags for tag in tags)
                ]
            
            return memories
    
    def update_memory(self, memory_id: str, updates: Dict[str, Any]) -> bool:
        """Update a memory with new values."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Map update keys to database columns
            allowed_fields = {
                'content': 'content',
                'importance': 'importance',
                'tags': 'tags',
                'reuse_count': 'reuse_count',
                'last_accessed_at': 'last_accessed_at',
                'metadata': 'metadata',
            }
            
            set_clauses = []
            params = []
            
            for key, value in updates.items():
                if key not in allowed_fields:
                    logger.warning(f"Ignoring unknown field {key}")
                    continue
                
                col = allowed_fields[key]
                set_clauses.append(f'{col} = ?')
                
                if key == 'importance' and isinstance(value, MemoryTier):
                    params.append(value.value)
                elif key == 'tags' and isinstance(value, list):
                    params.append(json.dumps(value))
                elif key == 'metadata' and isinstance(value, dict):
                    params.append(json.dumps(value))
                elif key == 'last_accessed_at' and isinstance(value, datetime):
                    params.append(value.isoformat())
                else:
                    params.append(value)
            
            if not set_clauses:
                return False
            
            params.append(memory_id)
            query = f"UPDATE memories SET {', '.join(set_clauses)} WHERE id = ?"
            
            cursor.execute(query, params)
            conn.commit()
            
            success = cursor.rowcount > 0
            if success:
                logger.info(f"Updated memory {memory_id}")
            return success
    
    def delete_memory(self, memory_id: str) -> bool:
        """Delete a memory by ID."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM memories WHERE id = ?', (memory_id,))
            conn.commit()
            
            success = cursor.rowcount > 0
            if success:
                logger.info(f"Deleted memory {memory_id}")
            return success
    
    def get_all_memories(self, limit: int = 1000) -> List[Memory]:
        """Get all memories up to limit."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT * FROM memories ORDER BY created_at DESC LIMIT ?',
                (limit,)
            )
            rows = cursor.fetchall()
            return [self._row_to_memory(row) for row in rows]
    
    def export_to_json(self, export_path: str) -> None:
        """Export all memories to JSON file."""
        memories = self.get_all_memories(limit=10000)
        export_file = Path(export_path)
        export_file.parent.mkdir(parents=True, exist_ok=True)
        
        data = {
            'export_timestamp': datetime.now(timezone.utc).isoformat(),
            'memory_count': len(memories),
            'memories': [m.to_dict() for m in memories],
        }
        
        with open(export_file, 'w') as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"Exported {len(memories)} memories to {export_path}")
    
    def import_from_json(self, import_path: str, overwrite: bool = False) -> int:
        """Import memories from JSON file. Returns count of imported memories."""
        import_file = Path(import_path)
        if not import_file.exists():
            logger.error(f"Import file not found: {import_path}")
            return 0
        
        with open(import_file, 'r') as f:
            data = json.load(f)
        
        count = 0
        for memory_dict in data.get('memories', []):
            try:
                memory = Memory.from_dict(memory_dict)
                
                # Check if memory exists
                existing = self.get_memory(memory.id)
                if existing and not overwrite:
                    logger.debug(f"Skipping existing memory {memory.id}")
                    continue
                
                if existing and overwrite:
                    self.delete_memory(memory.id)
                
                self.add_memory(memory)
                count += 1
            except Exception as e:
                logger.error(f"Error importing memory: {e}")
        
        logger.info(f"Imported {count} memories from {import_path}")
        return count
    
    @staticmethod
    def _row_to_memory(row: sqlite3.Row) -> Memory:
        """Convert a database row to a Memory object."""
        return Memory(
            id=row['id'],
            content=row['content'],
            agent_type=AgentType(row['agent_type']),
            importance=MemoryTier(row['importance']),
            tags=json.loads(row['tags']),
            created_at=datetime.fromisoformat(row['created_at']),
            last_accessed_at=datetime.fromisoformat(row['last_accessed_at']),
            reuse_count=row['reuse_count'],
            metadata=json.loads(row['metadata']),
        )
