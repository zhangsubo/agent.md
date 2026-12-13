"""Deterministic rule, schema, budget, reference, and project linter (AR001-AR010)."""

from __future__ import annotations

import re
import subprocess
from collections import defaultdict
from pathlib import Path

from agent_rules.docs_manager import plan_version_archive
from agent_rules.models import (
    ADAPTER_REGISTRY,
    MAX_TRANSITIVE_ADAPTER_TOKENS,
    REPO_RULE_BUDGETS,
    REQUIRED_PROJECT_AGENTS_HEADINGS,
    LintIssue,
    ProjectType,
)
from agent_rules.schemas import parse_frontmatter, validate_against_schema
from agent_rules.token_metrics import (
    count_tokens,
    extract_include_targets,
    measure_file,
    resolve_include_target,
    resolve_includes,
)

_MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\((?P<target>[^)]+)\)")
_GLOBAL_RULE_PATH_RE = re.compile(r"~/.agent-rules/(?P<rel>[A-Za-z0-9._/\-]+)")
_H2_RE = re.compile(r"^##\s+(?P<heading>.+?)\s*$", re.MULTILINE)
_BULLET_RE = re.compile(r"^\s*-\s+(?P<body>.+?)\s*$")

_FORBIDDEN_CLAUDE_HEADINGS = frozenset(
    {
        "Project Knowledge",
        "Verification Matrix",
        "Tech Stack",
        "Protected Areas",
        "Known Gotchas",
    }
)

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("private-key-header", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")),
    ("openai-key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    ("github-pat", re.compile(r"\b(?:ghp|gho|ghu|ghs)_[A-Za-z0-9]{20,}\b")),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{16,}\b")),
    (
        "credential-uri",
        re.compile(r"\b(?:postgres|mysql|mongodb|redis|amqp|https?)://[^/\s:@]+:[^/\s@]{6,}@"),
    ),
    (
        "hardcoded-secret-assign",
        re.compile(
            r"""(?i)\b(?:api_key|secret_key|access_token|private_key|password)\s*[:=]\s*["'][^"'\s]{12,}["']"""
        ),
    ),
)

_UNFILLED_PLACEHOLDERS: tuple[str, ...] = (
    "填写项目用途",
    "填写核心问题",
    "填写安装命令",
    "00.READEME.md",
)

_CATCHALL_SKILL_PHRASES: tuple[str, ...] = (
    "通用任务",
    "所有任务",
    "any task",
    "general purpose",
)


def _iter_repo_markdown_files(repo_root: Path) -> list[Path]:
    result: list[Path] = []
    skip_dirs = {
        ".git",
        ".code-review-graph",
        "Reference_myself",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        "benchmarks",
    }
    for path in sorted(repo_root.rglob("*.md")):
        rel_parts = path.relative_to(repo_root).parts
        if any(part in skip_dirs for part in rel_parts):
            continue
        result.append(path)
    return result


