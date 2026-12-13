"""Deterministic project detector and scaffolder replacing rules/project-init.md prose."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import cast

from agent_rules.linter import lint_project
from agent_rules.models import (
    PROJECT_TYPE_MODULES,
    DetectedProjectFacts,
    ProjectCommands,
    ProjectType,
    ScaffoldResult,
    resolve_project_type,
)
from agent_rules.schemas import validate_against_schema


def _detect_orca_managed(target_dir: Path) -> bool:
    if (target_dir / ".orca").exists() or (target_dir / ".orca.json").exists():
        return True
    git_entry = target_dir / ".git"
    if git_entry.is_file():
        content = git_entry.read_text(encoding="utf-8", errors="replace").lower()
        if "orca" in content:
            return True
    if "orca" in str(target_dir.resolve()).lower() and (
        git_entry.exists() or (target_dir / ".git").exists()
    ):
        return True
    return False


def _detect_commands_and_stack(target_dir: Path) -> tuple[list[str], ProjectCommands]:
    stack: list[str] = []
    install_cmd: str | None = None
    test_cmd: str | None = None
    lint_cmd: str | None = None
    build_cmd: str | None = None
    dev_cmd: str | None = None

    pkg_json = target_dir / "package.json"
    if pkg_json.is_file():
        stack.append("Node.js")
        pm = "npm"
        if (target_dir / "pnpm-lock.yaml").is_file():
            pm = "pnpm"
        elif (target_dir / "yarn.lock").is_file():
            pm = "yarn"
        elif (target_dir / "bun.lockb").is_file() or (target_dir / "bun.lock").is_file():
            pm = "bun"
        install_cmd = f"{pm} install"
        try:
            raw_pkg: object = json.loads(pkg_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raw_pkg = {}
        if isinstance(raw_pkg, dict):
            scripts_obj = raw_pkg.get("scripts")
            if isinstance(scripts_obj, dict):
                scripts = cast(dict[str, object], scripts_obj)
                if "test" in scripts:
                    test_cmd = f"{pm} test" if pm == "npm" else f"{pm} test"
                if "lint" in scripts:
                    lint_cmd = f"{pm} run lint"
                if "build" in scripts:
                    build_cmd = f"{pm} run build"
                if "dev" in scripts:
                    dev_cmd = f"{pm} run dev"

    pyproject = target_dir / "pyproject.toml"
    if pyproject.is_file():
        stack.append("Python")
        install_cmd = install_cmd or "pip install -e ."
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError:
            data = {}
        tool_sec = data.get("tool")
        if isinstance(tool_sec, dict):
            if "pytest" in tool_sec:
                test_cmd = test_cmd or "pytest"
            if "mypy" in tool_sec:
                lint_cmd = lint_cmd or "mypy src"
            if "ruff" in tool_sec:
                lint_cmd = "ruff check ." if lint_cmd is None else f"{lint_cmd} && ruff check ."
        if test_cmd is None and (target_dir / "tests").is_dir():
            test_cmd = "pytest"

    if (target_dir / "Cargo.toml").is_file():
        stack.append("Rust")
        test_cmd = test_cmd or "cargo test"
        build_cmd = build_cmd or "cargo build"
        lint_cmd = lint_cmd or "cargo clippy"

    if (target_dir / "go.mod").is_file():
        stack.append("Go")
        test_cmd = test_cmd or "go test ./..."
        build_cmd = build_cmd or "go build ./..."

    makefile = target_dir / "Makefile"
    if makefile.is_file():
        mk_text = makefile.read_text(encoding="utf-8", errors="replace")
        targets = set(re.findall(r"^([a-zA-Z0-9_-]+)\s*:", mk_text, re.MULTILINE))
        if test_cmd is None and "test" in targets:
            test_cmd = "make test"
        if lint_cmd is None and "lint" in targets:
            lint_cmd = "make lint"
        if build_cmd is None and "build" in targets:
            build_cmd = "make build"

    return (
        stack,
        ProjectCommands(
            install=install_cmd,
            test=test_cmd,
            lint=lint_cmd,
            build=build_cmd,
            dev=dev_cmd,
        ),
    )


def _infer_project_type(
    target_dir: Path,
    stack: list[str],
    override: str | None,
) -> ProjectType:
    if override:
        return resolve_project_type(override)
    if stack:
        return ProjectType.PROGRAMMING
    product_markers = ("prd", "prototype", "flowcharts")
    if any((target_dir / d).is_dir() for d in product_markers):
        return ProjectType.PRODUCT_DESIGN
    content_markers = ("articles", "posts", "xiaohongshu", "公众号", "小红书", "选题")
    if any((target_dir / d).exists() for d in content_markers):
        return ProjectType.CONTENT_CREATOR
    return ProjectType.PROGRAMMING


def detect_project(
    target_dir: Path,
    project_type_override: str | None = None,
    create_claude: bool = True,
) -> DetectedProjectFacts:
    """Deterministically infer project metadata, type, commands, and missing entry files."""
    resolved = target_dir.resolve()
    stack, commands = _detect_commands_and_stack(resolved)
    project_type = _infer_project_type(resolved, stack, project_type_override)
    orca_managed = _detect_orca_managed(resolved)

    existing_docs: list[str] = []
    for candidate in ("README.md", "AGENTS.md", "CLAUDE.md", "Reference_myself/00. README.md"):
        if (resolved / candidate).is_file():
            existing_docs.append(candidate)

    protected_areas: list[str] = [
        ".env* / 密钥 / 私有证书（禁止提交）",
        "Reference_myself/（本地私有资料，默认不提交）",
    ]
    if project_type == ProjectType.PRODUCT_DESIGN:
        protected_areas.append("客户隐私 / 商业机密 / 对外承诺交付范围（需确认）")
    elif project_type == ProjectType.CONTENT_CREATOR:
        protected_areas.append("医疗/法律/金融建议与未授权素材（需核验/授权）")

    files_to_create: list[str] = []
    if not (resolved / "AGENTS.md").exists():
        files_to_create.append("AGENTS.md")
    if create_claude and not (resolved / "CLAUDE.md").exists():
        files_to_create.append("CLAUDE.md")
    if not (resolved / "Reference_myself" / "00. README.md").exists():
        files_to_create.append("Reference_myself/00. README.md")

    facts = DetectedProjectFacts(
        project_name=resolved.name,
        project_type=project_type,
        rule_module=PROJECT_TYPE_MODULES[project_type],
        orca_managed=orca_managed,
        stack=tuple(stack),
        commands=commands,
        existing_docs=tuple(existing_docs),
        protected_areas=tuple(protected_areas),
        files_to_create=tuple(files_to_create),
    )
    schema_errors = validate_against_schema(facts.to_dict(), "project-init.schema.json")
    if schema_errors:
        raise ValueError(f"Generated project facts violated schema: {schema_errors}")
    return facts


def _render_project_agents(facts: DetectedProjectFacts) -> str:
    cmd_lines: list[str] = []
    if facts.commands.install:
        cmd_lines.append(f"- 安装：`{facts.commands.install}`")
    if facts.commands.test:
        cmd_lines.append(f"- 测试：`{facts.commands.test}`")
    if facts.commands.lint:
        cmd_lines.append(f"- Lint / 类型检查：`{facts.commands.lint}`")
    if facts.commands.build:
        cmd_lines.append(f"- 构建：`{facts.commands.build}`")
    if facts.commands.dev:
        cmd_lines.append(f"- 本地启动：`{facts.commands.dev}`")
    if not cmd_lines:
        cmd_lines.append("- 项目验证命令：待补充（初始化后至少运行 `~/.agent-rules/bin/agent-rules lint --project .`）。")

    extra_block = ""
    if facts.project_type == ProjectType.PRODUCT_DESIGN:
        extra_block = (
            "\n## Required Skill\n\n"
            "- 产品规划与产物生成必须使用 `pm-workflow` skill，不在本文件复制流程。\n"
            "- 正式产物目录：`prd/`、`prototype/`、`flowcharts/`、`annex/`（待补充实际路径）。\n"
        )

    protected_md = "\n".join(f"- {item}" for item in facts.protected_areas)
    commands_md = "\n".join(cmd_lines)
    stack_label = ", ".join(facts.stack) if facts.stack else "待补充"

    return (
        f"# {facts.project_name} Agent Instructions\n\n"
        "## Project Type\n\n"
        f"- 项目类型：{facts.project_type.value}\n"
        f"- 规则模块：`{facts.rule_module}`\n"
        f"- 技术栈 / 形态：{stack_label}\n"
        f"{extra_block}\n"
        "## Project Knowledge\n\n"
        "- 先读 `Reference_myself/00. README.md` 定位与当前任务相关的文档，不一次性通读全部资料。\n"
        "- 项目背景、PRD、架构、接口与数据库事实统一沉淀在 `Reference_myself/`，不在本文件重复维护。\n\n"
        "## Protected Areas\n\n"
        f"{protected_md}\n"
        "- 禁止自动修改路径：待补充\n\n"
        "## Verification Matrix\n\n"
        f"{commands_md}\n"
        "- 机械结构检查：`~/.agent-rules/bin/agent-rules lint --project .`\n\n"
        "## Known Gotchas\n\n"
        "- 待补充：记录 AI 易误判路径、历史兼容逻辑或项目特例。\n"
    )


def _render_reference_readme(facts: DetectedProjectFacts) -> str:
    return (
        f"# {facts.project_name} Reference Index\n\n"
        "> 仅记录文档清单与阅读路径，不承载长篇事实；同编号旧版归档至 `history_backup/`。\n\n"
        "## 文档清单\n\n"
        "| 文件 | 用途 | 状态 |\n"
        "|---|---|---|\n"
        "| `00. README.md` | 文档清单与阅读路径 | 当前 |\n"
        "| `99. [auto]项目自述-*.md` | 项目快速接手摘要 | 待补充 |\n\n"
        "## 项目元信息\n\n"
        f"- 项目类型：{facts.project_type.value}\n"
        f"- Orca 托管：{'是（需通过 orca-worktree-private-data 接入验证）' if facts.orca_managed else '否'}\n"
    )


def scaffold_project(
    target_dir: Path,
    repo_root: Path,
    project_type: str | None = None,
    create_claude: bool = True,
    dry_run: bool = False,
) -> ScaffoldResult:
    """Scaffold missing project agent entry files and run project lint verification."""
    resolved = target_dir.resolve()
    facts = detect_project(
        resolved,
        project_type_override=project_type,
        create_claude=create_claude,
    )

    created: list[str] = []
    skipped: list[str] = []

    agents_path = resolved / "AGENTS.md"
    if agents_path.exists():
        skipped.append("AGENTS.md")
    else:
        created.append("AGENTS.md")
        if not dry_run:
            agents_path.write_text(_render_project_agents(facts), encoding="utf-8")

    if create_claude:
        claude_path = resolved / "CLAUDE.md"
        if claude_path.exists():
            skipped.append("CLAUDE.md")
        else:
            created.append("CLAUDE.md")
            if not dry_run:
                tpl_claude = repo_root / "templates" / "project" / "CLAUDE.md"
                if tpl_claude.is_file():
                    claude_text = tpl_claude.read_text(encoding="utf-8")
                else:
                    claude_text = "@AGENTS.md\n\n## Claude Code Adapter\n\n- 仅放 Claude Code 专属补充。\n"
                claude_path.write_text(claude_text, encoding="utf-8")

    ref_readme = resolved / "Reference_myself" / "00. README.md"
    if ref_readme.exists():
        skipped.append("Reference_myself/00. README.md")
    else:
        created.append("Reference_myself/00. README.md")
        if not dry_run:
            (resolved / "Reference_myself" / "history_backup").mkdir(
                parents=True, exist_ok=True
            )
            ref_readme.write_text(_render_reference_readme(facts), encoding="utf-8")

    issues = () if dry_run else tuple(lint_project(resolved, repo_root=repo_root))
    return ScaffoldResult(
        facts=facts,
        dry_run=dry_run,
        created_files=tuple(created),
        skipped_files=tuple(skipped),
        lint_issues=issues,
    )
