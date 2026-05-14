"""JSON bridge between Node MCP server and ForgeMind Python core.

Protocol:
- Reads newline-delimited JSON requests from stdin.
- Writes one JSON response line per request to stdout.

Request format:
  {"id": "req-1", "tool": "memory_add", "arguments": {...}}

Response format:
  {"id": "req-1", "ok": true, "result": {...}}
  {"id": "req-1", "ok": false, "error": {"code": "...", "message": "..."}}
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from forgemind_core.context_optimizer.context_builder import ContextBuilder
from forgemind_core.context_optimizer.relevance_scorer import RelevanceScorer
from forgemind_core.instruction_manager import InstructionManager
from forgemind_core.memory_core.memory_store import MemoryStore
from forgemind_core.schemas.models import AgentType, Memory, MemoryTier, Task
from forgemind_core.semantic_index.embeddings import EmbeddingStore
from forgemind_core.session_engine.session_tracker import SessionTracker

logger = logging.getLogger(__name__)


class BridgeError(Exception):
    """Error raised for bridge-level failures."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _parse_agent(agent: Optional[str], default: AgentType = AgentType.UNKNOWN) -> AgentType:
    if not agent:
        return default
    try:
        return AgentType(agent.lower())
    except ValueError as exc:
        raise BridgeError("INVALID_AGENT", f"Unsupported agent type: {agent}") from exc


def _parse_importance(importance: Optional[str], default: MemoryTier = MemoryTier.USEFUL) -> MemoryTier:
    if not importance:
        return default
    try:
        return MemoryTier(importance.lower())
    except ValueError as exc:
        raise BridgeError("INVALID_IMPORTANCE", f"Unsupported importance: {importance}") from exc


