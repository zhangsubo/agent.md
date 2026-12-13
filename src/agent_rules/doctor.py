"""Read-only installation & multi-agent symlink health check."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from agent_rules.linter import lint_repo
from agent_rules.models import ADAPTER_REGISTRY, LintIssue
from agent_rules.token_metrics import resolve_includes

AdapterStatus = Literal["linked_ok", "not_configured", "broken_or_drifted"]


@dataclass(frozen=True)
class AdapterHealth:
    agent_id: str
    display_name: str
    target_path: str
    expected_source: str
    status: AdapterStatus
    detail: str
    expanded_tokens: int | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class DoctorReport:
    repo_root: str
    cli_executable: bool
    repo_lint_issues: tuple[LintIssue, ...]
    adapters: tuple[AdapterHealth, ...]

    @property
    def ok(self) -> bool:
        return (
            self.cli_executable
            and not self.repo_lint_issues
            and all(a.status != "broken_or_drifted" for a in self.adapters)
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "repo_root": self.repo_root,
            "ok": self.ok,
            "cli_executable": self.cli_executable,
            "repo_lint_issues": [i.to_dict() for i in self.repo_lint_issues],
            "adapters": [a.to_dict() for a in self.adapters],
        }


def run_doctor(repo_root: Path, home_dir: Path | None = None) -> DoctorReport:
    """Verify repo lint, CLI executability, and all configured agent symlinks/adapters."""
    root = repo_root.resolve()
    home = home_dir.resolve() if home_dir is not None else Path.home().resolve()

    cli_bin = root / "bin" / "agent-rules"
    cli_ok = cli_bin.is_file() and os.access(cli_bin, os.X_OK)
    lint_issues = tuple(lint_repo(root))

    adapter_results: list[AdapterHealth] = []
    for spec in ADAPTER_REGISTRY:
        target = home / spec.default_target_rel_home
        expected = (root / spec.source_rel_path).resolve()
        if not target.exists() and not target.is_symlink():
            adapter_results.append(
                AdapterHealth(
                    agent_id=spec.agent_id,
                    display_name=spec.display_name,
                    target_path=str(target),
                    expected_source=str(expected),
                    status="not_configured",
                    detail="Target entry file is not configured.",
                    expanded_tokens=None,
                )
            )
            continue

        if spec.install_mode == "symlink":
            if target.is_symlink() and target.resolve() == expected:
                metrics = resolve_includes(expected, root)
                adapter_results.append(
                    AdapterHealth(
                        agent_id=spec.agent_id,
                        display_name=spec.display_name,
                        target_path=str(target),
                        expected_source=str(expected),
                        status="linked_ok",
                        detail=f"Symlink matches {spec.source_rel_path}",
                        expanded_tokens=metrics.expanded_tokens,
                    )
                )
            else:
                actual = str(target.resolve()) if target.exists() else "<dangling>"
                adapter_results.append(
                    AdapterHealth(
                        agent_id=spec.agent_id,
                        display_name=spec.display_name,
                        target_path=str(target),
                        expected_source=str(expected),
                        status="broken_or_drifted",
                        detail=f"Expected symlink -> {expected}, found {actual}",
                        expanded_tokens=None,
                    )
                )
        else:
            text = target.read_text(encoding="utf-8", errors="replace")
            if "AGENTS.md" in text and text.lstrip().startswith("@"):
                metrics = resolve_includes(target, root)
                adapter_results.append(
                    AdapterHealth(
                        agent_id=spec.agent_id,
                        display_name=spec.display_name,
                        target_path=str(target),
                        expected_source=str(expected),
                        status="linked_ok",
                        detail="Template adapter imports AGENTS.md",
                        expanded_tokens=metrics.expanded_tokens,
                    )
                )
            else:
                adapter_results.append(
                    AdapterHealth(
                        agent_id=spec.agent_id,
                        display_name=spec.display_name,
                        target_path=str(target),
                        expected_source=str(expected),
                        status="broken_or_drifted",
                        detail="Claude adapter exists but does not @-import AGENTS.md",
                        expanded_tokens=None,
                    )
                )

    return DoctorReport(
        repo_root=str(root),
        cli_executable=cli_ok,
        repo_lint_issues=lint_issues,
        adapters=tuple(adapter_results),
    )
