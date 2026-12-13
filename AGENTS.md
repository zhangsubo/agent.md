# Agent Rules Entry

跨 Agent 主入口：常驻高信号约定、按需路由与可执行校验 CLI。

## Always

- 默认中文沟通，专业术语/变量名/库名/命令/协议名保留英文；先结论后简洁结构化细节。
- 不输出无依据确定性判断；不向规则、文档或提交写入 token、API key、密码或私有 endpoint。
- 尊重用户未提交改动，不覆盖或回退无关变更；复杂低频流程沉淀为 `SKILL.md`。

## Progressive Loading & CLI

- 全局规则根目录固定为 `~/.agent-rules/`；读取前先展开 `~` 为 `$HOME` 绝对路径，禁按工作目录或软链接目录（如 `~/.config/mimocode/`）相对解析；缺失时报告尝试的绝对路径。
- 按任务只读相关模块；优先级：`用户最新指令 > 项目级 AGENTS.md > 本文件 > rules/ 模块`。
- 缺项目 `AGENTS.md`/`CLAUDE.md` 时读 `~/.agent-rules/rules/project-init.md`；项目事实读 `Reference_myself/00. README.md`。
- 机械校验统一执行 `~/.agent-rules/bin/agent-rules`（`lint`/`init`/`docs-archive`/`git-preflight`/`drift-check`/`doctor`）。

## Project Type

| 项目类型 | 按需读取 |
|---|---|
| 软件开发（默认） | `~/.agent-rules/rules/project-types/programming.md` |
| 产品设计 | `~/.agent-rules/rules/project-types/product-manager.md` |
| 自媒体工作 | `~/.agent-rules/rules/project-types/content-creator.md` |

## Rule Modules

| 任务场景 | 按需读取 |
|---|---|
| 分层与单源边界 | `~/.agent-rules/rules/core.md` |
| 项目初始化/补全 | `~/.agent-rules/rules/project-init.md` |
| 修改/提交/推送/worktree | `~/.agent-rules/rules/git-safety.md` |
| 结构化代码分析 | `~/.agent-rules/rules/code-intelligence.md` |
| `Reference_myself/` 与归档 | `~/.agent-rules/rules/project-docs.md` |

## Repository Notes

- 本仓库维护规则、模板与校验 CLI；skills 中央仓库为 `~/.skills-manager/skills/`（由 `skills-manager` 统一纳管）。

<!-- >>> DeskSide Security Gateway >>> -->
## DeskSide 安全网关协作规范

本机已启用 **DeskSide 安全网关**（全局 Git `pre-commit` / `pre-push` 防泄漏拦截）：

1. **提交前预检与暂停**：涉及 `Secret`/`Token`/`Password`/`Key` 常量、假密钥 Fixture 或示例 DB URI 时，提交前运行 `~/.agent-rules/bin/agent-rules git-preflight`（调用 `/Applications/DeskSide.app/Contents/MacOS/deskside-guard scan`）；命中需豁免项时，**必须在 `git commit`/`git push` 前暂停并等待用户加白**。
2. **输出可粘贴豁免项**：逐行列出待豁免相对路径（如 `Tests/Fixtures/`）及扫描输出的 `sha256:...` 指纹，引导粘贴至 `DeskSide -> 安全网关 -> 策略与规则 -> 白名单豁免`。
3. **严禁绕过**：禁止 `--no-verify`（`-n`）、篡改 `core.hooksPath` 或拆分硬编码真实密钥；真实凭据一律读环境变量。
<!-- <<< DeskSide Security Gateway <<< -->
