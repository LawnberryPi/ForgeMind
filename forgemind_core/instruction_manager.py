"""Manage AI agent instruction files with ForgeMind guidance blocks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

START_MARKER = "<!-- FORGEMIND:INSTRUCTIONS:START -->"
END_MARKER = "<!-- FORGEMIND:INSTRUCTIONS:END -->"

DEFAULT_AGENTS = ["copilot", "claude", "cursor", "codex"]

DEFAULT_FILE_MAP = {
    "copilot": [".github/copilot-instructions.md"],
    "claude": ["CLAUDE.md"],
    "cursor": [".cursor/rules/forgemind.mdc"],
    "codex": ["AGENTS.md"],
}


@dataclass
class InstructionUpdateResult:
    """Result of an instruction file operation."""

    file_path: str
    status: str
    changed: bool
    backup_path: Optional[str] = None
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "file_path": self.file_path,
            "status": self.status,
            "changed": self.changed,
            "backup_path": self.backup_path,
            "message": self.message,
        }


class InstructionManager:
    """Apply and maintain ForgeMind instruction blocks across agent files."""

    def normalize_agents(self, agents: Optional[Iterable[str]]) -> List[str]:
        if not agents:
            return DEFAULT_AGENTS.copy()

        parsed = [a.strip().lower() for a in agents if a and a.strip()]
        if not parsed or "all" in parsed:
            return DEFAULT_AGENTS.copy()

        unsupported = [a for a in parsed if a not in DEFAULT_FILE_MAP]
        if unsupported:
            unsupported_str = ", ".join(sorted(set(unsupported)))
            raise ValueError(f"Unsupported agent target(s): {unsupported_str}")

        return sorted(set(parsed), key=parsed.index)

    def discover_target_files(self, workspace: Path, agents: Optional[Iterable[str]] = None) -> List[Path]:
        selected_agents = self.normalize_agents(agents)

        targets: List[Path] = []
        for agent in selected_agents:
            for rel_path in DEFAULT_FILE_MAP[agent]:
                targets.append(workspace / rel_path)

        # Include existing instruction templates in repo where present.
        for pattern in [".github/instructions/**/*.instructions.md", ".github/**/*.instructions.md"]:
            for found in workspace.glob(pattern):
                if found.is_file() and found not in targets:
                    targets.append(found)

        return self._unique_paths(targets)

    def preview(self, workspace: Path, agents: Optional[Iterable[str]] = None) -> List[InstructionUpdateResult]:
        results: List[InstructionUpdateResult] = []

        for file_path in self.discover_target_files(workspace, agents):
            existing = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
            updated = self._upsert_block(existing)

            if existing == updated:
                status = "unchanged"
                changed = False
            else:
                status = "create" if not file_path.exists() else "update"
                changed = True

            results.append(
                InstructionUpdateResult(
                    file_path=str(file_path),
                    status=status,
                    changed=changed,
                    message="Preview only",
                )
            )

        return results

    def apply(
        self,
        workspace: Path,
        agents: Optional[Iterable[str]] = None,
        backup: bool = True,
    ) -> List[InstructionUpdateResult]:
        results: List[InstructionUpdateResult] = []

        for file_path in self.discover_target_files(workspace, agents):
            existing = file_path.read_text(encoding="utf-8") if file_path.exists() else ""
            updated = self._upsert_block(existing)

            if existing == updated:
                results.append(
                    InstructionUpdateResult(
                        file_path=str(file_path),
                        status="unchanged",
                        changed=False,
                        message="Already up to date",
                    )
                )
                continue

            backup_path: Optional[str] = None
            if backup and file_path.exists():
                backup_file = file_path.with_suffix(file_path.suffix + ".bak")
                backup_file.write_text(existing, encoding="utf-8")
                backup_path = str(backup_file)

            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(updated, encoding="utf-8")

            results.append(
                InstructionUpdateResult(
                    file_path=str(file_path),
                    status="create" if not existing else "update",
                    changed=True,
                    backup_path=backup_path,
                    message="Applied ForgeMind instruction block",
                )
            )

        return results

    def rollback(self, workspace: Path, agents: Optional[Iterable[str]] = None) -> List[InstructionUpdateResult]:
        results: List[InstructionUpdateResult] = []

        for file_path in self.discover_target_files(workspace, agents):
            backup_file = file_path.with_suffix(file_path.suffix + ".bak")
            if not backup_file.exists():
                results.append(
                    InstructionUpdateResult(
                        file_path=str(file_path),
                        status="no_backup",
                        changed=False,
                        message="No backup file found",
                    )
                )
                continue

            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(backup_file.read_text(encoding="utf-8"), encoding="utf-8")
            results.append(
                InstructionUpdateResult(
                    file_path=str(file_path),
                    status="restored",
                    changed=True,
                    backup_path=str(backup_file),
                    message="Restored from backup",
                )
            )

        return results

    def _upsert_block(self, text: str) -> str:
        managed_block = self._managed_block()

        if START_MARKER in text and END_MARKER in text:
            start = text.index(START_MARKER)
            end = text.index(END_MARKER) + len(END_MARKER)
            prefix = text[:start].rstrip()
            suffix = text[end:].lstrip()

            parts = [part for part in [prefix, managed_block, suffix] if part]
            return "\n\n".join(parts) + "\n"

        if not text.strip():
            return managed_block + "\n"

        return text.rstrip() + "\n\n" + managed_block + "\n"

    @staticmethod
    def _managed_block() -> str:
        lines = [
            START_MARKER,
            "## ForgeMind workflow",
            "",
            "Use ForgeMind to keep high-value context durable and token-efficient.",
            "",
            "- Before non-trivial tasks, generate context:",
            "  - `forgemind context --task \"<task>\" --agent <agent> --max-tokens 8000`",
            "- Capture durable decisions and lessons:",
            "  - `forgemind memory add --content \"<decision or lesson>\" --importance important --tags \"<tags>\"`",
            "- Reuse prior knowledge before new work:",
            "  - `forgemind memory search --query \"<topic>\"`",
            "- Keep session continuity when relevant:",
            "  - `forgemind session start --agent <agent>`",
            "  - `forgemind session end --summary \"<summary>\"`",
            END_MARKER,
        ]
        return "\n".join(lines)

    @staticmethod
    def _unique_paths(paths: List[Path]) -> List[Path]:
        seen = set()
        unique: List[Path] = []
        for path in paths:
            key = str(path.resolve()) if path.exists() else str(path)
            if key in seen:
                continue
            seen.add(key)
            unique.append(path)
        return unique