def _strip_code_fences(text: str) -> list[tuple[int, str]]:
    out: list[tuple[int, str]] = []
    in_fence = False
    for idx, line in enumerate(text.splitlines(), start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append((idx, line))
    return out


def _check_broken_references(repo_root: Path, md_files: list[Path]) -> list[LintIssue]:
    """AR001: Validate @-includes, ~/.agent-rules/... paths, and local markdown links."""
    issues: list[LintIssue] = []
    for path in md_files:
        rel = str(path.relative_to(repo_root))
        text = path.read_text(encoding="utf-8")

        for line_no, raw_target in extract_include_targets(text):
            if "{{" in raw_target and "}}" in raw_target:
                target = resolve_include_target(raw_target, path, repo_root)
            else:
                target = resolve_include_target(raw_target, path, repo_root)
            if not target.exists():
                issues.append(
                    LintIssue(
                        code="AR001",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message=f"Broken @-include target: {raw_target!r} -> {target}",
                    )
                )

        for line_no, line in _strip_code_fences(text):
            for m in _GLOBAL_RULE_PATH_RE.finditer(line):
                sub_rel = m.group("rel").rstrip(".,;:)`")
                if not sub_rel or "..." in sub_rel or "<" in sub_rel:
                    continue
                if sub_rel.endswith("/"):
                    target_path = repo_root / sub_rel.rstrip("/")
                else:
                    target_path = repo_root / sub_rel
                if not target_path.exists():
                    issues.append(
                        LintIssue(
                            code="AR001",
                            severity="error",
                            path=rel,
                            line=line_no,
                            message=f"Broken ~/.agent-rules/ reference: {sub_rel!r}",
                        )
                    )

            for m in _MD_LINK_RE.finditer(line):
                raw_link = m.group("target").strip()
                if (
                    raw_link.startswith(("http://", "https://", "mailto:", "#"))
                    or raw_link.startswith("~/")
                    or raw_link.startswith("file://")
                ):
                    continue
                clean_link = raw_link.split("#", 1)[0].strip()
                if not clean_link:
                    continue
                resolved = (path.parent / clean_link).resolve()
                if not resolved.exists():
                    issues.append(
                        LintIssue(
                            code="AR001",
                            severity="error",
                            path=rel,
                            line=line_no,
                            message=f"Broken local Markdown link: {raw_link!r}",
                        )
                    )
    return issues


def _check_transitive_duplication_and_adapters(repo_root: Path) -> list[LintIssue]:
    """AR002 & AR003: Adapter deduplication, thin CLAUDE.md, and transitive budgets."""
    issues: list[LintIssue] = []
    adapter_candidates = [
        repo_root / "CLAUDE.md",
        repo_root / "rules" / "adapters" / "antigravity.md",
        repo_root / "templates" / "adapters" / "CLAUDE.md",
        repo_root / "templates" / "project" / "CLAUDE.md",
    ]
    for path in adapter_candidates:
        if not path.is_file():
            continue
        rel = str(path.relative_to(repo_root))
        metrics = resolve_includes(path, repo_root)
        for sentinel in metrics.duplicated_sentinels:
            issues.append(
                LintIssue(
                    code="AR002",
                    severity="error",
                    path=rel,
                    line=None,
                    message=(
                        f"Sentinel block {sentinel!r} is duplicated across "
                        f"@-included files ({', '.join(metrics.included_paths)})."
                    ),
                )
            )
        for heading in metrics.duplicated_headings:
            issues.append(
                LintIssue(
                    code="AR002",
                    severity="error",
                    path=rel,
                    line=None,
                    message=f"Heading '## {heading}' is duplicated across @-included files.",
                )
            )
        if metrics.expanded_tokens > MAX_TRANSITIVE_ADAPTER_TOKENS:
            issues.append(
                LintIssue(
                    code="AR004",
                    severity="error",
                    path=rel,
                    line=None,
                    message=(
                        f"Transitive expanded prompt is {metrics.expanded_tokens} tokens "
                        f"(budget <= {MAX_TRANSITIVE_ADAPTER_TOKENS})."
                    ),
                )
            )

        if path.name == "CLAUDE.md":
            text = path.read_text(encoding="utf-8")
            lines = text.splitlines()
            if not lines or not lines[0].strip().startswith("@") or "AGENTS.md" not in lines[0]:
                issues.append(
                    LintIssue(
                        code="AR003",
                        severity="error",
                        path=rel,
                        line=1,
                        message="CLAUDE.md must begin with an @...AGENTS.md import.",
                    )
                )
            if len(lines) > 12:
                issues.append(
                    LintIssue(
                        code="AR003",
                        severity="error",
                        path=rel,
                        line=None,
                        message=f"CLAUDE.md has {len(lines)} lines (thin adapter budget <= 12).",
                    )
                )
            tok = count_tokens(text)
            if tok > 120:
                issues.append(
                    LintIssue(
                        code="AR003",
                        severity="error",
                        path=rel,
                        line=None,
                        message=f"CLAUDE.md has {tok} tokens (thin adapter budget <= 120).",
                    )
                )
            for m in _H2_RE.finditer(text):
                if m.group("heading").strip() in _FORBIDDEN_CLAUDE_HEADINGS:
                    issues.append(
                        LintIssue(
                            code="AR003",
                            severity="error",
                            path=rel,
                            line=None,
                            message=(
                                f"CLAUDE.md must stay thin; move '## {m.group('heading')}' "
                                "to AGENTS.md or Reference_myself/."
                            ),
                        )
                    )
    return issues


def _check_budgets(repo_root: Path) -> list[LintIssue]:
    """AR004: Per-file token and line budgets."""
    issues: list[LintIssue] = []
    for spec in REPO_RULE_BUDGETS:
        path = repo_root / spec.rel_path
        if not path.is_file():
            issues.append(
                LintIssue(
                    code="AR004",
                    severity="error",
                    path=spec.rel_path,
                    line=None,
                    message="Required budgeted rule/template file is missing.",
                )
            )
            continue
        m = measure_file(path, repo_root)
        if m.tokens > spec.max_tokens:
            issues.append(
                LintIssue(
                    code="AR004",
                    severity="error",
                    path=spec.rel_path,
                    line=None,
                    message=f"Token budget exceeded: {m.tokens} > {spec.max_tokens} tokens.",
                )
            )
        if m.lines > spec.max_lines:
            issues.append(
                LintIssue(
                    code="AR004",
                    severity="error",
                    path=spec.rel_path,
                    line=None,
                    message=f"Line budget exceeded: {m.lines} > {spec.max_lines} lines.",
                )
            )
    return issues


def _normalize_bullet(text: str) -> str:
    return re.sub(r"[\s`*_。，、；：.,;:!！?？()（）\[\]]+", "", text).lower()


def _check_cross_file_bullet_duplication(repo_root: Path) -> list[LintIssue]:
    """AR005: Prevent copy-pasted normative bullets across AGENTS.md and rules/**."""
    issues: list[LintIssue] = []
    targets: list[Path] = [repo_root / "AGENTS.md"]
    rules_dir = repo_root / "rules"
    if rules_dir.is_dir():
        targets.extend(sorted(rules_dir.rglob("*.md")))

    seen: dict[str, list[tuple[str, int, str]]] = defaultdict(list)
    for path in targets:
        if not path.is_file():
            continue
        rel = str(path.relative_to(repo_root))
        for line_no, line in _strip_code_fences(path.read_text(encoding="utf-8")):
            m = _BULLET_RE.match(line)
            if not m:
                continue
            body = m.group("body").strip()
            norm = _normalize_bullet(body)
            if len(norm) < 18:
                continue
            seen[norm].append((rel, line_no, body))

    for occurrences in seen.values():
        distinct_files = {rel for rel, _, _ in occurrences}
        if len(distinct_files) > 1:
            first_rel, first_line, sample = occurrences[0]
            others = ", ".join(f"{r}:{ln}" for r, ln, _ in occurrences[1:])
            issues.append(
                LintIssue(
                    code="AR005",
                    severity="error",
                    path=first_rel,
                    line=first_line,
                    message=f"Duplicate normative bullet across files ({others}): {sample[:60]!r}",
                )
            )
    return issues


def _check_secrets(root: Path, files: list[Path]) -> list[LintIssue]:
    """AR006: Guard against leaked credentials or private credential URIs."""
    issues: list[LintIssue] = []
    for path in files:
        if not path.is_file():
            continue
        rel = str(path.relative_to(root))
        text = path.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), start=1):
            for pat_name, regex in _SECRET_PATTERNS:
                if regex.search(line):
                    issues.append(
                        LintIssue(
                            code="AR006",
                            severity="error",
                            path=rel,
                            line=line_no,
                            message=f"Potential secret/credential pattern matched ({pat_name}).",
                        )
                    )
    return issues


