"""Tests for typed domain models and JSON Schema contracts."""

from __future__ import annotations

from pathlib import Path

import pytest

from agent_rules.models import (
    ADAPTER_REGISTRY,
    PROJECT_TYPE_MODULES,
    ProjectType,
    resolve_project_type,
)
from agent_rules.schemas import parse_frontmatter, validate_against_schema

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_resolve_project_type_synonyms() -> None:
    assert resolve_project_type(None) == ProjectType.PROGRAMMING
    assert resolve_project_type("编程") == ProjectType.PROGRAMMING
    assert resolve_project_type("产品经理") == ProjectType.PRODUCT_DESIGN
    assert resolve_project_type("小红书") == ProjectType.CONTENT_CREATOR
    assert resolve_project_type("公众号文章") == ProjectType.CONTENT_CREATOR
    for pt in ProjectType:
        assert PROJECT_TYPE_MODULES[pt].startswith("~/.agent-rules/rules/project-types/")
    with pytest.raises(ValueError, match="Unsupported project type"):
        resolve_project_type("unknown-domain-xyz")


def test_adapter_registry_covers_six_agents() -> None:
    ids = {a.agent_id for a in ADAPTER_REGISTRY}
    assert ids == {
        "claude-code",
        "codex",
        "kimi-code",
        "mimocode",
        "opencode",
        "antigravity",
    }
    for spec in ADAPTER_REGISTRY:
        assert (REPO_ROOT / spec.source_rel_path).is_file()


def test_baoyu_extend_schema_valid_and_invalid() -> None:
    extend_md = REPO_ROOT / ".baoyu-skills" / "baoyu-xhs-images" / "EXTEND.md"
    fm, _ = parse_frontmatter(extend_md.read_text(encoding="utf-8"))
    assert fm is not None
    assert validate_against_schema(fm, "baoyu-extend.schema.json") == []

    bad = dict(fm)
    bad["watermark"] = {
        "enabled": True,
        "content": "demo",
        "position": "invalid-corner",
        "opacity": 1.8,
    }
    errors = validate_against_schema(bad, "baoyu-extend.schema.json")
    assert len(errors) == 2


def test_skill_frontmatter_schema_validation() -> None:
    valid = {
        "name": "agent-rules-drift-check",
        "description": "当代码或配置变更可能导致项目规则漂移时调用。",
    }
    assert validate_against_schema(valid, "skill-frontmatter.schema.json") == []

    invalid = {"name": "Bad_Name", "description": "short"}
    errors = validate_against_schema(invalid, "skill-frontmatter.schema.json")
    assert len(errors) == 2
