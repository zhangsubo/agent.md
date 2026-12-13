"""Executable git preflight & DeskSide scan wrapper replacing commit-check prose."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from agent_rules.models import DeskSideFinding, GitPreflightReport

DEFAULT_DESKSIDE_BIN = Path("/Applications/DeskSide.app/Contents/MacOS/deskside-guard")
_SHA256_RE = re.compile(r"\bsha256:[0-9a-fA-F]{16,64}\b")

_FORBIDDEN_EXACT = frozenset({".env", ".DS_Store"})
_FORBIDDEN_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".sqlite", ".sqlite3", ".db")


def _is_forbidden_path(rel_path: str) -> bool:
    norm = rel_path.strip()
    while norm.startswith("./"):
        norm = norm[2:]
    parts = Path(norm).parts
    if not parts:
        return False
    if parts[0] == "Reference_myself":
        return True
    name = parts[-1]
    if name in _FORBIDDEN_EXACT or name.startswith(".env."):
        return True
    if any(name.endswith(suf) for suf in _FORBIDDEN_SUFFIXES):
        return True
    return False


def _git_output(
    repo_dir: Path,
    args: list[str],
    *,
    strip_leading: bool = True,
) -> tuple[int, str]:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    out = proc.stdout.strip() if strip_leading else proc.stdout.rstrip("\r\n")
    return (proc.returncode, out)


def run_git_preflight(
    repo_dir: Path,
    deskside_bin: Path | None = None,
) -> GitPreflightReport:
    """Inspect working tree safety, forbidden paths, .gitignore, and DeskSide scan."""
    resolved = repo_dir.resolve()
    rc_wt, wt_out = _git_output(resolved, ["rev-parse", "--is-inside-work-tree"])
    in_git_repo = rc_wt == 0 and wt_out == "true"

    rc_branch, branch = _git_output(resolved, ["rev-parse", "--abbrev-ref", "HEAD"])
    if rc_branch != 0:
        rc_sym, sym_branch = _git_output(resolved, ["symbolic-ref", "--short", "HEAD"])
        branch = sym_branch if rc_sym == 0 else "<not-a-git-repo>"

    rc_status, porcelain = _git_output(
        resolved, ["status", "--porcelain"], strip_leading=False
    )
    dirty_files: list[str] = []
    forbidden_paths: list[str] = []
    if rc_status == 0 and porcelain:
        for line in porcelain.splitlines():
            if len(line) < 4:
                continue
            status_code = line[:2]
            raw_path = line[3:].strip()
            if " -> " in raw_path:
                raw_path = raw_path.split(" -> ", 1)[1].strip()
            raw_path = raw_path.strip('"')
            dirty_files.append(raw_path)
            if status_code != "!!" and _is_forbidden_path(raw_path):
                forbidden_paths.append(raw_path)

    ref_dir = resolved / "Reference_myself"
    if ref_dir.exists() and in_git_repo:
        rc_ign, _ = _git_output(resolved, ["check-ignore", "-q", "Reference_myself/"])
        ref_ignored = rc_ign == 0
    else:
        ref_ignored = True

    guard_path = deskside_bin if deskside_bin is not None else DEFAULT_DESKSIDE_BIN
    deskside_available = guard_path.is_file() and os.access(guard_path, os.X_OK)
    deskside_findings: list[DeskSideFinding] = []

    if deskside_available:
        for rel_file in dirty_files:
            if _is_forbidden_path(rel_file):
                continue
            full_path = resolved / rel_file
            if not full_path.is_file():
                continue
            proc = subprocess.run(
                [str(guard_path), "scan", str(full_path)],
                cwd=str(resolved),
                capture_output=True,
                text=True,
                check=False,
            )
            combined = (proc.stdout + "\n" + proc.stderr).strip()
            fingerprints = tuple(sorted(set(_SHA256_RE.findall(combined))))
            if proc.returncode != 0 or fingerprints:
                summary_lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]
                deskside_findings.append(
                    DeskSideFinding(
                        file_path=rel_file,
                        fingerprints=fingerprints,
                        raw_summary=" | ".join(summary_lines[:3])
                        or f"deskside-guard exited with code {proc.returncode}",
                    )
                )

    return GitPreflightReport(
        repo_dir=str(resolved),
        branch=branch,
        dirty_files=tuple(dirty_files),
        forbidden_paths=tuple(sorted(set(forbidden_paths))),
        reference_myself_gitignored=ref_ignored,
        deskside_available=deskside_available,
        deskside_findings=tuple(deskside_findings),
    )
