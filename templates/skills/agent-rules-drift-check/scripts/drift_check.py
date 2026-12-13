#!/usr/bin/env python3
"""Executable mechanical preflight and report validator for agent-rules-drift-check skill."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _bootstrap_agent_rules() -> Path:
    candidates = [
        Path(__file__).resolve().parents[4] / "src",
        Path.home() / ".agent-rules" / "src",
    ]
    for cand in candidates:
        if (cand / "agent_rules").is_dir():
            if str(cand) not in sys.path:
                sys.path.insert(0, str(cand))
            return cand.parent
    raise RuntimeError(
        "Could not locate ~/.agent-rules/src. Ensure ~/.agent-rules is installed."
    )


def main(argv: list[str] | None = None) -> int:
    repo_root = _bootstrap_agent_rules()
    from agent_rules.drift import collect_mechanical_drift, parse_and_validate_drift_report

    parser = argparse.ArgumentParser(
        description="Deterministic trigger, structural drift check, and report validator."
    )
    parser.add_argument("--project-dir", default=".", help="Target project directory.")
    parser.add_argument("--base", default=None, help="Optional git base ref for diff trigger check.")
    parser.add_argument(
        "--validate-report",
        default=None,
        help="Validate a Markdown drift report file against drift-report.schema.json.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON output.")
    args = parser.parse_args(argv)

    if args.validate_report:
        report_path = Path(args.validate_report).resolve()
        try:
            report = parse_and_validate_drift_report(report_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            if args.json:
                print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
            else:
                print(f"INVALID: {exc}")
            return 1
        if args.json:
            print(json.dumps({"ok": True, "report": report.to_dict()}, ensure_ascii=False, indent=2))
        else:
            print(f"OK: {report.title} ({report.overall_conclusion})")
        return 0

    result = collect_mechanical_drift(
        Path(args.project_dir),
        base_ref=args.base,
        repo_root=repo_root,
    )
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"Project: {result.project_dir}")
        if result.trigger:
            print(f"Should review: {result.trigger.should_review} ({'; '.join(result.trigger.reasons)})")
        print(f"Mechanical issues: {len(result.mechanical_issues)}")
        for issue in result.mechanical_issues:
            print(f"  [{issue.code}] {issue.path}: {issue.message}")
        for cmd in result.missing_referenced_commands:
            print(f"  [CMD] {cmd}")
        for mv in result.unarchived_docs:
            print(f"  [DOC] Archive {mv.source} -> {mv.destination}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
