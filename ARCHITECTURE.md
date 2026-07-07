# Architecture

## 1. Objective

这个 Agent 的定位是围绕业务需求做一条可评审、可追溯、可落地的测试设计流水线。

它输出的不只是测试用例，还包括：

- 业务摘要
- 核心测试点
- 测试点评审报告
- 修订后的测试点
- 详细测试用例
- 用例评审报告
- 审计数据
- Excel/CSV/SQLite 交付物

## 2. Layered design

建议按 5 层理解这套结构。

### Context layer

输入上下文：

- 当前需求
- 历史版本变更
- 历史缺陷
- 测试规范
- 业务术语库

### Provider layer

生成能力分两类：

- `Rule provider`
  使用本地规则生成基础结果，保证稳定可回退。
- `LLM provider`
  使用 DeepSeek 生成业务摘要、测试点和详细用例。

当前实现采用混合模式：优先走 LLM，失败时回退到规则。

### Capability layer

面向未来平台化的 Tool 抽象：

- `load_documents`
- `build_business_brief`
- `generate_test_points`
- `review_test_points`
- `revise_test_points`
- `generate_test_cases`
- `review_test_cases`
- `revise_test_cases`
- `write_local_doc`
- `write_case_db`
- `export_workbook`

### Orchestration layer

主流程固定，不建议一开始让 Agent 自由规划：

1. 读取输入
2. 生成业务摘要
3. 生成测试点草稿
4. 评审测试点
5. 自动补点
6. 生成详细用例
7. 评审详细用例
8. 标记质量状态
9. 导出结果并留痕

### Governance layer

治理与质量控制：

- Prompt/配置版本管理
- 输出 Schema 约束
- 质量门禁
- 自动修订轮次限制
- 人工复核状态
- 审计日志
- 产物追踪

## 3. Why this design works

### Stable parts stay rule-based

规则明确的部分优先规则化：

- 必填项
- 边界值
- 常见异常
- 评审 checklist
- 优先级合法性
- 字段完整性

### Semantic parts use model reasoning

适合模型推理的部分再交给 LLM：

- 业务摘要提炼
- 风险联想
- 场景补全
- 用例标题和预期优化

这样可以降低模型波动对结果稳定性的影响。

## 4. Runtime model

公司化入口由 [run_company_agent.py](/C:/Users/xiaoyue/Documents/New%20project/test_learning/test_case_agent_mvp/run_company_agent.py) 驱动。

核心运行逻辑在 [agent/runtime.py](/C:/Users/xiaoyue/Documents/New%20project/test_learning/test_case_agent_mvp/agent/runtime.py)：

1. 读取配置
2. 读取请求清单
3. 启动一次 run_id
4. 注册工具
5. 执行生成与评审
6. 评估质量门禁
7. 写入审计库
8. 导出文件产物

## 5. Storage model

当前本地审计库采用 SQLite。

建议至少保留这些实体：

- `agent_runs`
- `agent_events`
- `business_briefs`
- `test_points`
- `review_reports`
- `review_findings`
- `gate_decisions`
- `test_cases`
- `artifacts`

这套结构后续可以直接映射到企业内部数据库表。

## 6. Delivery view

对甲方或业务侧展示时，可以按下面三个视角展示：

### 业务视角

展示 Agent 如何从需求、历史版本和缺陷中提炼高风险点。

### 测试视角

展示 Agent 如何自动生成测试点、评审补漏并输出详细用例。

### 平台视角

展示 Agent 如何留痕、导出和对接后续测试管理平台。
