"""Typed YAML frontmatter parsing and JSON Schema validation."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import cast

import jsonschema
import yaml

SCHEMAS_DIR = Path(__file__).resolve().parent.parent.parent / "schemas"


@lru_cache(maxsize=16)
def load_schema(schema_name: str) -> dict[str, object]:
    """Load a JSON Schema file from schemas/."""
    schema_path = SCHEMAS_DIR / schema_name
    raw = json.loads(schema_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Schema {schema_name} must be a JSON object")
    return cast(dict[str, object], raw)


def validate_against_schema(instance: object, schema_name: str) -> list[str]:
    """Validate an object against a named JSON Schema; returns sorted error strings."""
    schema = load_schema(schema_name)
    validator_cls = jsonschema.validators.validator_for(schema)
    validator_cls.check_schema(schema)
    validator = validator_cls(schema)
    errors: list[str] = []
    for err in sorted(validator.iter_errors(instance), key=lambda e: list(e.path)):
        path = ".".join(str(p) for p in err.path) or "<root>"
        errors.append(f"{path}: {err.message}")
    return errors


def parse_frontmatter(markdown_text: str) -> tuple[dict[str, object] | None, str]:
    """Parse leading YAML frontmatter delimited by --- lines.

    Returns (None, markdown_text) if no frontmatter block is present.
    Raises ValueError if frontmatter is malformed or not a mapping.
    """
    lines = markdown_text.splitlines()
    if not lines or lines[0].strip() != "---":
        return (None, markdown_text)

    end_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("Unterminated YAML frontmatter block (missing closing '---')")

    yaml_text = "\n".join(lines[1:end_idx])
    loaded: object = yaml.safe_load(yaml_text)
    if loaded is None:
        return ({}, "\n".join(lines[end_idx + 1 :]))
    if not isinstance(loaded, dict):
        raise ValueError("YAML frontmatter root must be a mapping")
    body = "\n".join(lines[end_idx + 1 :])
    return (cast(dict[str, object], loaded), body)
