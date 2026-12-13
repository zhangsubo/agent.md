"""Deterministic Reference_myself/ versioned-document archiving."""

from __future__ import annotations

import re
import shutil
from collections import defaultdict
from pathlib import Path

from agent_rules.models import ArchiveMove, VersionedDocName

_DOC_NAME_RE = re.compile(
    r"^(?P<num>\d{2})\.\s*(?P<auto>\[auto\])?\s*(?P<title>.+?)"
    r"(?:-(?P<date>\d{8}))?(?:-v(?P<ver>\d+(?:\.\d+)*))?\.md$",
    re.IGNORECASE,
)


def parse_versioned_doc(filename: str) -> VersionedDocName | None:
    """Parse a Reference_myself numbered filename like '02. 设计-20261201-v1.2.md'."""
    m = _DOC_NAME_RE.match(filename)
    if not m:
        return None
    ver_str = m.group("ver")
    ver_tuple: tuple[int, ...] | None = None
    if ver_str:
        ver_tuple = tuple(int(part) for part in ver_str.split("."))
    return VersionedDocName(
        doc_number=m.group("num"),
        auto_tag=bool(m.group("auto")),
        title=m.group("title").strip(),
        date_yyyymmdd=m.group("date"),
        version=ver_tuple,
        filename=filename,
    )


def plan_version_archive(reference_dir: Path) -> list[ArchiveMove]:
    """Identify superseded numbered docs in Reference_myself/ root to archive."""
    if not reference_dir.is_dir():
        return []

    by_number: dict[str, list[VersionedDocName]] = defaultdict(list)
    for entry in sorted(reference_dir.iterdir()):
        if not entry.is_file() or entry.suffix.lower() != ".md":
            continue
        parsed = parse_versioned_doc(entry.name)
        if parsed is None or parsed.doc_number == "00":
            continue
        by_number[parsed.doc_number].append(parsed)

    moves: list[ArchiveMove] = []
    backup_dir = reference_dir / "history_backup"
    for num, docs in sorted(by_number.items()):
        if len(docs) <= 1:
            continue
        ranked = sorted(docs, key=lambda d: d.sort_key, reverse=True)
        latest = ranked[0]
        for older in ranked[1:]:
            moves.append(
                ArchiveMove(
                    doc_number=num,
                    source=str(reference_dir / older.filename),
                    destination=str(backup_dir / older.filename),
                    kept_latest=latest.filename,
                )
            )
    return moves


def apply_version_archive(reference_dir: Path) -> list[ArchiveMove]:
    """Move superseded numbered docs to Reference_myself/history_backup/ without deleting."""
    moves = plan_version_archive(reference_dir)
    if not moves:
        return []

    backup_dir = reference_dir / "history_backup"
    backup_dir.mkdir(parents=True, exist_ok=True)
    applied: list[ArchiveMove] = []
    for move in moves:
        src = Path(move.source)
        dst = Path(move.destination)
        if dst.exists():
            stem = dst.stem
            suffix = dst.suffix
            idx = 1
            while dst.exists():
                dst = backup_dir / f"{stem}.dup{idx}{suffix}"
                idx += 1
        shutil.move(str(src), str(dst))
        applied.append(
            ArchiveMove(
                doc_number=move.doc_number,
                source=move.source,
                destination=str(dst),
                kept_latest=move.kept_latest,
            )
        )
    return applied
