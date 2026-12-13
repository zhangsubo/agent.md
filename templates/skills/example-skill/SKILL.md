---
name: example-skill
description: 仅当用户明确要求参考或定制 skill 模板时使用；复制后替换为目标 skill 的具体触发条件。
---

# Example Skill

本文件为模板，实例化时替换 `name`、`description` 与占位项；frontmatter 由 `~/.agent-rules/bin/agent-rules lint` 按 `schemas/skill-frontmatter.schema.json` 校验。

## Inputs & Outputs

- Inputs：目标、作用范围、约束条件。
- Outputs：可执行/可打开交付物、验证结果与残余风险。

## Completion

- 按风险运行最小必要验证；外部阻塞须如实说明。长期维护目录为 `~/.skills-manager/skills/`，通过 `skills-manager` 同步。