def check_project_agents_structure(agents_path: Path, base_dir: Path) -> list[LintIssue]:
    """AR007: Validate project-level AGENTS.md structure and project type."""
    issues: list[LintIssue] = []
    rel = str(agents_path.relative_to(base_dir))
    text = agents_path.read_text(encoding="utf-8")
    headings = {m.group("heading").strip() for m in _H2_RE.finditer(text)}
    for req in REQUIRED_PROJECT_AGENTS_HEADINGS:
        if req not in headings:
            issues.append(
                LintIssue(
                    code="AR007",
                    severity="error",
                    path=rel,
                    line=None,
                    message=f"Missing required project AGENTS.md heading: '## {req}'.",
                )
            )
    valid_types = [pt.value for pt in ProjectType]
    if not any(vt in text for vt in valid_types):
        issues.append(
            LintIssue(
                code="AR007",
                severity="error",
                path=rel,
                line=None,
                message=f"Project AGENTS.md must declare a valid Project Type ({', '.join(valid_types)}).",
            )
        )
    return issues


def check_reference_myself(reference_dir: Path, base_dir: Path) -> list[LintIssue]:
    """AR008: Enforce Reference_myself/ index size, archiving, and no live template bloat."""
    issues: list[LintIssue] = []
    if not reference_dir.is_dir():
        return issues

    readme = reference_dir / "00. README.md"
    rel_dir = str(reference_dir.relative_to(base_dir))
    if not readme.is_file():
        issues.append(
            LintIssue(
                code="AR008",
                severity="error",
                path=rel_dir,
                line=None,
                message="Reference_myself/ exists but is missing '00. README.md' index.",
            )
        )
    else:
        rm_metrics = measure_file(readme, base_dir)
        if rm_metrics.lines > 80 or rm_metrics.tokens > 800:
            issues.append(
                LintIssue(
                    code="AR008",
                    severity="error",
                    path=rm_metrics.path,
                    line=None,
                    message=(
                        f"00. README.md must stay a compact index "
                        f"(got {rm_metrics.lines}L / {rm_metrics.tokens}t; budget <= 80L / 800t)."
                    ),
                )
            )

    for move in plan_version_archive(reference_dir):
        src_rel = str(Path(move.source).relative_to(base_dir))
        issues.append(
            LintIssue(
                code="AR008",
                severity="error",
                path=src_rel,
                line=None,
                message=(
                    f"Duplicate numbered doc {move.doc_number}.* in Reference_myself/ root; "
                    f"archive to history_backup/ (latest is {move.kept_latest})."
                ),
            )
        )

    for entry in sorted(reference_dir.iterdir()):
        if not entry.is_file() or entry.suffix.lower() != ".md":
            continue
        text = entry.read_text(encoding="utf-8", errors="replace")
        rel_entry = str(entry.relative_to(base_dir))
        for placeholder in _UNFILLED_PLACEHOLDERS:
            if placeholder in text:
                issues.append(
                    LintIssue(
                        code="AR008",
                        severity="error",
                        path=rel_entry,
                        line=None,
                        message=(
                            f"Unfilled template placeholder {placeholder!r} found in live "
                            "Reference_myself/ document."
                        ),
                    )
                )
                break
    return issues


