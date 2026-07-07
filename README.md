# Test Case Planning Agent

这是一个面向企业测试团队的需求分析与测试用例生成 Agent。

它的目标不是单纯“生成一份用例文档”，而是把需求理解、测试点梳理、测试点评审、详细用例生成、质量门禁、结果留痕和交付导出串成一条稳定流水线。

## Core Flow

1. 输入需求资料
   包括当前需求、历史版本变更、历史缺陷数据。
2. 生成业务摘要
   提炼模块、核心流程和高风险点。
3. 生成测试点
   覆盖主流程、参数校验、异常处理、权限、状态流转、数据一致性和缺陷回归。
4. 测试点评审
   自动检查覆盖完整度，并在必要时自动补点。
5. 生成详细用例
   将测试点展开成结构化详细用例。
6. 用例评审
   对完整性、清晰度、追溯关系做质量检查。
7. 输出结果
   导出 Markdown、CSV、SQLite 和 Excel 工作簿。

## Directory

```text
test_case_agent_mvp/
  agent/
    analyzer.py
    audit_store.py
    config.py
    exporters.py
    governance.py
    loaders.py
    models.py
    providers.py
    reviewers.py
    runtime.py
    tooling.py
    workflow.py
  builders/
    export_test_cases_xlsx.mjs
  config/
    agent_config.json
  sample_inputs/
    request_bundle.json
    requirement.md
    history.md
    defects.md
  ARCHITECTURE.md
  DEPLOYMENT_GUIDE.md
  PYCHARM_RUN.md
  run_agent.py
  run_company_agent.py
```

## Run Modes

### Lightweight local mode

```powershell
python .\test_learning\test_case_agent_mvp\run_agent.py
```

适合快速演示最基础的需求理解、测试点生成和用例导出流程。

### Company-style mode

```powershell
python .\test_learning\test_case_agent_mvp\run_company_agent.py
```

这个入口会额外启用：

- 请求清单
- 工具注册
- 质量门禁
- 自动修订
- 运行审计
- SQLite 留痕
- Excel 工作簿导出
- DeepSeek/规则双通道生成

## DeepSeek integration

如果配置中启用了 DeepSeek，系统会优先调用模型生成业务摘要、测试点和详细用例。

如果模型不可用、密钥未配置或调用失败，系统会自动回退到本地规则逻辑，保证整条链路仍然可运行。

密钥不要写进代码文件，建议使用环境变量：

```powershell
$env:DEEPSEEK_API_KEY="your_api_key"
python .\test_learning\test_case_agent_mvp\run_company_agent.py
```

## Outputs

运行后会在 `outputs/<run_id>/` 下生成：

- `01_business_brief.md`
- `02_test_points_draft.md`
- `03_test_points_review.md`
- `04_test_points_revised.md`
- `05_test_cases_draft.csv`
- `06_test_cases_review.md`
- `07_test_cases_final.csv`
- `08_test_cases.db`
- `09_run_summary.json`
- `10_workbook_payload.json`
- `11_test_cases_workbook.xlsx`
- `previews/`

说明：

- `csv` 可直接用 Excel 打开
- `db` 适合作为本地审计与平台对接前的中间落地层
- `xlsx` 适合直接给业务方、测试方或项目方查看

## Recommended usage

建议按照这个顺序接入真实业务：

1. 先替换 `sample_inputs` 为真实需求、历史版本和缺陷数据
2. 再把 `loaders.py` 改为读取内部平台接口
3. 把 `tooling.py` 扩展为公司内部工具注册层
4. 在 `runtime.py` 中增加回写测试管理平台草稿区的逻辑
5. 保留人工审核节点，再逐步扩大覆盖范围

## Documentation

- 架构说明见 [ARCHITECTURE.md](/C:/Users/xiaoyue/Documents/New%20project/test_learning/test_case_agent_mvp/ARCHITECTURE.md)
- 落地说明见 [DEPLOYMENT_GUIDE.md](/C:/Users/xiaoyue/Documents/New%20project/test_learning/test_case_agent_mvp/DEPLOYMENT_GUIDE.md)
- PyCharm 运行说明见 [PYCHARM_RUN.md](/C:/Users/xiaoyue/Documents/New%20project/test_learning/test_case_agent_mvp/PYCHARM_RUN.md)
