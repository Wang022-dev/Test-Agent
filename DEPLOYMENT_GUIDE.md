# Deployment Guide

## What makes this version closer to production

这一版不再只是一次性生成文件，而是补了 6 类公司落地需要的能力：

1. 请求清单
   使用 `request_bundle.json` 统一描述需求编号、版本、业务域、输入文档。
2. 真实模型接入
   支持通过 `DEEPSEEK_API_KEY` 调用 DeepSeek，失败时自动回退到规则生成。
3. 质量门禁
   对测试点和详细用例分别做评分和阻断判断，低于阈值就标记人工复核。
4. 自动修订
   支持有限轮次自动补点和补用例，不通过时再进入人工评审。
5. 审计留痕
   所有运行记录、评审结论、产物路径都会写入 `agent_runs.db`。
6. 多产物输出
   同时输出 Markdown、CSV、SQLite 和 XLSX，方便接不同团队流程。

## Recommended company rollout path

### Phase 1. Single-domain pilot

先只做一个业务域，比如营销优惠券或订单中心：

- 输入来源先人工整理成文档
- 输出先回写到本地库或测试平台的草稿表
- 强制保留人工评审节点

### Phase 2. Connect internal tools

把本地输入替换成内部系统接口：

- 需求平台
- 缺陷平台
- 历史版本发布记录
- 业务知识库

### Phase 3. Replace local adapters with tool services

建议保持现在的分层：

- `loaders.py` 负责读取数据
- `tooling.py` 负责注册平台工具
- `providers.py` 负责调用 LLM
- `runtime.py` 负责固定编排
- `audit_store.py` 负责审计和留痕

### Phase 4. Platform integration

质量稳定后，再回写到正式平台：

- 测试管理平台数据库
- 用例版本库
- 评审记录库
- 回归任务系统

## Security rule

不要把模型密钥写进代码仓库。

推荐通过环境变量注入：

```powershell
$env:DEEPSEEK_API_KEY="your_key"
python .\test_learning\test_case_agent_mvp\run_company_agent.py
```

## Local entry

```powershell
python .\test_learning\test_case_agent_mvp\run_company_agent.py
```
