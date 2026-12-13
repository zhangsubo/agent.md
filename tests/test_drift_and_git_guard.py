"""Tests for drift trigger classification, report validation, script CLI, and git preflight."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from agent_rules.drift import (
    classify_diff_trigger,
    collect_mechanical_drift,
    parse_and_validate_drift_report,
)
from agent_rules.git_guard import run_git_preflight
from agent_rules.initializer import scaffold_project

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_classify_diff_trigger_skips_comments_and_triggers_on_manifest() -> None:
    comment_diff = "--- a/src/app.py\n+++ b/src/app.py\n@@ -1 +1 @@\n-# old comment\n+# new comment\n"
    dec_skip = classify_diff_trigger(comment_diff, ["src/app.py"])
    assert dec_skip.should_review is False

    dec_trigger = classify_diff_trigger("+added", ["pyproject.toml"])
    assert dec_trigger.should_review is True
    assert "pyproject.toml" in dec_trigger.high_signal_files


def test_parse_and_validate_drift_report_valid_and_invalid() -> None:
    valid_md = """# Agent Rules Drift Review - 2026-12-13

## Summary

- 检查范围：HEAD~1..HEAD
- 变更类型：构建脚本变更
- 总体结论：Needs writeback

## Findings

### P2 - 构建命令变更

- 变更依据：package.json 删除了 build:legacy 脚本
- 可能过期的文件：AGENTS.md
- 建议动作：将验证命令更新为 npm run build
- 是否需要用户确认：否

## No Change Needed

- CLAUDE.md 仍保持薄入口。

## Suggested Writeback Plan

1. 更新：AGENTS.md 验证命令
2. 不更新：CLAUDE.md
3. 需要用户判断：无

## Residual Risk

- 未检查部署流水线外部脚本。
"""
    report = parse_and_validate_drift_report(valid_md)
    assert report.overall_conclusion == "Needs writeback"
    assert len(report.findings) == 1
    assert report.findings[0].severity == "P2"

    invalid_md = "# Agent Rules Drift Review - 2026-12-13\n\n## Summary\n\n- 总体结论：BadValue\n"
    with pytest.raises(ValueError, match="Invalid 总体结论"):
        parse_and_validate_drift_report(invalid_md)


def test_drift_check_detects_missing_npm_script_and_runs_skill_script(
    tmp_path: Path,
) -> None:
    proj = tmp_path / "drift-demo"
    proj.mkdir()
    (proj / "package.json").write_text(
        json.dumps({"name": "drift-demo", "scripts": {"test": "pytest"}}),
        encoding="utf-8",
    )
    scaffold_project(proj, repo_root=REPO_ROOT, dry_run=False)
    agents = proj / "AGENTS.md"
    agents.write_text(
        agents.read_text(encoding="utf-8") + "\n- 额外命令：`npm run deploy-old`\n",
        encoding="utf-8",
    )

    res = collect_mechanical_drift(proj, repo_root=REPO_ROOT)
    assert any("deploy-old" in cmd for cmd in res.missing_referenced_commands)

    script = (
        REPO_ROOT
        / "templates"
        / "skills"
        / "agent-rules-drift-check"
        / "scripts"
        / "drift_check.py"
    )
    proc = subprocess.run(
        [sys.executable, str(script), "--project-dir", str(proj), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert any("deploy-old" in c for c in payload["missing_referenced_commands"])


def test_git_preflight_blocks_forbidden_paths_and_unignored_reference_myself(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "git-demo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    # Isolate from host global core.excludesfile so unignored files are tested deterministically.
    subprocess.run(
        ["git", "config", "core.excludesfile", "/dev/null"],
        cwd=str(repo),
        check=True,
    )
    (repo / ".env").write_text("PORT=8080\n", encoding="utf-8")
    subprocess.run(["git", "add", "-f", ".env"], cwd=str(repo), check=True)
    (repo / "Reference_myself").mkdir()
    (repo / "Reference_myself" / "00. README.md").write_text("# idx\n", encoding="utf-8")

    report = run_git_preflight(repo, deskside_bin=tmp_path / "missing-guard")
    assert report.ok is False
    assert ".env" in report.forbidden_paths
    assert report.reference_myself_gitignored is False
