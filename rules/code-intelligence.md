# Code Intelligence

## Tool Priority

- 查“哪里定义 / 谁调用谁 / 改动影响面”优先用 CodeGraph、GitNexus、code-review-graph 或 language server，不大面积盲读源码。
- 字面文本、日志、注释与配置键名再用文本搜索；需要最新外部信息时优先联网检索并引用来源。

## Impact Analysis & Review

- 重构或修改公共 API、数据结构、数据库 schema、认证/权限逻辑前，先用结构化工具分析调用链与影响范围。
- 代码审查结合 diff、调用链、受影响流程与测试覆盖，不只看单文件。
- 若项目 `AGENTS.md` 声明了结构化索引细则则按项目执行；索引缺失或过期时在结论中说明残余风险，是否重建依项目规则或用户授权。
