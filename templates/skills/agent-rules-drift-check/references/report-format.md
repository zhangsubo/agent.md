# Report Format

格式契约由 `~/.agent-rules/schemas/drift-report.schema.json` 与 `scripts/drift_check.py --validate-report` 强校验。

```md
# Agent Rules Drift Review - YYYY-MM-DD

## Summary

- 检查范围：
- 变更类型：
- 总体结论：No change needed / Needs writeback / Needs user decision

## Findings

### P1 / P2 / P3 - 标题

- 变更依据：
- 可能过期的文件：
- 建议动作：
- 是否需要用户确认：

## No Change Needed

- 已检查但无需更新的文件或规则：

## Suggested Writeback Plan

1. 更新：
2. 不更新：
3. 需要用户判断：

## Residual Risk

- 未读取或无法验证的上下文：
```

## Severity & Decision Rules

- `P1`：误导后续 Agent 或涉及安全/权限/数据风险；`P2`：局部过期易返工；`P3`：可选澄清。
- 纯内部实现改动不改事实/命令/契约/风险边界时输出 `No change needed`；不在 `AGENTS.md` 与 `Reference_myself/` 间双向复制长事实。
