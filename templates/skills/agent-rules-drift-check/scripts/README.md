# Scripts & Optional Stop Hook

- 可执行预检与报告校验脚本：[drift_check.py](drift_check.py)
  - 预检：`python3 scripts/drift_check.py --project-dir . --base HEAD~1 --json`
  - 校验报告：`python3 scripts/drift_check.py --validate-report Reference_myself/98.\ [auto]agent-rules-drift-review-YYYYMMDD.md`
- **可选 Claude Stop Hook（默认不启用）**：仅在用户明确要求时为目标项目生成 `.claude/settings.json`，用环境变量锁防递归，先调用 `drift_check.py --base HEAD --json`，仅在 `should_review=true` 时触发语义审查并写入 `Reference_myself/98. [auto]agent-rules-drift-review-YYYYMMDD.md`。
