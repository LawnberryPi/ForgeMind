"""Context optimization and bundling."""

import logging
import tiktoken
from typing import List, Dict, Optional, Tuple
from datetime import datetime

from forgemind_core.schemas.models import (
    Memory,
    ContextBundle,
    ContextBundleItem,
    Task,
    ContextBundleTier,
)
from forgemind_core.context_optimizer.relevance_scorer import RelevanceScorer, ScoringWeights

logger = logging.getLogger(__name__)


class ContextBuilder:
    """Builds optimized context bundles within token budgets."""
    
    def __init__(
        self,
        relevance_scorer: RelevanceScorer,
        encoding_model: str = "cl100k_base",  # GPT-4 encoding
    ):
        """Initialize context builder."""
        self.scorer = relevance_scorer
        self.tokenizer = tiktoken.get_encoding(encoding_model)
        
        # Budget allocations by agent type
        self.budget_allocations = {
            "copilot": {"critical": 0.30, "relevant": 0.20, "supplemental": 0.40, "reserve": 0.10},
            "claude": {"critical": 0.25, "relevant": 0.25, "supplemental": 0.40, "reserve": 0.10},
            "default": {"critical": 0.30, "relevant": 0.20, "supplemental": 0.40, "reserve": 0.10},
        }
    
    def _count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        tokens = self.tokenizer.encode(text)
        return len(tokens)
    
    def _get_budget_allocation(self, task: Task) -> Dict[str, int]:
        """Compute token budget allocation by tier."""
        agent_type = task.agent_type.value if task.agent_type else "default"
        # Map agent type to budget category
        if "claude" in agent_type:
            allocation_ratios = self.budget_allocations["claude"]
        elif "copilot" in agent_type:
            allocation_ratios = self.budget_allocations["copilot"]
        else:
            allocation_ratios = self.budget_allocations["default"]
        
        return {
            "critical": int(task.max_tokens * allocation_ratios["critical"]),
            "relevant": int(task.max_tokens * allocation_ratios["relevant"]),
            "supplemental": int(task.max_tokens * allocation_ratios["supplemental"]),
            "reserve": int(task.max_tokens * allocation_ratios["reserve"]),
        }
    
    def _compress_memory(self, memory: Memory, max_tokens: int) -> str:
        """Compress memory content if it exceeds max tokens.
        
        Simple strategy: truncate and add ellipsis.
        In production, could use summarization models.
        """
        content = memory.content
        token_count = self._count_tokens(content)
        
        if token_count <= max_tokens:
            return content
        
        # Rough estimate: 1 token ≈ 4 characters
        char_limit = max_tokens * 3
        compressed = content[:char_limit] + "\n[... truncated ...]"
        
        logger.info(f"Compressed memory {memory.id} from {token_count} to ~{max_tokens} tokens")
        return compressed
    
    def rank_memories(
        self,
        task: Task,
        candidates: List[Memory],
        weights: Optional[ScoringWeights] = None,
    ) -> List[Tuple[Memory, float]]:
        """Rank memories by relevance to task."""
        if weights:
            self.scorer.update_weights(weights)
        
        return self.scorer.score_memories(task, candidates)
    
    def build_bundle(
        self,
        task: Task,
        memories: List[Memory],
        compression_enabled: bool = True,
    ) -> ContextBundle:
        """Build an optimized context bundle within token budget.
        
        Args:
            task: Task requiring context
            memories: Candidate memories to include
            compression_enabled: Whether to compress memories if too long
            
        Returns:
            ContextBundle with selected memories
        """
        bundle = ContextBundle(
            task_description=task.description,
            max_tokens_budget=task.max_tokens,
            agent_type=task.agent_type,
        )
        
        # Get budget allocation
        budget = self._get_budget_allocation(task)
        
        # Rank memories by relevance
        ranked = self.rank_memories(task, memories)
        
        # Categorize memories into tiers
        tier_1_memories = []  # Critical (most relevant)
        tier_2_memories = []  # Relevant (medium relevance)
        tier_3_memories = []  # Supplemental (lower relevance)
        
        # Use heuristic: top 25% critical, next 35% relevant, rest supplemental
        critical_cutoff = int(len(ranked) * 0.25) or 1
        relevant_cutoff = int(len(ranked) * 0.60) or 2
        
        for i, (memory, score) in enumerate(ranked):
            if i < critical_cutoff:
                tier_1_memories.append((memory, score))
            elif i < relevant_cutoff:
                tier_2_memories.append((memory, score))
            else:
                tier_3_memories.append((memory, score))
        
        # Fill bundle tier by tier
        current_tokens = 0
        
        # Fill Tier 1 (Critical)
        for memory, score in tier_1_memories:
            if current_tokens >= budget["critical"]:
                break
            
            content = self._compress_memory(
                memory,
                budget["critical"] - current_tokens
            ) if compression_enabled else memory.content
            
            tokens = self._count_tokens(content)
            if current_tokens + tokens > budget["critical"]:
                # Try to fit partial content
                if compression_enabled:
                    content = self._compress_memory(memory, 500)
                    tokens = self._count_tokens(content)
                else:
                    continue
            
            item = ContextBundleItem(
                memory_id=memory.id,
                content=content,
                tier=ContextBundleTier.TIER_1_CRITICAL,
                tokens=tokens,
                relevance_score=score,
                reason="Critical context for this task",
            )
            bundle.items.append(item)
            current_tokens += tokens
        
        # Fill Tier 2 (Relevant)
        for memory, score in tier_2_memories:
            if current_tokens >= budget["critical"] + budget["relevant"]:
                break
            
            content = self._compress_memory(
                memory,
                budget["critical"] + budget["relevant"] - current_tokens
            ) if compression_enabled else memory.content
            
            tokens = self._count_tokens(content)
            if current_tokens + tokens > budget["critical"] + budget["relevant"]:
                if compression_enabled:
                    content = self._compress_memory(memory, 300)
                    tokens = self._count_tokens(content)
                else:
                    continue
            
            item = ContextBundleItem(
                memory_id=memory.id,
                content=content,
                tier=ContextBundleTier.TIER_2_RELEVANT,
                tokens=tokens,
                relevance_score=score,
                reason="Relevant context for this task",
            )
            bundle.items.append(item)
            current_tokens += tokens
        
        # Fill Tier 3 (Supplemental) - only if space available
        tier_3_budget = budget["critical"] + budget["relevant"] + budget["supplemental"]
        for memory, score in tier_3_memories:
            if current_tokens >= tier_3_budget:
                break
            
            content = self._compress_memory(
                memory,
                tier_3_budget - current_tokens
            ) if compression_enabled else memory.content
            
            tokens = self._count_tokens(content)
            if current_tokens + tokens > tier_3_budget:
                if compression_enabled:
                    content = self._compress_memory(memory, 200)
                    tokens = self._count_tokens(content)
                else:
                    continue
            
            item = ContextBundleItem(
                memory_id=memory.id,
                content=content,
                tier=ContextBundleTier.TIER_3_SUPPLEMENTAL,
                tokens=tokens,
                relevance_score=score,
                reason="Supplemental context",
            )
            bundle.items.append(item)
            current_tokens += tokens
        
        bundle.total_tokens = current_tokens
        
        logger.info(
            f"Built context bundle with {len(bundle.items)} items, "
            f"{current_tokens}/{task.max_tokens} tokens "
            f"({bundle.tokens_used_ratio:.1f}%)"
        )
        
        return bundle
