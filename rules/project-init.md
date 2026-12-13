# Project Initialization

## Trigger & Interaction

- 缺项目 `AGENTS.md`/`CLAUDE.md` 时建议初始化；只读问答或用户拒绝写文件时不创建（拒绝写入时输出草稿）。
- 先运行 `~/.agent-rules/bin/agent-rules init <dir> --dry-run --json` 推断类型、技术栈、命令、文档与 Orca 归属；仅询问阻塞项，其余用默认值并标 `待补充`。

## Execute & Verify

- 确认后运行 `~/.agent-rules/bin/agent-rules init <dir> [--type 软件开发|产品设计|自媒体工作]` 生成入口与 `Reference_myself/00. README.md` 并自动 `lint --project`。
- `产品设计` 项目的规划与产物生成必须调用 `pm-workflow` skill。
- `orca_managed=true` 时必须自动调用 `orca-worktree-private-data` skill 完成私有资料备份与 hooks 接入验证（已接入只补缺，不授权删 worktree）；非 Orca 标不适用；受阻须如实报告，禁称已保护。

## Output

- 简报：已创建/跳过文件、项目类型与模块、Orca 保护状态（已验证/不适用/受阻）及待补充缺口。
