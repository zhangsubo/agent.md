# Trigger Matrix

确定性触发规则实现于 `src/agent_rules/drift.py`（`classify_diff_trigger`），通过 `scripts/drift_check.py --base <ref>` 执行：

- **自动触发**：改动涉及 `AGENTS.md`/`CLAUDE.md`/`SKILL.md`、构建与包清单、schema/migration、API/auth 路由、CI/部署配置，或大范围代码改动（>= 5 文件或 >= 40 有效行）。
- **自动跳过**：仅空白/注释改动，或小范围无契约变化的纯内部实现改动。
- **人工强制触发**：用户明确要求检查规则漂移，或 Agent 反复误读项目约定。
