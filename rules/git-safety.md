# Git Safety

## Before Editing

- 改动前先查当前分支与 `git status`；命中用户未提交改动时避开无关区块，不覆盖、不回退。

## Commit And Push

- 未经用户明确确认不执行 `git push`；准备提交前先说明拟提交变更摘要。
- 默认 commit message 使用中文，简洁准确描述变更原因与结果。
- 提交前执行 `~/.agent-rules/bin/agent-rules git-preflight`（自动拦截 `Reference_myself/`、`.env*`、证书/密钥、本地 DB 及 DeskSide 扫描命中项）。

## Risky Operations

- 未经明确要求不执行破坏性命令（如 `git reset --hard`、批量删除、强制覆盖、生产部署）。
- 生产/外部系统写入、不可逆删除或迁移、认证/支付/权限变更、远端推送或公开发布须先获授权；当前会话范围未变不重复确认；本地可逆编辑不过度暂停。

## Worktree Private Data

- 删除或归档 worktree 前必须确认未跟踪及被忽略私有资料（含 `Reference_myself/`、`.env*`）已在外部持久保存并验证可恢复，验证失败禁止删除；已有删除授权不替代资料检查。
- Orca worktree 的接入与归档校验必须调用 `orca-worktree-private-data` skill，不在规则中复制流程。
