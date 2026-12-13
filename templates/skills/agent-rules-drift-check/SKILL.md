---
name: agent-rules-drift-check
description: 当代码、配置、接口、数据库或文档变更可能导致项目规则或事实源失配，或用户明确要求检查规则漂移时调用。
---

# Agent Rules Drift Check

检查代码变更与项目规则/事实源是否失配：先跑确定性预检脚本，再只对语义漂移给出有证据建议，不自动改源文件。

## Executable Workflow

1. 机械预检（触发分类 + 结构/断链/命令/归档校验）：
   `python3 scripts/drift_check.py --project-dir . --base HEAD~1 --json`
2. 若 `should_review=false` 且无机械问题，可直接输出 `No change needed`。
3. 否则结合实际 diff 与相关事实源做语义审查，生成报告后用 schema 校验：
   `python3 scripts/drift_check.py --validate-report <report.md>`

## Reference Routing

- 触发边界有疑问：[trigger-matrix.md](references/trigger-matrix.md)
- 语义审查策略：[review-policy.md](references/review-policy.md)
- 报告骨架与严重度：[report-format.md](references/report-format.md)
- 独立审查提示词：[review-prompt.md](references/review-prompt.md)
- 可选 Stop Hook 集成：[scripts/README.md](scripts/README.md)

## Outputs

- 默认路径：`Reference_myself/98. [auto]agent-rules-drift-review-YYYYMMDD.md`（本地私有，不入库）；目录不存在则直接对话输出。
