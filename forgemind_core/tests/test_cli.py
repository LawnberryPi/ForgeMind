"""Tests for CLI command routing and command handlers."""

import argparse
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import forgemind_core.cli as cli_module
from forgemind_core.schemas.models import (
    AgentType,
    ContextBundle,
    ContextBundleItem,
    ContextBundleTier,
    Memory,
    MemoryTier,
    Session,
)


@pytest.fixture
def cli_instance():
    """Create ForgemindCLI instance without heavy constructor dependencies."""
    cli = cli_module.ForgemindCLI.__new__(cli_module.ForgemindCLI)
    cli.memory_store = Mock()
    cli.embedding_store = Mock()
    cli.scorer = Mock()
    cli.context_builder = Mock()
    cli.session_tracker = Mock()
    return cli


class TestForgemindCLIHandlers:
    """Test direct CLI handler methods."""

    def test_cmd_memory_add(self, cli_instance, capsys):
        cli_instance.memory_store.add_memory.return_value = "mem-123"
        args = argparse.Namespace(
            content="Keep auth logic centralized",
            importance="important",
            agent="copilot",
            tags="auth,architecture",
        )

        cli_instance.cmd_memory_add(args)
        out = capsys.readouterr().out

        assert "Added memory mem-123" in out
        cli_instance.memory_store.add_memory.assert_called_once()

    def test_cmd_memory_list_empty(self, cli_instance, capsys):
        cli_instance.memory_store.query_memories.return_value = []
        args = argparse.Namespace(limit=10, agent=None, importance=None, tags=None)

        cli_instance.cmd_memory_list(args)
        out = capsys.readouterr().out

        assert "No memories found." in out

    def test_cmd_memory_search_no_memories(self, cli_instance, capsys):
        cli_instance.memory_store.get_all_memories.return_value = []
        args = argparse.Namespace(query="retry logic", top_k=5)

        cli_instance.cmd_memory_search(args)
        out = capsys.readouterr().out

        assert "No memories available to search." in out

    def test_cmd_memory_search_with_results(self, cli_instance, capsys):
        cli_instance.memory_store.get_all_memories.return_value = [
            Memory(content="retry websocket connections"),
            Memory(content="database retry policy"),
        ]
        cli_instance.embedding_store.search.return_value = [
            ("retry websocket connections", 0.91),
            ("database retry policy", 0.63),
        ]
        args = argparse.Namespace(query="retry", top_k=2)

        cli_instance.cmd_memory_search(args)
        out = capsys.readouterr().out

        assert "Search results for: retry" in out
        assert "Found 2 results" in out

    def test_cmd_memory_delete(self, cli_instance, capsys):
        cli_instance.memory_store.delete_memory.side_effect = [True, False]

        cli_instance.cmd_memory_delete(argparse.Namespace(id="exists"))
        first_out = capsys.readouterr().out
        assert "Deleted memory exists" in first_out

        cli_instance.cmd_memory_delete(argparse.Namespace(id="missing"))
        second_out = capsys.readouterr().out
        assert "not found" in second_out

    def test_cmd_memory_export_and_import(self, cli_instance, capsys):
        cli_instance.memory_store.import_from_json.return_value = 3

        cli_instance.cmd_memory_export(argparse.Namespace(path=None))
        export_out = capsys.readouterr().out
        assert "Exported memories" in export_out

        cli_instance.cmd_memory_import(argparse.Namespace(path="input.json", overwrite=True))
        import_out = capsys.readouterr().out
        assert "Imported 3 memories" in import_out

    def test_cmd_context_generate_empty_memory_store(self, cli_instance, capsys):
        cli_instance.memory_store.get_all_memories.return_value = []
        args = argparse.Namespace(
            task="Build API",
            agent="copilot",
            max_tokens=1200,
            priority=5,
            verbose=False,
            output=None,
        )

        cli_instance.cmd_context_generate(args)
        out = capsys.readouterr().out
        assert "No memories available for context generation." in out

    def test_cmd_context_generate_updates_reuse_and_writes_output(self, cli_instance, tmp_path, capsys):
        source_memory = Memory(content="Keep retry policy explicit", reuse_count=2)
        cli_instance.memory_store.get_all_memories.return_value = [source_memory]
        cli_instance.memory_store.get_memory.return_value = source_memory

        bundle = ContextBundle(
            items=[
                ContextBundleItem(
                    memory_id=source_memory.id,
                    content=source_memory.content,
                    tier=ContextBundleTier.TIER_1_CRITICAL,
                    tokens=42,
                    relevance_score=0.9,
                )
            ],
            task_description="Build API",
            total_tokens=42,
            max_tokens_budget=1200,
            agent_type=AgentType.COPILOT,
        )
        cli_instance.context_builder.build_bundle.return_value = bundle

        out_path = tmp_path / "bundle.json"
        args = argparse.Namespace(
            task="Build API",
            agent="copilot",
            max_tokens=1200,
            priority=5,
            verbose=True,
            output=str(out_path),
        )

        cli_instance.cmd_context_generate(args)
        output = capsys.readouterr().out

        assert "Context Bundle for Task" in output
        assert out_path.exists()
        cli_instance.memory_store.update_memory.assert_called_once()

    def test_session_commands(self, cli_instance, capsys):
        created = Session(agent_type=AgentType.COPILOT)
        created.id = "session-1"
        cli_instance.session_tracker.create_session.return_value = created

        cli_instance.cmd_session_start(argparse.Namespace(agent="copilot"))
        start_out = capsys.readouterr().out
        assert "Started session session-1" in start_out

        cli_instance.session_tracker.get_current_session.return_value = None
        cli_instance.cmd_session_end(argparse.Namespace(summary="done"))
        end_none_out = capsys.readouterr().out
        assert "No active session" in end_none_out

        ended = Session(agent_type=AgentType.COPILOT, id="session-1", memories_used=["m1"]) 
        ended.end_time = ended.start_time
        cli_instance.session_tracker.get_current_session.return_value = created
        cli_instance.session_tracker.end_session.return_value = ended
        cli_instance.cmd_session_end(argparse.Namespace(summary="done"))
        end_out = capsys.readouterr().out
        assert "Ended session session-1" in end_out

    def test_cmd_session_history_and_stats(self, cli_instance, capsys):
        session = Session(agent_type=AgentType.COPILOT)
        session.end_time = session.start_time
        cli_instance.session_tracker.get_session_history.return_value = [session]
        cli_instance.session_tracker.get_session_stats.return_value = {
            "total_sessions": 5,
            "active_sessions": 1,
            "sessions_by_agent": {"copilot": 5},
        }
        cli_instance.memory_store.get_all_memories.return_value = [
            Memory(content="a", importance=MemoryTier.CRITICAL),
            Memory(content="b", importance=MemoryTier.USEFUL),
        ]
        cli_instance.embedding_store.get_cache_stats.return_value = {
            "cached_embeddings": 2,
            "cache_size_bytes": 1024,
        }

        cli_instance.cmd_session_history(argparse.Namespace(agent=None, limit=20))
        history_out = capsys.readouterr().out
        assert "Duration" in history_out

        cli_instance.cmd_stats(argparse.Namespace())
        stats_out = capsys.readouterr().out
        assert "ForgeMind Statistics" in stats_out


class TestMainEntryPoint:
    """Test `main()` command dispatch."""

    def test_main_without_command_returns_1(self, monkeypatch):
        monkeypatch.setattr(cli_module.sys, "argv", ["forgemind"])
        rc = cli_module.main()
        assert rc == 1

    def test_main_routes_memory_add(self, monkeypatch):
        fake_cli = SimpleNamespace(cmd_memory_add=Mock())
        monkeypatch.setattr(cli_module, "ForgemindCLI", lambda: fake_cli)
        monkeypatch.setattr(
            cli_module.sys,
            "argv",
            ["forgemind", "memory", "add", "--content", "hello"],
        )

        rc = cli_module.main()

        assert rc == 0
        fake_cli.cmd_memory_add.assert_called_once()

    def test_main_exception_path_returns_1(self, monkeypatch):
        def _boom(_args):
            raise RuntimeError("boom")

        fake_cli = SimpleNamespace(cmd_stats=_boom)
        monkeypatch.setattr(cli_module, "ForgemindCLI", lambda: fake_cli)
        monkeypatch.setattr(cli_module.sys, "argv", ["forgemind", "stats"])

        rc = cli_module.main()
        assert rc == 1


if __name__ == "__main__":
    pytest.main([__file__])
