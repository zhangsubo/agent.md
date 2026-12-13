"""Token accounting and transitive @-include expansion."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import tiktoken

from agent_rules.models import ExpandedPromptMetrics, FileMetrics

_INCLUDE_LINE_RE = re.compile(
    r"^\s*@(?:(?:\[[^\]]*\]\((?P<md_target>[^)]+)\))|(?P<bare_target>\S+))\s*$"
)
_SENTINEL_RE = re.compile(r"<!--\s*>>>\s*(?P<name>.+?)\s*>>>\s*-->")
_H2_RE = re.compile(r"^##\s+(?P<heading>.+?)\s*$", re.MULTILINE)


@lru_cache(maxsize=1)
def _encoding() -> tiktoken.Encoding:
    return tiktoken.get_encoding("o200k_base")


def count_tokens(text: str) -> int:
    """Count o200k_base tokens deterministically."""
    if not text:
        return 0
    return len(_encoding().encode(text))


def measure_text(rel_path: str, text: str) -> FileMetrics:
    """Measure UTF-8 bytes, lines, characters, and o200k_base tokens."""
    raw = text.encode("utf-8")
    lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    return FileMetrics(
        path=rel_path,
        bytes=len(raw),
        lines=lines,
        chars=len(text),
        tokens=count_tokens(text),
    )


def measure_file(path: Path, base_dir: Path | None = None) -> FileMetrics:
    """Measure a file on disk."""
    text = path.read_text(encoding="utf-8", errors="replace")
    rel = str(path.relative_to(base_dir)) if base_dir is not None else str(path)
    return measure_text(rel, text)


def resolve_include_target(target: str, current_file: Path, repo_root: Path) -> Path:
    """Resolve an @-include target, mapping ~/.agent-rules/ to repo_root."""
    cleaned = target.strip()
    if cleaned.startswith("~/.agent-rules/"):
        return (repo_root / cleaned.removeprefix("~/.agent-rules/")).resolve()
    if cleaned.startswith("{{AGENT_RULES_DIR}}/"):
        return (repo_root / cleaned.removeprefix("{{AGENT_RULES_DIR}}/")).resolve()
    if cleaned.startswith("~/"):
        return Path(cleaned).expanduser().resolve()
    candidate = Path(cleaned)
    if candidate.is_absolute():
        return candidate.resolve()
    return (current_file.parent / candidate).resolve()


def extract_include_targets(text: str) -> list[tuple[int, str]]:
    """Extract (1-based line number, target path) for @-include directives."""
    results: list[tuple[int, str]] = []
    in_fence = False
    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _INCLUDE_LINE_RE.match(line)
        if m:
            target = m.group("md_target") or m.group("bare_target")
            if target:
                results.append((idx, target))
    return results


def expand_prompt_text(
    entry_path: Path,
    repo_root: Path,
    _visited: set[Path] | None = None,
) -> tuple[str, list[Path]]:
    """Expand an entry file by recursively inlining @-include directives."""
    resolved = entry_path.resolve()
    visited = set() if _visited is None else set(_visited)
    if resolved in visited or not resolved.is_file():
        return ("", [])
    visited.add(resolved)

    text = resolved.read_text(encoding="utf-8")
    included: list[Path] = []
    expanded_lines: list[str] = []
    in_fence = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            expanded_lines.append(line)
            continue
        if not in_fence:
            m = _INCLUDE_LINE_RE.match(line)
            if m:
                raw_target = m.group("md_target") or m.group("bare_target")
                if raw_target:
                    target_path = resolve_include_target(raw_target, resolved, repo_root)
                    if target_path.is_file() and target_path not in visited:
                        included.append(target_path)
                        sub_text, sub_inc = expand_prompt_text(
                            target_path, repo_root, visited
                        )
                        included.extend(sub_inc)
                        expanded_lines.append(sub_text)
                        continue
        expanded_lines.append(line)
    return ("\n".join(expanded_lines) + "\n", included)


def resolve_includes(entry_path: Path, repo_root: Path) -> ExpandedPromptMetrics:
    """Compute transitive prompt token load and detect duplicated blocks."""
    raw_text = entry_path.read_text(encoding="utf-8")
    expanded_text, included_paths = expand_prompt_text(entry_path, repo_root)

    sentinel_counts: dict[str, int] = {}
    for m in _SENTINEL_RE.finditer(expanded_text):
        name = m.group("name").strip()
        sentinel_counts[name] = sentinel_counts.get(name, 0) + 1

    heading_counts: dict[str, int] = {}
    for m in _H2_RE.finditer(expanded_text):
        heading = m.group("heading").strip()
        heading_counts[heading] = heading_counts.get(heading, 0) + 1

    dup_sentinels = tuple(sorted(k for k, v in sentinel_counts.items() if v > 1))
    dup_headings = tuple(sorted(k for k, v in heading_counts.items() if v > 1))

    rel_entry = (
        str(entry_path.resolve().relative_to(repo_root.resolve()))
        if entry_path.resolve().is_relative_to(repo_root.resolve())
        else str(entry_path)
    )
    rel_included = tuple(
        str(p.relative_to(repo_root.resolve()))
        if p.is_relative_to(repo_root.resolve())
        else str(p)
        for p in included_paths
    )
    return ExpandedPromptMetrics(
        entry_path=rel_entry,
        included_paths=rel_included,
        raw_tokens=count_tokens(raw_text),
        expanded_tokens=count_tokens(expanded_text),
        duplicated_sentinels=dup_sentinels,
        duplicated_headings=dup_headings,
    )
