"""Tests for deterministic project initialization and Reference_myself doc archiving."""

from __future__ import annotations

import json
from pathlib import Path

from agent_rules.docs_manager import (
    apply_version_archive,
    parse_versioned_doc,
    plan_version_archive,
)
from agent_rules.initializer import detect_project, scaffold_project
from agent_rules.models import ProjectType

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_detect_and_scaffold_node_project(tmp_path: Path) -> None:
    proj = tmp_path / "web-app"
    proj.mkdir()
    (proj / "package.json").write_text(
        json.dumps(
            {
                "name": "web-app",
                "scripts": {"test": "vitest", "lint": "eslint .", "build": "vite build"},
            }
        ),
        encoding="utf-8",
    )
    (proj / "pnpm-lock.yaml").write_text("lockfileVersion: 9\n", encoding="utf-8")

    dry = scaffold_project(proj, repo_root=REPO_ROOT, dry_run=True)
    assert dry.facts.project_type == ProjectType.PROGRAMMING
    assert dry.facts.commands.install == "pnpm install"
    assert dry.facts.commands.test == "pnpm test"
    assert dry.facts.commands.lint == "pnpm run lint"
    assert not (proj / "AGENTS.md").exists()

    applied = scaffold_project(proj, repo_root=REPO_ROOT, dry_run=False)
    assert applied.lint_issues == ()
    assert (proj / "AGENTS.md").is_file()
    assert (proj / "CLAUDE.md").is_file()
    assert (proj / "Reference_myself" / "00. README.md").is_file()
    assert "pnpm run build" in (proj / "AGENTS.md").read_text(encoding="utf-8")


def test_detect_product_design_and_orca_worktree(tmp_path: Path) -> None:
    proj = tmp_path / "orca-product-space"
    (proj / "prd").mkdir(parents=True)
    (proj / ".orca").mkdir()

    facts = detect_project(proj)
    assert facts.project_type == ProjectType.PRODUCT_DESIGN
    assert facts.orca_managed is True

    res = scaffold_project(proj, repo_root=REPO_ROOT, dry_run=False)
    assert res.lint_issues == ()
    agents_text = (proj / "AGENTS.md").read_text(encoding="utf-8")
    assert "pm-workflow" in agents_text


def test_docs_archive_keeps_latest_and_moves_older_to_history_backup(
    tmp_path: Path,
) -> None:
    ref = tmp_path / "Reference_myself"
    ref.mkdir()
    (ref / "00. README.md").write_text("# Index\n", encoding="utf-8")
    (ref / "02. 技术设计文档-20260601-v1.0.md").write_text("v1.0", encoding="utf-8")
    (ref / "02. 技术设计文档-20261001-v1.1.md").write_text("v1.1", encoding="utf-8")
    (ref / "02. 技术设计文档-20261001-v1.2.md").write_text("v1.2", encoding="utf-8")

    parsed = parse_versioned_doc("02. 技术设计文档-20261001-v1.2.md")
    assert parsed is not None
    assert parsed.doc_number == "02"
    assert parsed.date_yyyymmdd == "20261001"
    assert parsed.version == (1, 2)

    planned = plan_version_archive(ref)
    assert len(planned) == 2
    assert all(m.kept_latest == "02. 技术设计文档-20261001-v1.2.md" for m in planned)

    applied = apply_version_archive(ref)
    assert len(applied) == 2
    assert (ref / "02. 技术设计文档-20261001-v1.2.md").is_file()
    assert not (ref / "02. 技术设计文档-20260601-v1.0.md").exists()
    assert (ref / "history_backup" / "02. 技术设计文档-20260601-v1.0.md").is_file()
    assert (ref / "history_backup" / "02. 技术设计文档-20261001-v1.1.md").is_file()
    assert plan_version_archive(ref) == []