def _check_skills_and_configs(repo_root: Path) -> list[LintIssue]:
    """AR009: Validate SKILL.md frontmatter + anti-catchall and EXTEND.md schema."""
    issues: list[LintIssue] = []
    for skill_md in sorted((repo_root / "templates" / "skills").rglob("SKILL.md")):
        rel = str(skill_md.relative_to(repo_root))
        text = skill_md.read_text(encoding="utf-8")
        try:
            fm, _ = parse_frontmatter(text)
        except ValueError as exc:
            issues.append(
                LintIssue(code="AR009", severity="error", path=rel, line=1, message=str(exc))
            )
            continue
        if fm is None:
            issues.append(
                LintIssue(
                    code="AR009",
                    severity="error",
                    path=rel,
                    line=1,
                    message="SKILL.md is missing YAML frontmatter.",
                )
            )
            continue
        for err in validate_against_schema(fm, "skill-frontmatter.schema.json"):
            issues.append(
                LintIssue(code="AR009", severity="error", path=rel, line=1, message=err)
            )
        desc = str(fm.get("description", ""))
        lower_desc = desc.lower()
        for phrase in _CATCHALL_SKILL_PHRASES:
            if phrase in lower_desc and "不作为" not in desc and "仅当" not in desc:
                issues.append(
                    LintIssue(
                        code="AR009",
                        severity="error",
                        path=rel,
                        line=3,
                        message=f"SKILL.md description contains catch-all phrase {phrase!r}.",
                    )
                )

    extend_path = repo_root / ".baoyu-skills" / "baoyu-xhs-images" / "EXTEND.md"
    if extend_path.is_file():
        rel_ext = str(extend_path.relative_to(repo_root))
        try:
            ext_fm, _ = parse_frontmatter(extend_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            issues.append(
                LintIssue(code="AR009", severity="error", path=rel_ext, line=1, message=str(exc))
            )
        else:
            if ext_fm is None:
                issues.append(
                    LintIssue(
                        code="AR009",
                        severity="error",
                        path=rel_ext,
                        line=1,
                        message="EXTEND.md is missing YAML frontmatter.",
                    )
                )
            else:
                for err in validate_against_schema(ext_fm, "baoyu-extend.schema.json"):
                    issues.append(
                        LintIssue(
                            code="AR009", severity="error", path=rel_ext, line=1, message=err
                        )
                    )
    return issues


def _check_installer_and_registry(repo_root: Path) -> list[LintIssue]:
    """AR010: POSIX sh -n syntax and ADAPTER_REGISTRY sync with install-example.sh & README."""
    issues: list[LintIssue] = []
    installer = repo_root / "install-example.sh"
    readme = repo_root / "README.md"
    if not installer.is_file():
        return [
            LintIssue(
                code="AR010",
                severity="error",
                path="install-example.sh",
                line=None,
                message="install-example.sh not found.",
            )
        ]

    proc = subprocess.run(
        ["sh", "-n", str(installer)],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        issues.append(
            LintIssue(
                code="AR010",
                severity="error",
                path="install-example.sh",
                line=None,
                message=f"POSIX sh -n failed: {(proc.stderr or proc.stdout).strip()}",
            )
        )

    sh_text = installer.read_text(encoding="utf-8")
    readme_text = readme.read_text(encoding="utf-8") if readme.is_file() else ""
    for spec in ADAPTER_REGISTRY:
        if spec.default_target_rel_home not in sh_text:
            issues.append(
                LintIssue(
                    code="AR010",
                    severity="error",
                    path="install-example.sh",
                    line=None,
                    message=(
                        f"Adapter {spec.agent_id!r} target {spec.default_target_rel_home!r} "
                        "missing from install-example.sh."
                    ),
                )
            )
        if spec.source_rel_path not in sh_text:
            issues.append(
                LintIssue(
                    code="AR010",
                    severity="error",
                    path="install-example.sh",
                    line=None,
                    message=(
                        f"Adapter {spec.agent_id!r} source {spec.source_rel_path!r} "
                        "missing from install-example.sh."
                    ),
                )
            )
        if readme_text and spec.display_name not in readme_text:
            issues.append(
                LintIssue(
                    code="AR010",
                    severity="error",
                    path="README.md",
                    line=None,
                    message=f"Adapter {spec.display_name!r} missing from README.md.",
                )
            )
    return issues


def lint_repo(repo_root: Path) -> list[LintIssue]:
    """Run all AR001-AR010 checks across the ~/.agent-rules repository."""
    root = repo_root.resolve()
    md_files = _iter_repo_markdown_files(root)
    issues: list[LintIssue] = []

    issues.extend(_check_broken_references(root, md_files))
    issues.extend(_check_transitive_duplication_and_adapters(root))
    issues.extend(_check_budgets(root))
    issues.extend(_check_cross_file_bullet_duplication(root))
    secret_scan_files = list(md_files)
    installer = root / "install-example.sh"
    if installer.is_file():
        secret_scan_files.append(installer)
    issues.extend(_check_secrets(root, secret_scan_files))

    for tpl_rel in (
        "templates/project/AGENTS.md",
        "templates/project/product-design/AGENTS.md",
    ):
        tpl_path = root / tpl_rel
        if tpl_path.is_file():
            issues.extend(check_project_agents_structure(tpl_path, root))

    ref_dir = root / "Reference_myself"
    if ref_dir.is_dir():
        issues.extend(check_reference_myself(ref_dir, root))

    issues.extend(_check_skills_and_configs(root))
    issues.extend(_check_installer_and_registry(root))
    return issues


def lint_project(project_dir: Path, repo_root: Path | None = None) -> list[LintIssue]:
    """Run project-level AGENTS.md, CLAUDE.md, link, secret, and Reference_myself checks."""
    proj = project_dir.resolve()
    rules_root = (
        repo_root.resolve()
        if repo_root is not None
        else Path(__file__).resolve().parent.parent.parent
    )
    issues: list[LintIssue] = []

    agents_md = proj / "AGENTS.md"
    claude_md = proj / "CLAUDE.md"
    check_files: list[Path] = []
    if agents_md.is_file():
        check_files.append(agents_md)
        issues.extend(check_project_agents_structure(agents_md, proj))
    else:
        issues.append(
            LintIssue(
                code="AR007",
                severity="error",
                path="AGENTS.md",
                line=None,
                message="Project is missing AGENTS.md entrypoint.",
            )
        )

    if claude_md.is_file():
        check_files.append(claude_md)
        text = claude_md.read_text(encoding="utf-8")
        lines = text.splitlines()
        if not lines or not lines[0].strip().startswith("@") or "AGENTS.md" not in lines[0]:
            issues.append(
                LintIssue(
                    code="AR003",
                    severity="error",
                    path="CLAUDE.md",
                    line=1,
                    message="Project CLAUDE.md must begin with @AGENTS.md.",
                )
            )
        if len(lines) > 12 or count_tokens(text) > 120:
            issues.append(
                LintIssue(
                    code="AR003",
                    severity="error",
                    path="CLAUDE.md",
                    line=None,
                    message="Project CLAUDE.md exceeds thin-adapter budget (<= 12L, <= 120t).",
                )
            )
        metrics = resolve_includes(claude_md, rules_root)
        for heading in metrics.duplicated_headings:
            issues.append(
                LintIssue(
                    code="AR002",
                    severity="error",
                    path="CLAUDE.md",
                    line=None,
                    message=f"Project CLAUDE.md duplicates heading '## {heading}' from AGENTS.md.",
                )
            )

    for path in check_files:
        rel = str(path.relative_to(proj))
        text = path.read_text(encoding="utf-8")
        for line_no, raw_target in extract_include_targets(text):
            target = resolve_include_target(raw_target, path, rules_root)
            if not target.exists():
                issues.append(
                    LintIssue(
                        code="AR001",
                        severity="error",
                        path=rel,
                        line=line_no,
                        message=f"Broken @-include target: {raw_target!r}",
                    )
                )
        for line_no, line in _strip_code_fences(text):
            for m in _GLOBAL_RULE_PATH_RE.finditer(line):
                sub_rel = m.group("rel").rstrip(".,;:)`")
                if not sub_rel or "..." in sub_rel or "<" in sub_rel:
                    continue
                if not (rules_root / sub_rel.rstrip("/")).exists():
                    issues.append(
                        LintIssue(
                            code="AR001",
                            severity="error",
                            path=rel,
                            line=line_no,
                            message=f"Broken ~/.agent-rules/ reference: {sub_rel!r}",
                        )
                    )

    issues.extend(_check_secrets(proj, check_files))
    ref_dir = proj / "Reference_myself"
    if ref_dir.is_dir():
        issues.extend(check_reference_myself(ref_dir, proj))
    return issues
