"""Typed domain models, registries, and budgets for multi-agent rules."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Literal, Mapping

LintSeverity = Literal["error", "warning"]
InstallMode = Literal["symlink", "template"]
DriftSeverity = Literal["P1", "P2", "P3"]
DriftConclusion = Literal[
    "No change needed",
    "Needs writeback",
    "Needs user decision",
]


class ProjectType(str, Enum):
    """Canonical user-facing project types."""

    PROGRAMMING = "软件开发"
    PRODUCT_DESIGN = "产品设计"
    CONTENT_CREATOR = "自媒体工作"


PROJECT_TYPE_MODULES: Mapping[ProjectType, str] = {
    ProjectType.PROGRAMMING: "~/.agent-rules/rules/project-types/programming.md",
    ProjectType.PRODUCT_DESIGN: "~/.agent-rules/rules/project-types/product-manager.md",
    ProjectType.CONTENT_CREATOR: "~/.agent-rules/rules/project-types/content-creator.md",
}

PROJECT_TYPE_SYNONYMS: Mapping[str, ProjectType] = {
    "软件开发": ProjectType.PROGRAMMING,
    "编程": ProjectType.PROGRAMMING,
    "代码项目": ProjectType.PROGRAMMING,
    "代码开发": ProjectType.PROGRAMMING,
    "开发": ProjectType.PROGRAMMING,
    "programming": ProjectType.PROGRAMMING,
    "software": ProjectType.PROGRAMMING,
    "code": ProjectType.PROGRAMMING,
    "产品设计": ProjectType.PRODUCT_DESIGN,
    "产品经理": ProjectType.PRODUCT_DESIGN,
    "产品": ProjectType.PRODUCT_DESIGN,
    "prd": ProjectType.PRODUCT_DESIGN,
    "product": ProjectType.PRODUCT_DESIGN,
    "product-design": ProjectType.PRODUCT_DESIGN,
    "product-manager": ProjectType.PRODUCT_DESIGN,
    "自媒体工作": ProjectType.CONTENT_CREATOR,
    "自媒体": ProjectType.CONTENT_CREATOR,
    "公众号": ProjectType.CONTENT_CREATOR,
    "小红书": ProjectType.CONTENT_CREATOR,
    "内容创作": ProjectType.CONTENT_CREATOR,
    "content": ProjectType.CONTENT_CREATOR,
    "content-creator": ProjectType.CONTENT_CREATOR,
}


def resolve_project_type(raw: str | None) -> ProjectType:
    """Resolve canonical project type or common synonym; defaults to PROGRAMMING."""
    if raw is None or not raw.strip():
        return ProjectType.PROGRAMMING
    key = raw.strip().lower()
    if key in PROJECT_TYPE_SYNONYMS:
        return PROJECT_TYPE_SYNONYMS[key]
    for candidate, ptype in PROJECT_TYPE_SYNONYMS.items():
        if candidate in key:
            return ptype
    raise ValueError(
        f"Unsupported project type: {raw!r}. "
        f"Expected one of {[t.value for t in ProjectType]} or a known synonym."
    )


class RuleTier(str, Enum):
    """Context-loading tier of an agent-facing document."""

    ALWAYS = "always"
    ADAPTER = "adapter"
    ON_DEMAND = "on_demand"
    TEMPLATE = "template"
    SKILL = "skill"


@dataclass(frozen=True)
class RuleBudgetSpec:
    """Hard token and line budgets for a tracked rule, adapter, template, or skill."""

    rel_path: str
    tier: RuleTier
    max_tokens: int
    max_lines: int
    required_headings: tuple[str, ...] = ()


REPO_RULE_BUDGETS: tuple[RuleBudgetSpec, ...] = (
    RuleBudgetSpec("AGENTS.md", RuleTier.ALWAYS, max_tokens=900, max_lines=52),
    RuleBudgetSpec("CLAUDE.md", RuleTier.ADAPTER, max_tokens=120, max_lines=12),
    RuleBudgetSpec(
        "rules/adapters/antigravity.md",
        RuleTier.ADAPTER,
        max_tokens=240,
        max_lines=14,
    ),
    RuleBudgetSpec("rules/core.md", RuleTier.ON_DEMAND, max_tokens=360, max_lines=32),
    RuleBudgetSpec(
        "rules/git-safety.md", RuleTier.ON_DEMAND, max_tokens=360, max_lines=32
    ),
    RuleBudgetSpec(
        "rules/code-intelligence.md", RuleTier.ON_DEMAND, max_tokens=360, max_lines=32
    ),
    RuleBudgetSpec(
        "rules/project-init.md", RuleTier.ON_DEMAND, max_tokens=360, max_lines=32
    ),
    RuleBudgetSpec(
        "rules/project-docs.md", RuleTier.ON_DEMAND, max_tokens=360, max_lines=32
    ),
    RuleBudgetSpec(
        "rules/project-types/programming.md",
        RuleTier.ON_DEMAND,
        max_tokens=360,
        max_lines=32,
    ),
    RuleBudgetSpec(
        "rules/project-types/product-manager.md",
        RuleTier.ON_DEMAND,
        max_tokens=360,
        max_lines=32,
    ),
    RuleBudgetSpec(
        "rules/project-types/content-creator.md",
        RuleTier.ON_DEMAND,
        max_tokens=360,
        max_lines=32,
    ),
    RuleBudgetSpec(
        "templates/adapters/CLAUDE.md", RuleTier.TEMPLATE, max_tokens=120, max_lines=12
    ),
    RuleBudgetSpec(
        "templates/project/CLAUDE.md", RuleTier.TEMPLATE, max_tokens=120, max_lines=12
    ),
    RuleBudgetSpec(
        "templates/project/AGENTS.md",
        RuleTier.TEMPLATE,
        max_tokens=700,
        max_lines=65,
        required_headings=(
            "Project Type",
            "Project Knowledge",
            "Protected Areas",
            "Verification Matrix",
        ),
    ),
    RuleBudgetSpec(
        "templates/project/product-design/AGENTS.md",
        RuleTier.TEMPLATE,
        max_tokens=700,
        max_lines=65,
        required_headings=(
            "Project Type",
            "Project Knowledge",
            "Protected Areas",
            "Verification Matrix",
        ),
    ),
    RuleBudgetSpec(
        "templates/skills/example-skill/SKILL.md",
        RuleTier.SKILL,
        max_tokens=360,
        max_lines=30,
    ),
    RuleBudgetSpec(
        "templates/skills/agent-rules-drift-check/SKILL.md",
        RuleTier.SKILL,
        max_tokens=360,
        max_lines=30,
    ),
)

MAX_TRANSITIVE_ADAPTER_TOKENS = 1100

REQUIRED_PROJECT_AGENTS_HEADINGS: tuple[str, ...] = (
    "Project Type",
    "Project Knowledge",
    "Protected Areas",
    "Verification Matrix",
)


@dataclass(frozen=True)
class AgentAdapterSpec:
    """Typed registry entry for a supported agent CLI."""

    agent_id: str
    display_name: str
    install_mode: InstallMode
    source_rel_path: str
    default_target_rel_home: str


ADAPTER_REGISTRY: tuple[AgentAdapterSpec, ...] = (
    AgentAdapterSpec(
        agent_id="claude-code",
        display_name="Claude Code",
        install_mode="template",
        source_rel_path="templates/adapters/CLAUDE.md",
        default_target_rel_home=".claude/CLAUDE.md",
    ),
    AgentAdapterSpec(
        agent_id="codex",
        display_name="Codex",
        install_mode="symlink",
        source_rel_path="AGENTS.md",
        default_target_rel_home=".codex/AGENTS.md",
    ),
    AgentAdapterSpec(
        agent_id="kimi-code",
        display_name="Kimi Code",
        install_mode="symlink",
        source_rel_path="AGENTS.md",
        default_target_rel_home=".kimi/AGENTS.md",
    ),
    AgentAdapterSpec(
        agent_id="mimocode",
        display_name="Mimo Code",
        install_mode="symlink",
        source_rel_path="AGENTS.md",
        default_target_rel_home=".config/mimocode/AGENTS.md",
    ),
    AgentAdapterSpec(
        agent_id="opencode",
        display_name="opencode",
        install_mode="symlink",
        source_rel_path="AGENTS.md",
        default_target_rel_home=".config/opencode/AGENTS.md",
    ),
    AgentAdapterSpec(
        agent_id="antigravity",
        display_name="Antigravity",
        install_mode="symlink",
        source_rel_path="rules/adapters/antigravity.md",
        default_target_rel_home=".gemini/AGENTS.md",
    ),
)


@dataclass(frozen=True)
class FileMetrics:
    """Exact size and token measurements for a single file."""

    path: str
    bytes: int
    lines: int
    chars: int
    tokens: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ExpandedPromptMetrics:
    """Transitive expansion of an entry/adapter file following @-includes."""

    entry_path: str
    included_paths: tuple[str, ...]
    raw_tokens: int
    expanded_tokens: int
    duplicated_sentinels: tuple[str, ...]
    duplicated_headings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "entry_path": self.entry_path,
            "included_paths": list(self.included_paths),
            "raw_tokens": self.raw_tokens,
            "expanded_tokens": self.expanded_tokens,
            "duplicated_sentinels": list(self.duplicated_sentinels),
            "duplicated_headings": list(self.duplicated_headings),
        }


@dataclass(frozen=True)
class LintIssue:
    """Deterministic lint diagnostic."""

    code: str
    severity: LintSeverity
    path: str
    line: int | None
    message: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class VersionedDocName:
    """Parsed Reference_myself versioned document filename."""

    doc_number: str
    auto_tag: bool
    title: str
    date_yyyymmdd: str | None
    version: tuple[int, ...] | None
    filename: str

    @property
    def sort_key(self) -> tuple[str, tuple[int, ...], str]:
        return (self.date_yyyymmdd or "", self.version or (0,), self.filename)


@dataclass(frozen=True)
class ArchiveMove:
    """Planned or applied archive move into Reference_myself/history_backup/."""

    doc_number: str
    source: str
    destination: str
    kept_latest: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class ProjectCommands:
    """Detected project commands (None means 待补充)."""

    install: str | None = None
    test: str | None = None
    lint: str | None = None
    build: str | None = None
    dev: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "install": self.install,
            "test": self.test,
            "lint": self.lint,
            "build": self.build,
            "dev": self.dev,
        }


@dataclass(frozen=True)
class DetectedProjectFacts:
    """Facts deterministically inferred from a project directory."""

    project_name: str
    project_type: ProjectType
    rule_module: str
    orca_managed: bool
    stack: tuple[str, ...]
    commands: ProjectCommands
    existing_docs: tuple[str, ...]
    protected_areas: tuple[str, ...]
    files_to_create: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "project_name": self.project_name,
            "project_type": self.project_type.value,
            "rule_module": self.rule_module,
            "orca_managed": self.orca_managed,
            "stack": list(self.stack),
            "commands": self.commands.to_dict(),
            "existing_docs": list(self.existing_docs),
            "protected_areas": list(self.protected_areas),
            "files_to_create": list(self.files_to_create),
        }


@dataclass(frozen=True)
class ScaffoldResult:
    """Outcome of running agent-rules init on a directory."""

    facts: DetectedProjectFacts
    dry_run: bool
    created_files: tuple[str, ...]
    skipped_files: tuple[str, ...]
    lint_issues: tuple[LintIssue, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "facts": self.facts.to_dict(),
            "dry_run": self.dry_run,
            "created_files": list(self.created_files),
            "skipped_files": list(self.skipped_files),
            "lint_issues": [i.to_dict() for i in self.lint_issues],
        }


@dataclass(frozen=True)
class DriftFinding:
    """Single structured finding in a drift review report."""

    severity: DriftSeverity
    title: str
    evidence: str
    stale_files: str
    suggested_action: str
    needs_user_confirmation: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class DriftReport:
    """Typed representation of an agent-rules-drift-check Markdown report."""

    title: str
    date: str
    scope: str
    change_type: str
    overall_conclusion: DriftConclusion
    findings: tuple[DriftFinding, ...]
    no_change_needed: tuple[str, ...]
    writeback_plan: tuple[str, ...]
    residual_risk: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "title": self.title,
            "date": self.date,
            "scope": self.scope,
            "change_type": self.change_type,
            "overall_conclusion": self.overall_conclusion,
            "findings": [f.to_dict() for f in self.findings],
            "no_change_needed": list(self.no_change_needed),
            "writeback_plan": list(self.writeback_plan),
            "residual_risk": list(self.residual_risk),
        }


@dataclass(frozen=True)
class DriftTriggerDecision:
    """Deterministic classification of whether a diff warrants drift review."""

    should_review: bool
    reasons: tuple[str, ...]
    changed_files: tuple[str, ...]
    high_signal_files: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "should_review": self.should_review,
            "reasons": list(self.reasons),
            "changed_files": list(self.changed_files),
            "high_signal_files": list(self.high_signal_files),
        }


@dataclass(frozen=True)
class DriftPreflightResult:
    """Combined mechanical drift-check evidence before optional semantic review."""

    project_dir: str
    trigger: DriftTriggerDecision | None
    mechanical_issues: tuple[LintIssue, ...]
    missing_referenced_commands: tuple[str, ...]
    unarchived_docs: tuple[ArchiveMove, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "project_dir": self.project_dir,
            "trigger": self.trigger.to_dict() if self.trigger else None,
            "mechanical_issues": [i.to_dict() for i in self.mechanical_issues],
            "missing_referenced_commands": list(self.missing_referenced_commands),
            "unarchived_docs": [m.to_dict() for m in self.unarchived_docs],
        }


@dataclass(frozen=True)
class DeskSideFinding:
    """Single DeskSide scan alert extracted for whitelist preflight."""

    file_path: str
    fingerprints: tuple[str, ...]
    raw_summary: str

    def to_dict(self) -> dict[str, object]:
        return {
            "file_path": self.file_path,
            "fingerprints": list(self.fingerprints),
            "raw_summary": self.raw_summary,
        }


@dataclass(frozen=True)
class GitPreflightReport:
    """Pre-commit safety report covering forbidden paths, .gitignore, and DeskSide."""

    repo_dir: str
    branch: str
    dirty_files: tuple[str, ...]
    forbidden_paths: tuple[str, ...]
    reference_myself_gitignored: bool
    deskside_available: bool
    deskside_findings: tuple[DeskSideFinding, ...] = field(default_factory=tuple)

    @property
    def ok(self) -> bool:
        return (
            not self.forbidden_paths
            and self.reference_myself_gitignored
            and not self.deskside_findings
        )

    def to_dict(self) -> dict[str, object]:
        return {
            "repo_dir": self.repo_dir,
            "branch": self.branch,
            "ok": self.ok,
            "dirty_files": list(self.dirty_files),
            "forbidden_paths": list(self.forbidden_paths),
            "reference_myself_gitignored": self.reference_myself_gitignored,
            "deskside_available": self.deskside_available,
            "deskside_findings": [f.to_dict() for f in self.deskside_findings],
        }
