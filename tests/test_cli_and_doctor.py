"""End-to-end tests for bin/agent-rules CLI and doctor health checks."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from agent_rules.doctor import run_doctor

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI_BIN = REPO_ROOT / "bin" / "agent-rules"


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(CLI_BIN), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_lint_and_tokens_json() -> None:
    res_lint = _run_cli("lint", "--json")
    assert res_lint.returncode == 0, res_lint.stdout + res_lint.stderr
    lint_data = json.loads(res_lint.stdout)
    assert lint_data["ok"] is True
    assert lint_data["issues"] == []

    res_tok = _run_cli("tokens", "--json")
    assert res_tok.returncode == 0
    tok_data = json.loads(res_tok.stdout)
    assert tok_data["totals"]["tokens"] > 0
    adapters = {a["entry_path"]: a for a in tok_data["transitive_adapters"]}
    assert adapters["CLAUDE.md"]["duplicated_sentinels"] == []
    assert adapters["rules/adapters/antigravity.md"]["duplicated_sentinels"] == []


def test_doctor_with_mock_home_symlinks(tmp_path: Path) -> None:
    mock_home = tmp_path / "home"
    (mock_home / ".codex").mkdir(parents=True)
    (mock_home / ".gemini").mkdir(parents=True)
    (mock_home / ".codex" / "AGENTS.md").symlink_to(REPO_ROOT / "AGENTS.md")
    (mock_home / ".gemini" / "AGENTS.md").symlink_to(
        REPO_ROOT / "rules" / "adapters" / "antigravity.md"
    )

    report = run_doctor(REPO_ROOT, home_dir=mock_home)
    assert report.ok is True
    by_id = {a.agent_id: a for a in report.adapters}
    assert by_id["codex"].status == "linked_ok"
    assert by_id["antigravity"].status == "linked_ok"
    assert by_id["claude-code"].status == "not_configured"


def test_cli_init_and_docs_archive(tmp_path: Path) -> None:
    proj = tmp_path / "cli-proj"
    proj.mkdir()
    res_init = _run_cli("init", str(proj), "--type", "软件开发", "--json")
    assert res_init.returncode == 0, res_init.stdout + res_init.stderr
    init_data = json.loads(res_init.stdout)
    assert init_data["lint_issues"] == []

    ref = proj / "Reference_myself"
    (ref / "01. PRD-20260101-v1.0.md").write_text("old", encoding="utf-8")
    (ref / "01. PRD-20261201-v1.1.md").write_text("new", encoding="utf-8")

    res_arch = _run_cli("docs-archive", str(proj), "--apply", "--json")
    assert res_arch.returncode == 0
    arch_data = json.loads(res_arch.stdout)
    assert len(arch_data["moves"]) == 1
