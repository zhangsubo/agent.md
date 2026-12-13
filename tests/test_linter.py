"""Tests for AR001-AR010 lint rules on live repo and seeded defect fixtures."""

from __future__ import annotations

import shutil
from pathlib import Path

from agent_rules.linter import (
    check_project_agents_structure,
    check_reference_myself,
    lint_project,
    lint_repo,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def _copy_minimal_repo(tmp_path: Path) -> Path:
    dest = tmp_path / "repo"
    for rel in (
        "AGENTS.md",
        "CLAUDE.md",
        "README.md",
        "install-example.sh",
    ):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, target)
    for folder in ("rules", "templates", ".baoyu-skills"):
        shutil.copytree(REPO_ROOT / folder, dest / folder)
    return dest


def test_live_repo_passes_all_lint_rules() -> None:
    issues = lint_repo(REPO_ROOT)
    assert issues == [], f"Unexpected lint issues: {issues}"


def test_ar001_detects_broken_global_and_relative_links(tmp_path: Path) -> None:
    repo = _copy_minimal_repo(tmp_path)
    (repo / "rules" / "core.md").write_text(
        "# Core\n\n- 见 `~/.agent-rules/rules/nonexistent.md` 与 [缺失](missing.md)。\n",
        encoding="utf-8",
    )
    codes = {(i.code, i.path) for i in lint_repo(repo)}
    assert ("AR001", "rules/core.md") in codes


def test_ar002_and_ar003_detect_duplicated_sentinel_and_bloated_claude(
    tmp_path: Path,
) -> None:
    repo = _copy_minimal_repo(tmp_path)
    (repo / "CLAUDE.md").write_text(
        "@~/.agent-rules/AGENTS.md\n\n"
        "## Project Knowledge\n\n"
        "<!-- >>> DeskSide Security Gateway >>> -->\n"
        "## DeskSide 安全网关协作规范\n"
        + ("- 冗余行。\n" * 10)
        + "<!-- <<< DeskSide Security Gateway <<< -->\n",
        encoding="utf-8",
    )
    issues = lint_repo(repo)
    codes = {i.code for i in issues if i.path == "CLAUDE.md"}
    assert "AR002" in codes
    assert "AR003" in codes


def test_ar004_detects_token_and_line_budget_overflow(tmp_path: Path) -> None:
    repo = _copy_minimal_repo(tmp_path)
    (repo / "rules" / "core.md").write_text(
        "# Core\n\n" + ("- 这是一条用于测试预算溢出的长规则说明文本。\n" * 40),
        encoding="utf-8",
    )
    codes = {(i.code, i.path) for i in lint_repo(repo)}
    assert ("AR004", "rules/core.md") in codes


def test_ar005_detects_cross_file_duplicate_bullets(tmp_path: Path) -> None:
    repo = _copy_minimal_repo(tmp_path)
    dup_line = "- 跨文件重复的唯一规范条目用于验证去重静态检查逻辑。"
    (repo / "rules" / "core.md").write_text(f"# Core\n\n{dup_line}\n", encoding="utf-8")
    (repo / "rules" / "project-docs.md").write_text(
        f"# Docs\n\n{dup_line}\n", encoding="utf-8"
    )
    codes = {i.code for i in lint_repo(repo)}
    assert "AR005" in codes


def test_ar006_detects_secret_patterns_in_tmp_fixture(tmp_path: Path) -> None:
    repo = _copy_minimal_repo(tmp_path)
    # Build synthetic token dynamically so no literal secret shape exists in source.
    synthetic_token = "ghp_" + ("A1b2C3d4" * 4)
    (repo / "rules" / "core.md").write_text(
        f"# Core\n\n- leaked: {synthetic_token}\n", encoding="utf-8"
    )
    codes = {(i.code, i.path) for i in lint_repo(repo)}
    assert ("AR006", "rules/core.md") in codes


def test_ar007_and_ar008_project_structure_and_reference_myself(tmp_path: Path) -> None:
    proj = tmp_path / "demo_proj"
    proj.mkdir()
    agents = proj / "AGENTS.md"
    agents.write_text("# Demo\n\n## Project Type\n\n- 未知类型\n", encoding="utf-8")
    struct_issues = check_project_agents_structure(agents, proj)
    assert any(i.code == "AR007" for i in struct_issues)

    ref = proj / "Reference_myself"
    ref.mkdir()
    (ref / "02. 设计-20260601-v1.0.md").write_text("old", encoding="utf-8")
    (ref / "02. 设计-20261001-v1.1.md").write_text("new", encoding="utf-8")
    (ref / "99. [auto]项目自述-yyyymmdd-v1.0.md").write_text(
        "本项目是一个用于「填写项目用途」的系统", encoding="utf-8"
    )
    ref_issues = check_reference_myself(ref, proj)
    msgs = " ".join(i.message for i in ref_issues)
    assert "00. README.md" in msgs
    assert "Duplicate numbered doc" in msgs
    assert "Unfilled template placeholder" in msgs

    proj_issues = lint_project(proj, repo_root=REPO_ROOT)
    assert any(i.code == "AR007" for i in proj_issues)
    assert any(i.code == "AR008" for i in proj_issues)


def test_ar009_and_ar010_skill_schema_and_installer_sync(tmp_path: Path) -> None:
    repo = _copy_minimal_repo(tmp_path)
    (repo / "templates" / "skills" / "example-skill" / "SKILL.md").write_text(
        "---\nname: Invalid_Skill\ndescription: too short\n---\n# Bad\n",
        encoding="utf-8",
    )
    (repo / "install-example.sh").write_text("#!/usr/bin/env sh\necho ok\n", encoding="utf-8")
    codes = {i.code for i in lint_repo(repo)}
    assert "AR009" in codes
    assert "AR010" in codes
