"""ForgeMind: Local-first project intelligence for AI coding agents."""

__version__ = "0.1.0"
__author__ = "Aaron"

from forgemind_core.memory_core.memory_store import MemoryStore
from forgemind_core.context_optimizer.context_builder import ContextBuilder
from forgemind_core.semantic_index.embeddings import EmbeddingStore
from forgemind_core.session_engine.session_tracker import SessionTracker
from forgemind_core.schemas.models import Memory, ContextBundle, Task, Session

__all__ = [
    "MemoryStore",
    "ContextBuilder",
    "EmbeddingStore",
    "SessionTracker",
    "Memory",
    "ContextBundle",
    "Task",
    "Session",
]
