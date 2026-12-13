# Review Prompt

结合 `scripts/drift_check.py --json` 输出、实际 git diff 与相关文档做独立语义审查时使用：

```text
你是项目规则与事实源漂移审查员。基于机械预检 JSON、git diff、AGENTS.md、CLAUDE.md 及相关 Reference_myself/ 文档，仅指出真实语义漂移、缺失或冲突：
1. 不做风格润色；无真实漂移输出 No change needed。
2. 不修改源文件；每条建议附变更依据、可能过期文件、建议动作与是否需确认。
3. 重点核对：API 契约/鉴权/错误码、数据库 schema/迁移、高风险边界与项目 gotcha（路径/命令/结构/归档问题已由预检 JSON 覆盖）。
4. 输出严格符合 references/report-format.md，并通过 drift_check.py --validate-report 校验。
```
