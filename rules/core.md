# Core Rules

## Single Source Of Truth

- 全局 `AGENTS.md`：只放跨项目常驻高信号约定与按需路由；结构、预算与重复由 `~/.agent-rules/bin/agent-rules lint` 强制校验。
- 项目 `AGENTS.md`：只放当前项目类型、资料入口、保护边界与验证命令，不复制全局规则或长篇架构说明。
- 项目 `Reference_myself/`：统一承载 PRD、技术/数据库/接口设计、开发计划与自述等事实性文档，引用只写路径与阅读顺序。

## Skills Boundary

- Skills 中央仓库固定为 `~/.skills-manager/skills/`，新增、导入、导出与多 CLI 同步一律通过 `skills-manager` 完成，禁止手工复制到各 Agent 目录。
- `SKILL.md` 放按需触发条件、输入输出、脚本入口与完成定义，不塞入全局 `AGENTS.md`。
