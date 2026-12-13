# Project Agent Instructions

> 推荐使用 `~/.agent-rules/bin/agent-rules init .` 生成并由 `lint --project .` 校验；本文件只保留项目入口、保护边界与验证命令，不复制全局规则。

## Project Type

- 项目类型：软件开发 / 产品设计 / 自媒体工作（仅保留一项，或标明主/辅类型）。
- 对应规则模块：按项目类型读取 `~/.agent-rules/rules/project-types/` 对应文件。

## Project Knowledge

- 项目背景、PRD、架构、数据库、接口、开发计划与自述统一放 `Reference_myself/`（默认本地私有，不入库）。
- 查项目事实时先读 `Reference_myself/00. README.md` 按任务按需定位，不一次性通读全部文档。
- 同编号旧版归档运行 `~/.agent-rules/bin/agent-rules docs-archive . --apply`；漂移审查用 `agent-rules-drift-check` skill。

## Protected Areas

- 默认只读目录：待补充
- 禁止自动修改的文件：待补充
- 需确认后修改的高风险范围：认证、支付、权限、数据删除/迁移、外部写入、待补充。

## Verification Matrix

- 安装 / 启动 / 测试 / 构建 / lint 命令：待补充（见项目 `README.md` 或 `package.json`/`pyproject.toml`）。
- 机械结构检查：`~/.agent-rules/bin/agent-rules lint --project .`
- 提交前预检：`~/.agent-rules/bin/agent-rules git-preflight .`

## Known Gotchas

- AI 易误判路径 / 依赖 / 历史兼容特例：待补充。
