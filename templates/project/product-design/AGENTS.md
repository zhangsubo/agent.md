# Product Design Agent Instructions

## Project Type

- 项目类型：产品设计。
- 规则模块：`~/.agent-rules/rules/project-types/product-manager.md`。

## Required Skill

- 产品规划与产物生成必须使用 `pm-workflow` skill，不在本文件复制流程。

## Project Knowledge

- 过程材料与评审记录放 `Reference_myself/`（先读 `Reference_myself/00. README.md` 按需定位，不入库）。
- 正式产物目录：`prd/`、`prototype/`、`flowcharts/`、`annex/`。
- 同编号旧版归档运行 `~/.agent-rules/bin/agent-rules docs-archive . --apply`；需求/原型变更同步回写 PRD 与 `00. README.md`。

## Protected Areas

- 默认只读 / 禁止自动修改路径：待补充。
- 涉及客户隐私、商业机密、发布时间、对外承诺范围、价格、法务、财务或生产系统的数据须先确认。

## Verification Matrix

- 需求与 PRD：区分事实/推断/假设/待确认，验收标准与异常边界完整。
- 原型与流程图：覆盖主路径、返回、空/错/权限状态，Mermaid 语法可渲染。
- 机械结构检查：`~/.agent-rules/bin/agent-rules lint --project .`

## Known Gotchas

- 易遗漏场景、业务规则或项目特例：待补充。
