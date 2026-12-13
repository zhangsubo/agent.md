# Review Policy

## Scope & Evidence

- 机械漂移（断链、缺失命令、`CLAUDE.md` 膨胀、未归档同编号文档）先由 `scripts/drift_check.py` 采集，不靠人工逐行排查。
- 语义审查仅读取与 diff 相关的最小必要事实源；结构影响可用 GitNexus / CodeGraph / code-review-graph / LSP 辅助，图谱结论须与实际 diff 核对。
- 聚焦语义失配：API 路由/字段/鉴权/错误码、数据库 schema/迁移策略、认证/支付/删除风险边界、未记录的 gotcha。
- 资料缺失或索引过期时记入 `Residual Risk`，不猜测结论、不自动初始化缺失文档。

## Read-Only Boundary

- 只输出审查建议报告，不自动修改规则、代码或项目文档；无真实漂移时直接输出 `No change needed`。
