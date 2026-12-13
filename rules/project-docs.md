# Project Documentation

## Destination & Boundary

- 未指定位置的私有项目说明、代码 review 与接手笔记默认放入 `Reference_myself/`；公开文档面向团队/用户，`Reference_myself/` 面向个人与 Agent 快速接手，默认不入库。
- 代码类项目维护快速接手文档（推荐 `Reference_myself/99. [auto]项目自述-YYYYMMDD-vX.Y.md`）；功能、架构、接口或数据库变更后同步回写对应文档，不确定归属时先写入 `99. [auto]项目自述-*.md`。

## Versioning & Drift

- `00. README.md` 仅做文档清单与阅读路径，不承载长篇项目事实。
- 同编号多版本归档与结构检查统一运行 `~/.agent-rules/bin/agent-rules docs-archive <dir> --apply`（旧版移至 `Reference_myself/history_backup/`，绝不删除）及 `lint --project <dir>`。
- 检查规则或事实源语义漂移时使用 `agent-rules-drift-check` skill。
