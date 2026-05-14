"""Data models and schemas for ForgeMind."""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import List, Dict, Optional, Any
from enum import Enum
import json
import uuid


class AgentType(Enum):
    """Supported AI coding agent types."""
    COPILOT = "copilot"
    CLAUDE_CODE = "claude_code"
    CURSOR = "cursor"
    COPILOT_CLI = "copilot_cli"
    QWEN_CODE = "qwen_code"
    CODEX = "codex"
    GEMINI_CLI = "gemini_cli"
    UNKNOWN = "unknown"


class MemoryTier(Enum):
    """Memory importance tiers."""
    CRITICAL = "critical"
    IMPORTANT = "important"
    USEFUL = "useful"
    SUPPLEMENTAL = "supplemental"


class ContextBundleTier(Enum):
    """Context bundle tiers."""
    TIER_1_CRITICAL = "tier_1_critical"
    TIER_2_RELEVANT = "tier_2_relevant"
    TIER_3_SUPPLEMENTAL = "tier_3_supplemental"


def utc_now() -> datetime:
    """Return current UTC datetime as timezone-aware value."""
    return datetime.now(timezone.utc)


@dataclass
class Memory:
    """Represents a single memory item in ForgeMind."""
    content: str
    agent_type: AgentType = AgentType.UNKNOWN
    importance: MemoryTier = MemoryTier.USEFUL
    tags: List[str] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=utc_now)
    last_accessed_at: datetime = field(default_factory=utc_now)
    reuse_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        data = asdict(self)
        data['agent_type'] = self.agent_type.value
        data['importance'] = self.importance.value
        data['created_at'] = self.created_at.isoformat()
        data['last_accessed_at'] = self.last_accessed_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Memory':
        """Create from dictionary (deserialization)."""
        data_copy = data.copy()
        data_copy['agent_type'] = AgentType(data_copy['agent_type'])
        data_copy['importance'] = MemoryTier(data_copy['importance'])
        data_copy['created_at'] = datetime.fromisoformat(data_copy['created_at'])
        data_copy['last_accessed_at'] = datetime.fromisoformat(data_copy['last_accessed_at'])
        return cls(**data_copy)


@dataclass
class ContextBundleItem:
    """A single item in a context bundle."""
    memory_id: str
    content: str
    tier: ContextBundleTier
    tokens: int
    relevance_score: float
    reason: str = ""  # Why this memory was included


@dataclass
class ContextBundle:
    """Generated context bundle for a specific task."""
    items: List[ContextBundleItem] = field(default_factory=list)
    task_description: str = ""
    total_tokens: int = 0
    max_tokens_budget: int = 8000
    agent_type: AgentType = AgentType.UNKNOWN
    created_at: datetime = field(default_factory=utc_now)
    bundle_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    
    @property
    def tokens_used_ratio(self) -> float:
        """Percentage of token budget used."""
        if self.max_tokens_budget == 0:
            return 0.0
        return (self.total_tokens / self.max_tokens_budget) * 100
    
    @property
    def tier_1_count(self) -> int:
        """Number of critical items."""
        return sum(1 for item in self.items if item.tier == ContextBundleTier.TIER_1_CRITICAL)
    
    @property
    def tier_2_count(self) -> int:
        """Number of relevant items."""
        return sum(1 for item in self.items if item.tier == ContextBundleTier.TIER_2_RELEVANT)
    
    @property
    def tier_3_count(self) -> int:
        """Number of supplemental items."""
        return sum(1 for item in self.items if item.tier == ContextBundleTier.TIER_3_SUPPLEMENTAL)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'bundle_id': self.bundle_id,
            'task_description': self.task_description,
            'total_tokens': self.total_tokens,
            'max_tokens_budget': self.max_tokens_budget,
            'tokens_used_ratio': self.tokens_used_ratio,
            'agent_type': self.agent_type.value,
            'created_at': self.created_at.isoformat(),
            'items': [
                {
                    'memory_id': item.memory_id,
                    'content': item.content,
                    'tier': item.tier.value,
                    'tokens': item.tokens,
                    'relevance_score': item.relevance_score,
                    'reason': item.reason,
                }
                for item in self.items
            ],
        }


@dataclass
class Task:
    """Represents a task for which context is needed."""
    description: str
    agent_type: AgentType = AgentType.UNKNOWN
    max_tokens: int = 8000
    priority: int = 5  # 1-10, higher is more important
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=utc_now)
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'id': self.id,
            'description': self.description,
            'agent_type': self.agent_type.value,
            'max_tokens': self.max_tokens,
            'priority': self.priority,
            'created_at': self.created_at.isoformat(),
            'tags': self.tags,
        }


@dataclass
class Session:
    """Represents an agent session."""
    agent_type: AgentType
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    start_time: datetime = field(default_factory=utc_now)
    end_time: Optional[datetime] = None
    summary: str = ""
    memories_used: List[str] = field(default_factory=list)
    handoff_state: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Session duration in seconds."""
        if self.end_time is None:
            return None
        return (self.end_time - self.start_time).total_seconds()
    
    @property
    def is_active(self) -> bool:
        """Whether session is still active."""
        return self.end_time is None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            'id': self.id,
            'agent_type': self.agent_type.value,
            'start_time': self.start_time.isoformat(),
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'summary': self.summary,
            'memories_used': self.memories_used,
            'handoff_state': self.handoff_state,
            'duration_seconds': self.duration_seconds,
        }