@dataclass
class ForgemindBridge:
    """Adapter for invoking ForgeMind core features with JSON-safe responses."""

    memory_store: MemoryStore
    embedding_store: EmbeddingStore
    scorer: RelevanceScorer
    context_builder: ContextBuilder
    session_tracker: SessionTracker
    instruction_manager: InstructionManager

    @classmethod
    def create(cls) -> "ForgemindBridge":
        memory_store = MemoryStore()
        embedding_store = EmbeddingStore()
        scorer = RelevanceScorer(embedding_store=embedding_store)
        context_builder = ContextBuilder(relevance_scorer=scorer)
        session_tracker = SessionTracker()
        instruction_manager = InstructionManager()
        return cls(
            memory_store=memory_store,
            embedding_store=embedding_store,
            scorer=scorer,
            context_builder=context_builder,
            session_tracker=session_tracker,
            instruction_manager=instruction_manager,
        )

    def handle(self, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
        handlers = {
            "memory_add": self.memory_add,
            "memory_list": self.memory_list,
            "memory_search": self.memory_search,
            "context_generate": self.context_generate,
            "session_start": self.session_start,
            "session_end": self.session_end,
            "session_history": self.session_history,
            "stats": self.stats,
            "instructions_preview": self.instructions_preview,
            "instructions_apply": self.instructions_apply,
            "instructions_rollback": self.instructions_rollback,
        }

        handler = handlers.get(tool)
        if handler is None:
            raise BridgeError("UNKNOWN_TOOL", f"Unsupported tool: {tool}")

        return handler(args)

    def memory_add(self, args: Dict[str, Any]) -> Dict[str, Any]:
        content = args.get("content")
        if not content or not isinstance(content, str):
            raise BridgeError("INVALID_ARGUMENT", "memory_add requires string argument: content")

        importance = _parse_importance(args.get("importance"), default=MemoryTier.USEFUL)
        agent_type = _parse_agent(args.get("agent"), default=AgentType.UNKNOWN)

        tags_raw = args.get("tags") or []
        if isinstance(tags_raw, str):
            tags = [tag.strip() for tag in tags_raw.split(",") if tag.strip()]
        elif isinstance(tags_raw, list):
            tags = [str(tag).strip() for tag in tags_raw if str(tag).strip()]
        else:
            raise BridgeError("INVALID_ARGUMENT", "tags must be a string or list of strings")

        metadata = args.get("metadata") or {}
        if not isinstance(metadata, dict):
            raise BridgeError("INVALID_ARGUMENT", "metadata must be an object")

        memory = Memory(
            content=content,
            importance=importance,
            agent_type=agent_type,
            tags=tags,
            metadata=metadata,
        )
        memory_id = self.memory_store.add_memory(memory)

        return {
            "memory_id": memory_id,
            "importance": importance.value,
            "agent": agent_type.value,
            "tags": tags,
        }

    def memory_list(self, args: Dict[str, Any]) -> Dict[str, Any]:
        limit = int(args.get("limit", 20))
        if limit <= 0:
            raise BridgeError("INVALID_ARGUMENT", "limit must be greater than 0")

        agent = args.get("agent")
        importance = args.get("importance")
        tags_raw = args.get("tags")
        tags: Optional[List[str]]

        if tags_raw is None:
            tags = None
        elif isinstance(tags_raw, str):
            tags = [tag.strip() for tag in tags_raw.split(",") if tag.strip()]
        elif isinstance(tags_raw, list):
            tags = [str(tag).strip() for tag in tags_raw if str(tag).strip()]
        else:
            raise BridgeError("INVALID_ARGUMENT", "tags must be a string or list of strings")

        memories = self.memory_store.query_memories(
            tags=tags,
            agent_type=_parse_agent(agent) if agent else None,
            importance=_parse_importance(importance) if importance else None,
            limit=limit,
        )

        return {
            "count": len(memories),
            "memories": [m.to_dict() for m in memories],
        }

    def memory_search(self, args: Dict[str, Any]) -> Dict[str, Any]:
        query = args.get("query")
        if not query or not isinstance(query, str):
            raise BridgeError("INVALID_ARGUMENT", "memory_search requires string argument: query")

        top_k = int(args.get("top_k", 10))
        if top_k <= 0:
            raise BridgeError("INVALID_ARGUMENT", "top_k must be greater than 0")

        memories = self.memory_store.get_all_memories(limit=1000)
        if not memories:
            return {"count": 0, "results": []}

        search_results = self.embedding_store.search(
            query=query,
            candidates=[m.content for m in memories],
            top_k=top_k,
        )

        # Map content+score back to memory entries, preserving ordering.
        results = []
        used_ids = set()
        for content, score in search_results:
            matched = next(
                (m for m in memories if m.content == content and m.id not in used_ids),
                None,
            )
            if matched is None:
                continue
            used_ids.add(matched.id)
            results.append(
                {
                    "memory_id": matched.id,
                    "content": matched.content,
                    "score": score,
                    "importance": matched.importance.value,
                    "agent": matched.agent_type.value,
                    "tags": matched.tags,
                }
            )

        return {
            "count": len(results),
            "results": results,
        }

    def context_generate(self, args: Dict[str, Any]) -> Dict[str, Any]:
        task_description = args.get("task")
        if not task_description or not isinstance(task_description, str):
            raise BridgeError("INVALID_ARGUMENT", "context_generate requires string argument: task")

        max_tokens = int(args.get("max_tokens", 8000))
        if max_tokens <= 0:
            raise BridgeError("INVALID_ARGUMENT", "max_tokens must be greater than 0")

        priority = int(args.get("priority", 5))
        if priority < 1 or priority > 10:
            raise BridgeError("INVALID_ARGUMENT", "priority must be between 1 and 10")

        task = Task(
            description=task_description,
            agent_type=_parse_agent(args.get("agent"), default=AgentType.COPILOT),
            max_tokens=max_tokens,
            priority=priority,
        )

        all_memories = self.memory_store.get_all_memories(limit=1000)
        if not all_memories:
            return {
                "task": task.to_dict(),
                "bundle": None,
                "message": "No memories available for context generation.",
            }

        bundle = self.context_builder.build_bundle(task, all_memories)

        # Update reuse counts for selected memories.
        for item in bundle.items:
            existing = self.memory_store.get_memory(item.memory_id)
            if existing is None:
                continue
            self.memory_store.update_memory(
                item.memory_id,
                {"reuse_count": existing.reuse_count + 1},
            )

        return {
            "task": task.to_dict(),
            "bundle": bundle.to_dict(),
        }

    def session_start(self, args: Dict[str, Any]) -> Dict[str, Any]:
        agent = _parse_agent(args.get("agent"), default=AgentType.UNKNOWN)
        session = self.session_tracker.create_session(agent)
        return {"session": session.to_dict()}

    def session_end(self, args: Dict[str, Any]) -> Dict[str, Any]:
        session = self.session_tracker.get_current_session()
        if session is None:
            raise BridgeError("NO_ACTIVE_SESSION", "No active session to end")

        session_id = str(args.get("session_id") or session.id)
        summary = str(args.get("summary") or "")

        ended = self.session_tracker.end_session(session_id=session_id, summary=summary)
        if ended is None:
            raise BridgeError("SESSION_END_FAILED", f"Unable to end session: {session_id}")

        return {"session": ended.to_dict()}

    def session_history(self, args: Dict[str, Any]) -> Dict[str, Any]:
        limit = int(args.get("limit", 20))
        if limit <= 0:
            raise BridgeError("INVALID_ARGUMENT", "limit must be greater than 0")

        agent_raw = args.get("agent")
        agent = _parse_agent(agent_raw) if agent_raw else None
        sessions = self.session_tracker.get_session_history(agent_type=agent, limit=limit)

        return {
            "count": len(sessions),
            "sessions": [session.to_dict() for session in sessions],
        }

    def stats(self, args: Dict[str, Any]) -> Dict[str, Any]:
        _ = args  # reserved for future options
        memories = self.memory_store.get_all_memories(limit=10000)
        session_stats = self.session_tracker.get_session_stats()
        embedding_stats = self.embedding_store.get_cache_stats()

        by_importance: Dict[str, int] = {}
        for memory in memories:
            key = memory.importance.value
            by_importance[key] = by_importance.get(key, 0) + 1

        return {
            "memories": {
                "total": len(memories),
                "by_importance": by_importance,
            },
            "sessions": session_stats,
            "embeddings": embedding_stats,
        }

    def instructions_preview(self, args: Dict[str, Any]) -> Dict[str, Any]:
        workspace = Path(str(args.get("workspace") or ".")).resolve()
        agents = args.get("agents") or ["all"]
        if isinstance(agents, str):
            agents = [a.strip() for a in agents.split(",") if a.strip()]
        if not isinstance(agents, list):
            raise BridgeError("INVALID_ARGUMENT", "agents must be a string or list")

        try:
            results = self.instruction_manager.preview(workspace=workspace, agents=agents)
        except ValueError as exc:
            raise BridgeError("INVALID_ARGUMENT", str(exc)) from exc

        return {
            "workspace": str(workspace),
            "count": len(results),
            "changed_count": sum(1 for result in results if result.changed),
            "results": [result.to_dict() for result in results],
        }

    def instructions_apply(self, args: Dict[str, Any]) -> Dict[str, Any]:
        workspace = Path(str(args.get("workspace") or ".")).resolve()
        agents = args.get("agents") or ["all"]
        if isinstance(agents, str):
            agents = [a.strip() for a in agents.split(",") if a.strip()]
        if not isinstance(agents, list):
            raise BridgeError("INVALID_ARGUMENT", "agents must be a string or list")

        backup = bool(args.get("backup", True))

        try:
            results = self.instruction_manager.apply(workspace=workspace, agents=agents, backup=backup)
        except ValueError as exc:
            raise BridgeError("INVALID_ARGUMENT", str(exc)) from exc

        return {
            "workspace": str(workspace),
            "count": len(results),
            "changed_count": sum(1 for result in results if result.changed),
            "results": [result.to_dict() for result in results],
        }

    def instructions_rollback(self, args: Dict[str, Any]) -> Dict[str, Any]:
        workspace = Path(str(args.get("workspace") or ".")).resolve()
        agents = args.get("agents") or ["all"]
        if isinstance(agents, str):
            agents = [a.strip() for a in agents.split(",") if a.strip()]
        if not isinstance(agents, list):
            raise BridgeError("INVALID_ARGUMENT", "agents must be a string or list")

        try:
            results = self.instruction_manager.rollback(workspace=workspace, agents=agents)
        except ValueError as exc:
            raise BridgeError("INVALID_ARGUMENT", str(exc)) from exc

        return {
            "workspace": str(workspace),
            "count": len(results),
            "restored_count": sum(1 for result in results if result.status == "restored"),
            "results": [result.to_dict() for result in results],
        }


def _write_response(payload: Dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, separators=(",", ":"), sort_keys=True) + "\n")
    sys.stdout.flush()


def _run_loop() -> int:
    bridge = ForgemindBridge.create()

    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue

        request_id: Any = None
        try:
            request = json.loads(line)
            request_id = request.get("id")
            tool = request.get("tool")
            args = request.get("arguments") or {}

            if not isinstance(tool, str) or not tool:
                raise BridgeError("INVALID_REQUEST", "Missing required field: tool")
            if not isinstance(args, dict):
                raise BridgeError("INVALID_REQUEST", "arguments must be an object")

            result = bridge.handle(tool, args)
            _write_response({"id": request_id, "ok": True, "result": result})

        except BridgeError as exc:
            _write_response(
                {
                    "id": request_id,
                    "ok": False,
                    "error": {"code": exc.code, "message": exc.message},
                }
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Unhandled bridge exception")
            _write_response(
                {
                    "id": request_id,
                    "ok": False,
                    "error": {"code": "INTERNAL_ERROR", "message": str(exc)},
                }
            )

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="ForgeMind MCP Python bridge")
    parser.add_argument("--mode", choices=["loop"], default="loop")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)

    if args.mode == "loop":
        return _run_loop()

    return 1


if __name__ == "__main__":
    sys.exit(main())
