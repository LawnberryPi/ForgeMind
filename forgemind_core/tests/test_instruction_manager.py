"""Tests for instruction file manager."""

from pathlib import Path

import pytest

from forgemind_core.instruction_manager import (
    InstructionManager,
    START_MARKER,
    END_MARKER,
)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    return tmp_path


@pytest.fixture
def manager() -> InstructionManager:
    return InstructionManager()


class TestInstructionManager:
    def test_preview_includes_default_targets(self, manager: InstructionManager, workspace: Path):
        results = manager.preview(workspace, agents=["copilot", "claude"])

        paths = {Path(r.file_path).name for r in results}
        assert "copilot-instructions.md" in paths
        assert "CLAUDE.md" in paths

    def test_apply_creates_and_inserts_managed_block(self, manager: InstructionManager, workspace: Path):
        target = workspace / "AGENTS.md"
        target.write_text("# Existing\n", encoding="utf-8")

        results = manager.apply(workspace, agents=["codex"], backup=True)
        assert len(results) == 1
        assert results[0].changed is True
        assert results[0].status == "update"

        updated = target.read_text(encoding="utf-8")
        assert START_MARKER in updated
        assert END_MARKER in updated
        assert "# Existing" in updated

        backup = target.with_suffix(".md.bak")
        assert backup.exists()

    def test_apply_is_idempotent(self, manager: InstructionManager, workspace: Path):
        manager.apply(workspace, agents=["codex"], backup=False)
        second = manager.apply(workspace, agents=["codex"], backup=False)

        assert second[0].status == "unchanged"
        assert second[0].changed is False

    def test_rollback_restores_backup(self, manager: InstructionManager, workspace: Path):
        target = workspace / "AGENTS.md"
        target.write_text("original\n", encoding="utf-8")

        manager.apply(workspace, agents=["codex"], backup=True)
        target.write_text("mutated\n", encoding="utf-8")

        rollback_results = manager.rollback(workspace, agents=["codex"])
        assert rollback_results[0].status == "restored"
        assert target.read_text(encoding="utf-8") == "original\n"

    def test_invalid_agent_raises(self, manager: InstructionManager, workspace: Path):
        with pytest.raises(ValueError):
            manager.preview(workspace, agents=["not_an_agent"])


if __name__ == "__main__":
    pytest.main([__file__])
