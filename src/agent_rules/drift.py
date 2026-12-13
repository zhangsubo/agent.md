"""Deterministic diff trigger classification, mechanical drift checks, and report validation."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Sequence, cast

from agent_rules.docs_manager import plan_version_archive
from agent_rules.linter import lint_project
from agent_rules.models import (
    DriftConclusion,
    DriftFinding,
    DriftPreflightResult,
    DriftReport,
    DriftSeverity,
    DriftTriggerDecision,
)
from agent_rules.schemas import validate_against_schema

_HIGH_SIGNAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "rule-or-agent-config",
        re.compile(r"(?:^|/)(?:AGENTS\.md|CLAUDE\.md|rules/.*\.md|SKILL\.md)$"),
    ),
    (
        "build-or-manifest",
        re.compile(
            r"(?:^|/)(?:package\.json|pyproject\.toml|Cargo\.toml|go\.mod|Makefile|Dockerfile|docker-compose\.ya?ml)$"
        ),
    ),
    (
        "schema-or-migration",
        re.compile(r"(?:^|/)(?:migrations?/|schemas?/|prisma/schema\.prisma|.*\.sql$)"),
    ),
    (
        "api-or-auth-boundary",
        re.compile(r"(?:^|/)(?:routes?/|api/|openapi\.ya?ml|auth/|permissions?/|middleware/)"),
    ),
    (
        "ci-or-deploy",
        re.compile(r"(?:^|/)(?:\.github/workflows/|deploy/|k8s/|terraform/|wrangler\.)"),
    ),
)

_COMMENT_ONLY_RE = re.compile(r"^\s*(?:#|//|/\*|\*|\*/|<!--|-->|$)")
_NPM_CMD_RE = re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:run\s+)?([a-zA-Z0-9:_-]+)")
_MAKE_CMD_RE = re.compile(r"\bmake\s+([a-zA-Z0-9_-]+)")


def classify_diff_trigger(
    diff_text: str,
    changed_files: Sequence[str],
) -> DriftTriggerDecision:
    """Deterministically decide whether a git diff warrants a rule/doc drift review."""
    files = tuple(sorted(set(f.strip() for f in changed_files if f.strip())))
    if not files:
        return DriftTriggerDecision(
            should_review=False,
            reasons=("No changed files.",),
            changed_files=(),
            high_signal_files=(),
        )

    reasons: list[str] = []
    high_signal: list[str] = []
    for rel in files:
        for label, pat in _HIGH_SIGNAL_PATTERNS:
            if pat.search(rel):
                high_signal.append(rel)
                reasons.append(f"{label}: {rel}")
                break

    if high_signal:
        return DriftTriggerDecision(
            should_review=True,
            reasons=tuple(reasons),
            changed_files=files,
            high_signal_files=tuple(sorted(set(high_signal))),
        )

    added_or_removed = [
        line[1:]
        for line in diff_text.splitlines()
        if (line.startswith("+") or line.startswith("-"))
        and not line.startswith(("+++", "---"))
    ]
    meaningful_changes = [
        ln for ln in added_or_removed if not _COMMENT_ONLY_RE.match(ln)
    ]
    if not meaningful_changes:
        return DriftTriggerDecision(
            should_review=False,
            reasons=("Only whitespace or comment changes detected; skip drift review.",),
            changed_files=files,
            high_signal_files=(),
        )

    if len(files) >= 5 or len(meaningful_changes) >= 40:
        return DriftTriggerDecision(
            should_review=True,
            reasons=(
                f"Substantial code diff ({len(files)} files, {len(meaningful_changes)} changed lines).",
            ),
            changed_files=files,
            high_signal_files=(),
        )

    return DriftTriggerDecision(
        should_review=False,
        reasons=(
            f"Small implementation-only diff ({len(files)} files, {len(meaningful_changes)} lines) "
            "without manifest/API/schema/rule changes.",
        ),
        changed_files=files,
        high_signal_files=(),
    )


def _find_missing_referenced_commands(project_dir: Path) -> list[str]:
    docs_to_scan = [
        project_dir / "AGENTS.md",
        project_dir / "Reference_myself" / "00. README.md",
    ]
    doc_text = "\n".join(
        p.read_text(encoding="utf-8") for p in docs_to_scan if p.is_file()
    )
    if not doc_text:
        return []

    missing: list[str] = []
    pkg_json = project_dir / "package.json"
    if pkg_json.is_file():
        try:
            raw: object = json.loads(pkg_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raw = {}
        scripts: dict[str, object] = {}
        if isinstance(raw, dict) and isinstance(raw.get("scripts"), dict):
            scripts = cast(dict[str, object], raw["scripts"])
        builtins = {"install", "ci", "add", "remove", "exec", "dlx", "init"}
        for m in _NPM_CMD_RE.finditer(doc_text):
            script_name = m.group(1)
            if script_name not in builtins and script_name not in scripts:
                missing.append(f"package.json missing script: {script_name}")

    makefile = project_dir / "Makefile"
    if makefile.is_file():
        mk_targets = set(
            re.findall(
                r"^([a-zA-Z0-9_-]+)\s*:",
                makefile.read_text(encoding="utf-8", errors="replace"),
                re.MULTILINE,
            )
        )
        for m in _MAKE_CMD_RE.finditer(doc_text):
            target = m.group(1)
            if target not in mk_targets:
                missing.append(f"Makefile missing target: {target}")

    return sorted(set(missing))


def collect_mechanical_drift(
    project_dir: Path,
    base_ref: str | None = None,
    repo_root: Path | None = None,
) -> DriftPreflightResult:
    """Run all deterministic drift checks before invoking an LLM semantic review."""
    resolved = project_dir.resolve()
    trigger: DriftTriggerDecision | None = None
    if base_ref is not None:
        diff_proc = subprocess.run(
            ["git", "diff", base_ref],
            cwd=str(resolved),
            capture_output=True,
            text=True,
            check=False,
        )
        files_proc = subprocess.run(
            ["git", "diff", "--name-only", base_ref],
            cwd=str(resolved),
            capture_output=True,
            text=True,
            check=False,
        )
        if diff_proc.returncode == 0 and files_proc.returncode == 0:
            trigger = classify_diff_trigger(
                diff_proc.stdout,
                files_proc.stdout.splitlines(),
            )

    issues = tuple(lint_project(resolved, repo_root=repo_root))
    missing_cmds = tuple(_find_missing_referenced_commands(resolved))
    unarchived = tuple(plan_version_archive(resolved / "Reference_myself"))
    return DriftPreflightResult(
        project_dir=str(resolved),
        trigger=trigger,
        mechanical_issues=issues,
        missing_referenced_commands=missing_cmds,
        unarchived_docs=unarchived,
    )


def _extract_section(markdown_text: str, heading: str) -> str:
    pattern = re.compile(
        rf"^##\s+{re.escape(heading)}\s*$(?P<body>.*?)(?=^##\s+|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    m = pattern.search(markdown_text)
    return m.group("body").strip() if m else ""


def _parse_bullet_field(section: str, label: str) -> str:
    m = re.search(rf"^\s*-\s*{re.escape(label)}[：:]\s*(.+?)\s*$", section, re.MULTILINE)
    return m.group(1).strip() if m else ""


def _parse_list_items(section: str) -> tuple[str, ...]:
    items: list[str] = []
    for line in section.splitlines():
        m = re.match(r"^\s*(?:-|\d+\.)\s+(.+?)\s*$", line)
        if m and m.group(1).strip():
            items.append(m.group(1).strip())
    return tuple(items)


def parse_and_validate_drift_report(markdown_text: str) -> DriftReport:
    """Parse a Markdown drift report and validate it against schemas/drift-report.schema.json."""
    title_m = re.search(
        r"^#\s+(Agent Rules Drift Review\s*-\s*(\d{4}-\d{2}-\d{2}))\s*$",
        markdown_text,
        re.MULTILINE,
    )
    if not title_m:
        raise ValueError(
            "Report must start with '# Agent Rules Drift Review - YYYY-MM-DD'."
        )
    title = title_m.group(1).strip()
    date_str = title_m.group(2).strip()

    summary_sec = _extract_section(markdown_text, "Summary")
    if not summary_sec:
        raise ValueError("Missing '## Summary' section.")
    scope = _parse_bullet_field(summary_sec, "检查范围")
    change_type = _parse_bullet_field(summary_sec, "变更类型")
    raw_conclusion = _parse_bullet_field(summary_sec, "总体结论")
    valid_conclusions: tuple[DriftConclusion, ...] = (
        "No change needed",
        "Needs writeback",
        "Needs user decision",
    )
    if raw_conclusion not in valid_conclusions:
        raise ValueError(
            f"Invalid 总体结论 {raw_conclusion!r}; expected one of {valid_conclusions}."
        )
    conclusion = cast(DriftConclusion, raw_conclusion)

    findings_sec = _extract_section(markdown_text, "Findings")
    findings: list[DriftFinding] = []
    if findings_sec:
        blocks = re.split(r"(?m)^###\s+", findings_sec)
        for block in blocks:
            blk = block.strip()
            if not blk:
                continue
            header_line, _, body = blk.partition("\n")
            hm = re.match(r"^(P[123])\s*-\s*(.+)$", header_line.strip())
            if not hm:
                raise ValueError(f"Invalid finding header: '### {header_line}'")
            sev = cast(DriftSeverity, hm.group(1))
            ftitle = hm.group(2).strip()
            findings.append(
                DriftFinding(
                    severity=sev,
                    title=ftitle,
                    evidence=_parse_bullet_field(body, "变更依据"),
                    stale_files=_parse_bullet_field(body, "可能过期的文件"),
                    suggested_action=_parse_bullet_field(body, "建议动作"),
                    needs_user_confirmation=_parse_bullet_field(body, "是否需要用户确认"),
                )
            )

    no_change = _parse_list_items(_extract_section(markdown_text, "No Change Needed"))
    writeback = _parse_list_items(_extract_section(markdown_text, "Suggested Writeback Plan"))
    residual = _parse_list_items(_extract_section(markdown_text, "Residual Risk"))

    report = DriftReport(
        title=title,
        date=date_str,
        scope=scope,
        change_type=change_type,
        overall_conclusion=conclusion,
        findings=tuple(findings),
        no_change_needed=no_change,
        writeback_plan=writeback,
        residual_risk=residual,
    )
    errors = validate_against_schema(report.to_dict(), "drift-report.schema.json")
    if errors:
        raise ValueError("Drift report failed schema validation: " + "; ".join(errors))
    return report
