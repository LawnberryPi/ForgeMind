"""ForgeMind command-line interface."""

import argparse
import logging
import sys
import json
from datetime import datetime
from pathlib import Path

from forgemind_core.memory_core.memory_store import MemoryStore
from forgemind_core.context_optimizer.context_builder import ContextBuilder
from forgemind_core.context_optimizer.relevance_scorer import RelevanceScorer, ScoringWeights
from forgemind_core.semantic_index.embeddings import EmbeddingStore
from forgemind_core.session_engine.session_tracker import SessionTracker
from forgemind_core.instruction_manager import InstructionManager
from forgemind_core.schemas.models import Memory, Task, AgentType, MemoryTier


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ForgemindCLI:
    """Command-line interface for ForgeMind."""
    
    def __init__(self):
        """Initialize CLI."""
        self.memory_store = MemoryStore()
        self.embedding_store = EmbeddingStore()
        self.scorer = RelevanceScorer(embedding_store=self.embedding_store)
        self.context_builder = ContextBuilder(relevance_scorer=self.scorer)
        self.session_tracker = SessionTracker()
        self.instruction_manager = InstructionManager()
    
    def cmd_memory_add(self, args):
        """Add a new memory."""
        importance = MemoryTier(args.importance.lower()) if args.importance else MemoryTier.USEFUL
        agent_type = AgentType(args.agent.lower()) if args.agent else AgentType.UNKNOWN
        tags = args.tags.split(",") if args.tags else []
        
        memory = Memory(
            content=args.content,
            importance=importance,
            agent_type=agent_type,
            tags=tags,
        )
        
        memory_id = self.memory_store.add_memory(memory)
        print(f"✓ Added memory {memory_id}")
        print(f"  Tags: {', '.join(tags) if tags else '(none)'}")
        print(f"  Importance: {importance.value}")
    
    def cmd_memory_list(self, args):
        """List memories with optional filtering."""
        agent_type = AgentType(args.agent.lower()) if args.agent else None
        importance = MemoryTier(args.importance.lower()) if args.importance else None
        tags = args.tags.split(",") if args.tags else None
        
        memories = self.memory_store.query_memories(
            tags=tags,
            agent_type=agent_type,
            importance=importance,
            limit=args.limit,
        )
        
        if not memories:
            print("No memories found.")
            return
        
        print(f"\n{'ID':<40} {'Importance':<15} {'Reused':<8} {'Created':<20}")
        print("-" * 85)
        for memory in memories:
            created = memory.created_at.strftime("%Y-%m-%d %H:%M:%S")
            print(f"{memory.id:<40} {memory.importance.value:<15} {memory.reuse_count:<8} {created:<20}")
        
        print(f"\nTotal: {len(memories)} memories")
    
    def cmd_memory_search(self, args):
        """Search memories by content similarity."""
        all_memories = self.memory_store.get_all_memories(limit=1000)
        if not all_memories:
            print("No memories available to search.")
            return
        
        results = self.embedding_store.search(
            query=args.query,
            candidates=[m.content for m in all_memories],
            top_k=args.top_k,
        )
        
        print(f"\nSearch results for: {args.query}\n")
        print(f"{'Score':<8} {'Content Preview':<60}")
        print("-" * 70)
        
        for i, (content, score) in enumerate(results):
            preview = content[:57] + "..." if len(content) > 60 else content
            print(f"{score:.3f}   {preview}")
        
        print(f"\nFound {len(results)} results")
    
    def cmd_memory_delete(self, args):
        """Delete a memory."""
        success = self.memory_store.delete_memory(args.id)
        if success:
            print(f"✓ Deleted memory {args.id}")
        else:
            print(f"✗ Memory {args.id} not found")
    
    def cmd_memory_export(self, args):
        """Export memories to JSON."""
        export_path = args.path or ".forgemind/exports/memories.json"
        self.memory_store.export_to_json(export_path)
        print(f"✓ Exported memories to {export_path}")
    
    def cmd_memory_import(self, args):
        """Import memories from JSON."""
        count = self.memory_store.import_from_json(args.path, overwrite=args.overwrite)
        print(f"✓ Imported {count} memories from {args.path}")
    
    def cmd_context_generate(self, args):
        """Generate a context bundle for a task."""
        agent_type = AgentType(args.agent.lower()) if args.agent else AgentType.COPILOT
        
        task = Task(
            description=args.task,
            agent_type=agent_type,
            max_tokens=args.max_tokens,
            priority=args.priority,
        )
        
        # Get all memories as candidates
        all_memories = self.memory_store.get_all_memories(limit=1000)
        if not all_memories:
            print("No memories available for context generation.")
            return
        
        # Update reuse counts for selected memories
        bundle = self.context_builder.build_bundle(task, all_memories)
        
        print(f"\n{'='*70}")
        print(f"Context Bundle for Task: {task.description[:50]}...")
        print(f"{'='*70}")
        print(f"\nAgent Type: {task.agent_type.value}")
        print(f"Total Tokens: {bundle.total_tokens}/{bundle.max_tokens_budget} ({bundle.tokens_used_ratio:.1f}%)")
        print(f"\nMemories by Tier:")
        print(f"  - Critical (Tier 1): {bundle.tier_1_count}")
        print(f"  - Relevant (Tier 2): {bundle.tier_2_count}")
        print(f"  - Supplemental (Tier 3): {bundle.tier_3_count}")
        
        if args.verbose:
            print(f"\n{'Context Bundle Items:'}")
            print("-" * 70)
            for item in bundle.items:
                print(f"\n[{item.tier.value}] Score: {item.relevance_score:.3f} | Tokens: {item.tokens}")
                print(f"Content (first 100 chars):")
                preview = item.content[:100] + "..." if len(item.content) > 100 else item.content
                print(f"  {preview}")
        
        # Update reuse counts
        for item in bundle.items:
            existing_memory = self.memory_store.get_memory(item.memory_id)
            if existing_memory is None:
                continue
            self.memory_store.update_memory(
                item.memory_id,
                {'reuse_count': existing_memory.reuse_count + 1}
            )
        
        # Save bundle to file if requested
        if args.output:
            output_data = bundle.to_dict()
            with open(args.output, 'w') as f:
                json.dump(output_data, f, indent=2)
            print(f"\n✓ Bundle saved to {args.output}")
    
    def cmd_session_start(self, args):
        """Start a new session."""
        agent_type = AgentType(args.agent.lower()) if args.agent else AgentType.UNKNOWN
        session = self.session_tracker.create_session(agent_type)
        print(f"✓ Started session {session.id}")
        print(f"  Agent: {session.agent_type.value}")
    
    def cmd_session_end(self, args):
        """End the current session."""
        session = self.session_tracker.get_current_session()
        if not session:
            print("No active session to end.")
            return
        
        ended = self.session_tracker.end_session(
            session.id,
            summary=args.summary or "",
        )
        if ended:
            print(f"✓ Ended session {ended.id}")
            print(f"  Duration: {ended.duration_seconds:.1f}s")
            print(f"  Memories used: {len(ended.memories_used)}")
    
    def cmd_session_history(self, args):
        """List session history."""
        agent_type = AgentType(args.agent.lower()) if args.agent else None
        sessions = self.session_tracker.get_session_history(agent_type=agent_type, limit=args.limit)
        
        if not sessions:
            print("No sessions found.")
            return
        
        print(f"\n{'Agent':<15} {'Start Time':<20} {'Duration (s)':<15} {'Memories':<10}")
        print("-" * 60)
        for session in sessions:
            duration = session.duration_seconds or 0
            start_time = session.start_time.strftime("%Y-%m-%d %H:%M:%S")
            print(f"{session.agent_type.value:<15} {start_time:<20} {duration:<15.1f} {len(session.memories_used):<10}")
    
    def cmd_stats(self, args):
        """Show ForgeMind statistics."""
        all_memories = self.memory_store.get_all_memories(limit=10000)
        session_stats = self.session_tracker.get_session_stats()
        embedding_stats = self.embedding_store.get_cache_stats()
        
        print(f"\n{'='*50}")
        print(f"ForgeMind Statistics")
        print(f"{'='*50}")
        
        print(f"\nMemories:")
        print(f"  Total: {len(all_memories)}")
        if all_memories:
            by_importance = {}
            for m in all_memories:
                key = m.importance.value
                by_importance[key] = by_importance.get(key, 0) + 1
            for importance, count in sorted(by_importance.items()):
                print(f"  - {importance}: {count}")
        
        print(f"\nSessions:")
        print(f"  Total: {session_stats['total_sessions']}")
        print(f"  Active: {session_stats['active_sessions']}")
        if session_stats['sessions_by_agent']:
            for agent, count in sorted(session_stats['sessions_by_agent'].items()):
                print(f"  - {agent}: {count}")
        
        print(f"\nEmbeddings Cache:")
        print(f"  Cached: {embedding_stats['cached_embeddings']}")
        print(f"  Size: {embedding_stats['cache_size_bytes'] / 1024 / 1024:.2f} MB")
        
        print()

    def cmd_instructions_preview(self, args):
        """Preview instruction file updates."""
        agents = [a.strip() for a in args.agents.split(",") if a.strip()]
        workspace = Path(args.workspace).resolve()
        results = self.instruction_manager.preview(workspace=workspace, agents=agents)

        print(f"\nForgeMind instruction preview ({workspace}):")
        for result in results:
            marker = "~" if result.status == "unchanged" else "+"
            print(f" {marker} {result.status:<9} {result.file_path}")

        changed = sum(1 for result in results if result.changed)
        print(f"\nTotal files: {len(results)} | Would change: {changed}")

    def cmd_instructions_apply(self, args):
        """Apply instruction file updates."""
        agents = [a.strip() for a in args.agents.split(",") if a.strip()]
        workspace = Path(args.workspace).resolve()
        results = self.instruction_manager.apply(
            workspace=workspace,
            agents=agents,
            backup=not args.no_backup,
        )

        print(f"\nForgeMind instruction apply ({workspace}):")
        for result in results:
            marker = "~" if result.status == "unchanged" else "✓"
            print(f" {marker} {result.status:<9} {result.file_path}")
            if result.backup_path:
                print(f"    backup: {result.backup_path}")

        changed = sum(1 for result in results if result.changed)
        print(f"\nTotal files: {len(results)} | Updated: {changed}")

    def cmd_instructions_rollback(self, args):
        """Rollback instruction files from backups."""
        agents = [a.strip() for a in args.agents.split(",") if a.strip()]
        workspace = Path(args.workspace).resolve()
        results = self.instruction_manager.rollback(workspace=workspace, agents=agents)

        print(f"\nForgeMind instruction rollback ({workspace}):")
        for result in results:
            marker = "✓" if result.status == "restored" else "-"
            print(f" {marker} {result.status:<9} {result.file_path}")

        restored = sum(1 for result in results if result.status == "restored")
        print(f"\nTotal files: {len(results)} | Restored: {restored}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="ForgeMind - Local-first project intelligence for AI coding agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  forgemind memory add --content "Fix websocket reconnect bug" --importance critical
  forgemind memory list --limit 20
  forgemind memory search --query "websocket reconnect"
  forgemind context --task "Implement new API endpoint" --agent copilot --max-tokens 8000
  forgemind stats
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Memory commands
    memory_parser = subparsers.add_parser("memory", help="Memory management")
    memory_subs = memory_parser.add_subparsers(dest="memory_cmd", required=True)
    
    # memory add
    add_parser = memory_subs.add_parser("add", help="Add a new memory")
    add_parser.add_argument("--content", required=True, help="Memory content")
    add_parser.add_argument("--importance", choices=["critical", "important", "useful", "supplemental"], 
                           default="useful", help="Memory importance level")
    add_parser.add_argument("--tags", help="Comma-separated tags")
    add_parser.add_argument("--agent", choices=[a.value for a in AgentType], help="Agent type")
    
    # memory list
    list_parser = memory_subs.add_parser("list", help="List memories")
    list_parser.add_argument("--limit", type=int, default=20, help="Max memories to show")
    list_parser.add_argument("--agent", choices=[a.value for a in AgentType], help="Filter by agent")
    list_parser.add_argument("--importance", choices=["critical", "important", "useful", "supplemental"],
                            help="Filter by importance")
    list_parser.add_argument("--tags", help="Comma-separated tags filter")
    
    # memory search
    search_parser = memory_subs.add_parser("search", help="Search memories")
    search_parser.add_argument("--query", required=True, help="Search query")
    search_parser.add_argument("--top-k", type=int, default=10, help="Number of results")
    
    # memory delete
    delete_parser = memory_subs.add_parser("delete", help="Delete a memory")
    delete_parser.add_argument("--id", required=True, help="Memory ID to delete")
    
    # memory export
    export_parser = memory_subs.add_parser("export", help="Export memories to JSON")
    export_parser.add_argument("--path", help="Export file path")
    
    # memory import
    import_parser = memory_subs.add_parser("import", help="Import memories from JSON")
    import_parser.add_argument("--path", required=True, help="Import file path")
    import_parser.add_argument("--overwrite", action="store_true", help="Overwrite existing memories")
    
    # Context commands
    context_parser = subparsers.add_parser("context", help="Context generation")
    context_parser.add_argument("--task", required=True, help="Task description")
    context_parser.add_argument("--agent", choices=[a.value for a in AgentType],
                               default="copilot", help="Agent type")
    context_parser.add_argument("--max-tokens", type=int, default=8000, help="Max token budget")
    context_parser.add_argument("--priority", type=int, default=5, help="Task priority (1-10)")
    context_parser.add_argument("--verbose", action="store_true", help="Show detailed output")
    context_parser.add_argument("--output", help="Save bundle to JSON file")
    
    # Session commands
    session_parser = subparsers.add_parser("session", help="Session management")
    session_subs = session_parser.add_subparsers(dest="session_cmd", required=True)
    
    # session start
    start_parser = session_subs.add_parser("start", help="Start a new session")
    start_parser.add_argument("--agent", choices=[a.value for a in AgentType],
                             help="Agent type")
    
    # session end
    end_parser = session_subs.add_parser("end", help="End current session")
    end_parser.add_argument("--summary", help="Session summary")
    
    # session history
    history_parser = session_subs.add_parser("history", help="View session history")
    history_parser.add_argument("--agent", choices=[a.value for a in AgentType], help="Filter by agent")
    history_parser.add_argument("--limit", type=int, default=20, help="Number of sessions")
    
    # Stats command
    subparsers.add_parser("stats", help="Show ForgeMind statistics")

    # Instructions commands
    instructions_parser = subparsers.add_parser("instructions", help="Manage AI agent instruction files")
    instructions_subs = instructions_parser.add_subparsers(dest="instructions_cmd", required=True)

    # instructions preview
    instructions_preview = instructions_subs.add_parser("preview", help="Preview instruction updates")
    instructions_preview.add_argument("--workspace", default=".", help="Workspace root path")
    instructions_preview.add_argument(
        "--agents",
        default="all",
        help="Comma-separated targets: all,copilot,claude,cursor,codex",
    )

    # instructions apply
    instructions_apply = instructions_subs.add_parser("apply", help="Apply instruction updates")
    instructions_apply.add_argument("--workspace", default=".", help="Workspace root path")
    instructions_apply.add_argument(
        "--agents",
        default="all",
        help="Comma-separated targets: all,copilot,claude,cursor,codex",
    )
    instructions_apply.add_argument("--no-backup", action="store_true", help="Skip .bak backup creation")

    # instructions rollback
    instructions_rollback = instructions_subs.add_parser("rollback", help="Restore instruction files from .bak")
    instructions_rollback.add_argument("--workspace", default=".", help="Workspace root path")
    instructions_rollback.add_argument(
        "--agents",
        default="all",
        help="Comma-separated targets: all,copilot,claude,cursor,codex",
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    cli = ForgemindCLI()
    
    try:
        if args.command == "memory":
            if args.memory_cmd == "add":
                cli.cmd_memory_add(args)
            elif args.memory_cmd == "list":
                cli.cmd_memory_list(args)
            elif args.memory_cmd == "search":
                cli.cmd_memory_search(args)
            elif args.memory_cmd == "delete":
                cli.cmd_memory_delete(args)
            elif args.memory_cmd == "export":
                cli.cmd_memory_export(args)
            elif args.memory_cmd == "import":
                cli.cmd_memory_import(args)
        
        elif args.command == "context":
            cli.cmd_context_generate(args)
        
        elif args.command == "session":
            if args.session_cmd == "start":
                cli.cmd_session_start(args)
            elif args.session_cmd == "end":
                cli.cmd_session_end(args)
            elif args.session_cmd == "history":
                cli.cmd_session_history(args)
        
        elif args.command == "stats":
            cli.cmd_stats(args)

        elif args.command == "instructions":
            if args.instructions_cmd == "preview":
                cli.cmd_instructions_preview(args)
            elif args.instructions_cmd == "apply":
                cli.cmd_instructions_apply(args)
            elif args.instructions_cmd == "rollback":
                cli.cmd_instructions_rollback(args)
        
        return 0
    
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        print(f"✗ Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
