"""Unified CLI for agent-rules lint, tokens, doctor, init, docs-archive, git-preflight, and drift-check."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from agent_rules.doctor import run_doctor
from agent_rules.docs_manager import apply_version_archive, plan_version_archive
from agent_rules.drift import collect_mechanical_drift, parse_and_validate_drift_report
from agent_rules.git_guard import run_git_preflight
from agent_rules.initializer import scaffold_project
from agent_rules.linter import lint_project, lint_repo
from agent_rules.token_metrics import measure_file, resolve_includes


def default_repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _emit_json(payload: object) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _cmd_lint(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    if args.project is not None:
        issues = lint_project(Path(args.project), repo_root=repo_root)
    else:
        issues = lint_repo(repo_root)

    if args.json:
        _emit_json({"ok": len(issues) == 0, "issues": [i.to_dict() for i in issues]})
    else:
        if not issues:
            print("OK: 0 lint issues found.")
        else:
            for issue in issues:
                loc = f"{issue.path}:{issue.line}" if issue.line else issue.path
                print(f"[{issue.code}] {issue.severity.upper()} {loc}: {issue.message}")
            print(f"FAILED: {len(issues)} lint issue(s) found.")
    return 0 if not issues else 1


def _cmd_tokens(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    skip_dirs = {
        ".git",
        ".code-review-graph",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        "benchmarks",
    }
    files: list[dict[str, object]] = []
    total_bytes = total_lines = total_tokens = 0
    for path in sorted(repo_root.rglob("*.md")):
        if any(p in skip_dirs for p in path.relative_to(repo_root).parts):
            continue
        m = measure_file(path, repo_root)
        files.append(m.to_dict())
        total_bytes += m.bytes
        total_lines += m.lines
        total_tokens += m.tokens

    adapters = []
    for rel in ("AGENTS.md", "CLAUDE.md", "rules/adapters/antigravity.md"):
        p = repo_root / rel
        if p.is_file():
            adapters.append(resolve_includes(p, repo_root).to_dict())

    payload = {
        "repo_root": str(repo_root),
        "markdown_files": files,
        "totals": {
            "file_count": len(files),
            "bytes": total_bytes,
            "lines": total_lines,
            "tokens": total_tokens,
        },
        "transitive_adapters": adapters,
    }
    if args.json:
        _emit_json(payload)
    else:
        print(f"{'File':<68} {'Bytes':>7} {'Lines':>6} {'Tokens':>7}")
        print("-" * 92)
        for item in files:
            print(
                f"{str(item['path']):<68} {int(str(item['bytes'])):>7} "
                f"{int(str(item['lines'])):>6} {int(str(item['tokens'])):>7}"
            )
        print("-" * 92)
        print(f"{'TOTAL':<68} {total_bytes:>7} {total_lines:>6} {total_tokens:>7}")
        print("\nTransitive Adapter Load:")
        for ad in adapters:
            print(
                f"  - {ad['entry_path']}: raw={ad['raw_tokens']}t, "
                f"expanded={ad['expanded_tokens']}t, "
                f"dup_sentinels={ad['duplicated_sentinels']}"
            )
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    home_dir = Path(args.home_dir).resolve() if args.home_dir else None
    report = run_doctor(repo_root, home_dir=home_dir)
    if args.json:
        _emit_json(report.to_dict())
    else:
        print(f"Repo root: {report.repo_root}")
        print(f"CLI executable: {'OK' if report.cli_executable else 'MISSING/NOT EXECUTABLE'}")
        print(f"Repo lint issues: {len(report.repo_lint_issues)}")
        for issue in report.repo_lint_issues:
            print(f"  [{issue.code}] {issue.path}: {issue.message}")
        print("Adapters:")
        for ad in report.adapters:
            tok_info = f" ({ad.expanded_tokens}t)" if ad.expanded_tokens is not None else ""
            print(f"  - {ad.display_name:<12} {ad.status:<18} {ad.target_path}{tok_info}")
            if ad.status == "broken_or_drifted":
                print(f"      -> {ad.detail}")
    return 0 if report.ok else 1


def _cmd_init(args: argparse.Namespace) -> int:
    repo_root = Path(args.repo_root).resolve()
    res = scaffold_project(
        target_dir=Path(args.dir),
        repo_root=repo_root,
        project_type=args.type,
        create_claude=not args.no_claude,
        dry_run=args.dry_run,
    )
    if args.json:
        _emit_json(res.to_dict())
    else:
        mode = "DRY-RUN" if res.dry_run else "APPLIED"
        print(f"[{mode}] Project: {res.facts.project_name} ({res.facts.project_type.value})")
        print(f"Rule module: {res.facts.rule_module}")
        print(f"Orca managed: {res.facts.orca_managed}")
        print(f"Created: {', '.join(res.created_files) or '(none)'}")
        print(f"Skipped: {', '.join(res.skipped_files) or '(none)'}")
        if res.lint_issues:
            print(f"Post-init lint issues: {len(res.lint_issues)}")
            for issue in res.lint_issues:
                print(f"  [{issue.code}] {issue.path}: {issue.message}")
    return 0 if not res.lint_issues else 1


def _cmd_docs_archive(args: argparse.Namespace) -> int:
    project_dir = Path(args.dir).resolve()
    ref_dir = (
        project_dir
        if project_dir.name == "Reference_myself"
        else project_dir / "Reference_myself"
    )
    moves = apply_version_archive(ref_dir) if args.apply else plan_version_archive(ref_dir)
    if args.json:
        _emit_json(
            {
                "reference_dir": str(ref_dir),
                "applied": bool(args.apply),
                "moves": [m.to_dict() for m in moves],
            }
        )
    else:
        if not moves:
            print(f"OK: no duplicate numbered docs to archive in {ref_dir}.")
        else:
            verb = "Archived" if args.apply else "Planned archive"
            for m in moves:
                print(f"{verb} [{m.doc_number}]: {m.source} -> {m.destination} (kept {m.kept_latest})")
    return 0


def _cmd_git_preflight(args: argparse.Namespace) -> int:
    report = run_git_preflight(Path(args.dir))
    if args.json:
        _emit_json(report.to_dict())
    else:
        print(f"Branch: {report.branch} | Dirty files: {len(report.dirty_files)}")
        print(f"Reference_myself gitignored: {report.reference_myself_gitignored}")
        print(f"DeskSide guard available: {report.deskside_available}")
        if report.forbidden_paths:
            print("BLOCKED forbidden paths:")
            for p in report.forbidden_paths:
                print(f"  - {p}")
        if report.deskside_findings:
            print("BLOCKED by DeskSide scan (add to DeskSide -> 安全网关 -> 策略与规则 -> 白名单豁免):")
            for f in report.deskside_findings:
                print(f"  - {f.file_path}")
                for fp in f.fingerprints:
                    print(f"    {fp}")
        if report.ok:
            print("OK: git preflight passed.")
    return 0 if report.ok else 1


def _cmd_drift_check(args: argparse.Namespace) -> int:
    if args.validate_report:
        report_path = Path(args.validate_report).resolve()
        try:
            parsed = parse_and_validate_drift_report(report_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            if args.json:
                _emit_json({"ok": False, "error": str(exc)})
            else:
                print(f"INVALID drift report: {exc}")
            return 1
        if args.json:
            _emit_json({"ok": True, "report": parsed.to_dict()})
        else:
            print(
                f"OK: valid drift report ({parsed.date}, conclusion={parsed.overall_conclusion}, "
                f"findings={len(parsed.findings)})."
            )
        return 0

    repo_root = Path(args.repo_root).resolve()
    res = collect_mechanical_drift(
        Path(args.dir),
        base_ref=args.base,
        repo_root=repo_root,
    )
    has_findings = bool(
        res.mechanical_issues or res.missing_referenced_commands or res.unarchived_docs
    )
    if args.json:
        _emit_json(res.to_dict())
    else:
        print(f"Project: {res.project_dir}")
        if res.trigger is not None:
            print(
                f"Trigger review: {res.trigger.should_review} "
                f"({'; '.join(res.trigger.reasons)})"
            )
        print(f"Mechanical lint issues: {len(res.mechanical_issues)}")
        for issue in res.mechanical_issues:
            print(f"  [{issue.code}] {issue.path}: {issue.message}")
        if res.missing_referenced_commands:
            print("Missing referenced commands:")
            for cmd in res.missing_referenced_commands:
                print(f"  - {cmd}")
        if res.unarchived_docs:
            print("Unarchived Reference_myself docs:")
            for m in res.unarchived_docs:
                print(f"  - {m.source} -> {m.destination}")
    return 1 if (has_findings and args.fail_on_findings) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent-rules",
        description="Typed lint, token accounting, init scaffolding, git preflight, and drift checks.",
    )
    parser.add_argument(
        "--repo-root",
        default=str(default_repo_root()),
        help="Path to the ~/.agent-rules repository root.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_lint = sub.add_parser("lint", help="Run AR001-AR010 deterministic checks.")
    p_lint.add_argument("--project", default=None, help="Lint a target project instead of ~/.agent-rules.")
    p_lint.add_argument("--json", action="store_true")
    p_lint.set_defaults(func=_cmd_lint)

    p_tokens = sub.add_parser("tokens", help="Measure exact bytes/lines/o200k_base tokens and transitive loads.")
    p_tokens.add_argument("--json", action="store_true")
    p_tokens.set_defaults(func=_cmd_tokens)

    p_doc = sub.add_parser("doctor", help="Read-only health check of repo lint and local agent symlinks.")
    p_doc.add_argument("--home-dir", default=None, help="Override $HOME for testing.")
    p_doc.add_argument("--json", action="store_true")
    p_doc.set_defaults(func=_cmd_doctor)

    p_init = sub.add_parser("init", help="Detect project metadata and scaffold AGENTS.md / CLAUDE.md / Reference_myself/.")
    p_init.add_argument("dir", nargs="?", default=".", help="Target project directory.")
    p_init.add_argument("--type", default=None, help="Override project type (or synonym).")
    p_init.add_argument("--no-claude", action="store_true", help="Skip creating CLAUDE.md.")
    p_init.add_argument("--dry-run", action="store_true")
    p_init.add_argument("--json", action="store_true")
    p_init.set_defaults(func=_cmd_init)

    p_arch = sub.add_parser("docs-archive", help="Plan or apply Reference_myself/ duplicate-number archiving.")
    p_arch.add_argument("dir", nargs="?", default=".", help="Project or Reference_myself directory.")
    p_arch.add_argument("--apply", action="store_true", help="Move older versions to history_backup/.")
    p_arch.add_argument("--json", action="store_true")
    p_arch.set_defaults(func=_cmd_docs_archive)

    p_git = sub.add_parser("git-preflight", help="Check forbidden paths, .gitignore, and DeskSide scan.")
    p_git.add_argument("dir", nargs="?", default=".", help="Target git repository.")
    p_git.add_argument("--json", action="store_true")
    p_git.set_defaults(func=_cmd_git_preflight)

    p_drift = sub.add_parser("drift-check", help="Run mechanical drift checks or validate a drift report.")
    p_drift.add_argument("dir", nargs="?", default=".", help="Target project directory.")
    p_drift.add_argument("--base", default=None, help="Git ref to diff against for trigger classification.")
    p_drift.add_argument("--validate-report", default=None, help="Validate a Markdown drift report file.")
    p_drift.add_argument("--fail-on-findings", action="store_true")
    p_drift.add_argument("--json", action="store_true")
    p_drift.set_defaults(func=_cmd_drift_check)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    func = args.func
    return int(func(args))


if __name__ == "__main__":
    sys.exit(main())
