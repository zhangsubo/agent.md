# Agent Rules

面向多 Agent CLI 的单源规则仓库 + 可执行校验工具集（类型契约、静态 Lint、脚手架 CLI、自动化测试与上下文 ROI 实证基准）。

支持 macOS 默认路径下的 **Claude Code**、**Codex**、**Kimi Code**、**Mimo Code**、**opencode**、**Antigravity**（桌面版与 CLI）。

## 设计原则：代码优先，文本只留高信号

1. **能由代码/类型/Lint/测试保证的约束，绝不依赖自然语言提醒**：断链检测、薄适配层约束、跨文件去重、Token 预算、项目初始化脚手架、`Reference_myself/` 版本归档、提交前安全预检与漂移报告格式校验均由 `bin/agent-rules` 确定性执行（0 运行时 Prompt Token）。
2. **常驻上下文只保留实证高 ROI 约定**：主入口 [AGENTS.md](AGENTS.md) 与 [Antigravity 适配入口](rules/adapters/antigravity.md) 受硬 Token 预算（`AR004`）和零传递重复（`AR002`）约束。
3. **单一事实源**：详细规则与路由表见 [AGENTS.md](AGENTS.md) 与 `rules/`，不在 README 重复拷贝。

## 仓库结构

```text
.
├── AGENTS.md                   # 跨 Agent 主入口（软链接源）
├── CLAUDE.md                   # 本仓库 Claude Code 薄适配入口
├── bin/agent-rules             # 零安装可执行 CLI 包装器
├── src/agent_rules/            # mypy --strict 类型化核心实现
├── schemas/                    # JSON Schema（skill / init / drift / baoyu-extend）
├── rules/                      # 按需模块与 adapter（antigravity / project-types）
├── templates/                  # 项目模板、adapter 模板与可执行 drift-check skill 模板
├── tests/                      # pytest 单元测试与负样本 lint 测试
├── benchmarks/                 # 机械校验与真实 LLM 消融 ROI 实证脚本
├── install-example.sh          # macOS 交互式安装与同步脚本
└── pyproject.toml              # 包元数据、pytest 与 mypy --strict 配置
```

## 快速安装与健康检查

```sh
git clone https://github.com/<your-name>/agent-rules.git ~/.agent-rules
cd ~/.agent-rules
./install-example.sh
./bin/agent-rules doctor
```

手动配置软链接：

```sh
mkdir -p ~/.gemini ~/.codex ~/.kimi ~/.config/mimocode ~/.config/opencode ~/.claude
ln -sf ~/.agent-rules/rules/adapters/antigravity.md ~/.gemini/AGENTS.md
ln -sf ~/.agent-rules/AGENTS.md ~/.codex/AGENTS.md
ln -sf ~/.agent-rules/AGENTS.md ~/.kimi/AGENTS.md
ln -sf ~/.agent-rules/AGENTS.md ~/.config/mimocode/AGENTS.md
ln -sf ~/.agent-rules/AGENTS.md ~/.config/opencode/AGENTS.md
sed "s#{{AGENT_RULES_DIR}}#$HOME/.agent-rules#g" templates/adapters/CLAUDE.md > ~/.claude/CLAUDE.md
```

> 所有 `~/.agent-rules/...` 引用须先展开 `~` 为 `$HOME` 绝对路径，不可按软链接所在目录解析。

## 可执行 CLI (`./bin/agent-rules`)

| 子命令 | 用途 | 替代的原自然语言规范 |
|---|---|---|
| `lint [--project <dir>]` | 运行 `AR001`–`AR010` 静态检查（断链、传递重复、薄 `CLAUDE.md`、Token 预算、密钥、`Reference_myself/`、Schema、安装脚本同步） | 分散在 `AGENTS.md`/`core.md`/`README.md` 的人工自查清单 |
| `tokens` | 统计各 Markdown 文件的字节/行/`o200k_base` Token 及 `@` 展开后的真实会话负载 | 人工控制上下文长度 |
| `doctor` | 只读巡检仓库 lint、CLI 可执行性与本机 6 个 Agent 入口软链接健康度 | `README.md` 修改后手工检查入口清单 |
| `init <dir> [--type ...] [--dry-run]` | 自动探测技术栈/命令/Orca 归属并生成 `AGENTS.md`/`CLAUDE.md`/`Reference_myself/00. README.md` 且自动 lint | `rules/project-init.md` 75+ 行脚手架与默认值散文 |
| `docs-archive <dir> [--apply]` | 自动识别 `Reference_myself/` 同编号旧版并归档至 `history_backup/`（绝不删除） | 在 5 个文档中重复出现的归档规则 |
| `git-preflight [<dir>]` | 拦截 `Reference_myself/`、`.env*`、证书/DB，并调用 `deskside-guard scan` 输出可粘贴的 `sha256:...` 指纹 | `git-safety.md` 与 DeskSide 手工预检说明 |
| `drift-check [<dir>] [--base <ref>] [--validate-report <md>]` | 确定性 diff 触发分类、命令/结构漂移预检与报告 Schema 强校验 | `agent-rules-drift-check` 纯散文流程与格式说明 |

## 开发验证与实证基准

```sh
mypy --strict src tests benchmarks
pytest -q
./bin/agent-rules lint
./bin/agent-rules doctor
./bin/agent-rules git-preflight
python3 benchmarks/run_context_roi_eval.py
```

- Skills 中央仓库统一由 `skills-manager` 维护于 `~/.skills-manager/skills/`，本仓库只保留模板。
- `.baoyu-skills/baoyu-xhs-images/EXTEND.md` 为外部 skill 的项目配置，已纳入 `schemas/baoyu-extend.schema.json` 与 `AR009` 校验，不进入 skill 路由。

## License

见 [LICENSE](LICENSE)。
