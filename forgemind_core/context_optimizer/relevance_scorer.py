"""Relevance scoring for memory ranking."""

import logging
import numpy as np
from datetime import datetime, timezone
from typing import List, Dict, Optional
from dataclasses import dataclass

from forgemind_core.schemas.models import Memory, Task, MemoryTier

logger = logging.getLogger(__name__)


def _ensure_utc(dt: datetime) -> datetime:
    """Normalize datetime to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass
class ScoringWeights:
    """Configurable weights for relevance scoring."""
    semantic_similarity_weight: float = 0.45
    importance_weight: float = 0.25
    freshness_weight: float = 0.15
    reuse_frequency_weight: float = 0.15
    
    def validate(self):
        """Ensure weights sum to 1.0."""
        total = (
            self.semantic_similarity_weight +
            self.importance_weight +
            self.freshness_weight +
            self.reuse_frequency_weight
        )
        if abs(total - 1.0) > 0.001:
            raise ValueError(f"Weights must sum to 1.0, got {total}")


class RelevanceScorer:
    """Scores memories based on task relevance using multiple factors."""
    
    def __init__(self, embedding_store=None, weights: Optional[ScoringWeights] = None):
        """Initialize relevance scorer."""
        self.embedding_store = embedding_store
        self.weights = weights or ScoringWeights()
        self.weights.validate()
        
        # Importance tier multipliers
        self.importance_multipliers = {
            MemoryTier.CRITICAL: 1.0,
            MemoryTier.IMPORTANT: 0.8,
            MemoryTier.USEFUL: 0.6,
            MemoryTier.SUPPLEMENTAL: 0.4,
        }
        
        # Memory decay rates (days)
        self.decay_rates = {
            MemoryTier.CRITICAL: 730,  # 2 years
            MemoryTier.IMPORTANT: 365,  # 1 year
            MemoryTier.USEFUL: 180,     # 6 months
            MemoryTier.SUPPLEMENTAL: 90,  # 3 months
        }
    
    def compute_semantic_similarity(
        self,
        task_description: str,
        memory_content: str,
    ) -> float:
        """Compute semantic similarity between task and memory content.
        
        Returns:
            Float between 0 and 1, where 1.0 is perfect match.
        """
        if self.embedding_store is None:
            logger.warning("No embedding store provided, returning 0.5")
            return 0.5
        
        try:
            similarity = self.embedding_store.compute_similarity(
                task_description,
                memory_content
            )
            # Ensure value is between 0 and 1
            return max(0.0, min(1.0, similarity))
        except Exception as e:
            logger.error(f"Error computing semantic similarity: {e}")
            return 0.5
    
    def compute_importance_score(self, memory: Memory) -> float:
        """Score based on memory importance tier.
        
        Returns:
            Float between 0 and 1.
        """
        multiplier = self.importance_multipliers.get(memory.importance, 0.5)
        return multiplier
    
    def compute_freshness_score(
        self,
        memory: Memory,
        reference_date: Optional[datetime] = None,
    ) -> float:
        """Score based on how recent the memory is.
        
        Uses exponential decay based on memory tier.
        More important memories decay slower.
        
        Returns:
            Float between 0 and 1, where 1.0 is fresh.
        """
        if reference_date is None:
            reference_date = datetime.now(timezone.utc)

        reference_date = _ensure_utc(reference_date)
        created_at = _ensure_utc(memory.created_at)
        
        age_days = (reference_date - created_at).days
        decay_rate = self.decay_rates.get(memory.importance, 180)
        
        # Exponential decay: e^(-age_days / decay_rate)
        freshness = np.exp(-age_days / decay_rate)
        return max(0.0, min(1.0, freshness))
    
    def compute_reuse_frequency_score(
        self,
        memory: Memory,
        max_reuses: int = 100,
    ) -> float:
        """Score based on how often the memory has been reused.
        
        Frequently reused memories are likely valuable.
        
        Returns:
            Float between 0 and 1.
        """
        # Normalize reuse count to 0-1 range
        frequency = min(memory.reuse_count / max_reuses, 1.0)
        return frequency
    
    def compute_final_score(
        self,
        task: Task,
        memory: Memory,
    ) -> float:
        """Compute weighted final relevance score.
        
        Combines semantic similarity, importance, freshness, and reuse frequency.
        
        Returns:
            Float between 0 and 1, where 1.0 is highly relevant.
        """
        semantic = self.compute_semantic_similarity(
            task.description,
            memory.content
        )
        importance = self.compute_importance_score(memory)
        freshness = self.compute_freshness_score(memory)
        reuse = self.compute_reuse_frequency_score(memory)
        
        final_score = (
            semantic * self.weights.semantic_similarity_weight +
            importance * self.weights.importance_weight +
            freshness * self.weights.freshness_weight +
            reuse * self.weights.reuse_frequency_weight
        )
        
        return max(0.0, min(1.0, final_score))
    
    def score_memories(
        self,
        task: Task,
        memories: List[Memory],
    ) -> List[tuple[Memory, float]]:
        """Score a list of memories for a given task.
        
        Returns:
            List of (Memory, score) tuples sorted by score descending.
        """
        scored = []
        for memory in memories:
            score = self.compute_final_score(task, memory)
            scored.append((memory, score))
        
        # Sort by score descending
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored
    
    def update_weights(self, weights: ScoringWeights):
        """Update scoring weights."""
        weights.validate()
        self.weights = weights
        logger.info(f"Updated scoring weights: {weights}")
