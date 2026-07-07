# PyCharm Run Guide

## 1. Open project

在 PyCharm 中打开目录：

`C:\Users\xiaoyue\Documents\New project\test_learning\test_case_agent_mvp`

## 2. Configure Python interpreter

推荐直接使用你本机可用的 Python 解释器。

如果你想和当前项目保持一致，可以优先尝试这个解释器路径：

`C:\Users\xiaoyue\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe`

在 PyCharm 中配置路径：

1. 打开 `File` -> `Settings`
2. 进入 `Project: test_case_agent_mvp` -> `Python Interpreter`
3. 点击右上角齿轮 -> `Add`
4. 选择 `System Interpreter`
5. 选择上面的 Python 路径
6. 保存

## 3. Configure environment variable

如果你要启用 DeepSeek，不要把密钥写进代码里。

在 PyCharm 的运行配置里增加环境变量：

`DEEPSEEK_API_KEY=你的实际密钥`

配置方式：

1. 点击右上角运行配置下拉框
2. 选择 `Edit Configurations`
3. 新建一个 `Python` 配置
4. `Script path` 选择 `run_company_agent.py`
5. `Working directory` 设为：
   `C:\Users\xiaoyue\Documents\New project\test_learning\test_case_agent_mvp`
6. 在 `Environment variables` 中添加：
   `DEEPSEEK_API_KEY=你的实际密钥`

如果暂时不配置该环境变量，程序也能运行，只是会自动回退到规则生成。

## 4. Create a run configuration

推荐配置如下：

- `Name`: `test_case_agent_mvp`
- `Script path`: `C:\Users\xiaoyue\Documents\New project\test_learning\test_case_agent_mvp\run_company_agent.py`
- `Working directory`: `C:\Users\xiaoyue\Documents\New project\test_learning\test_case_agent_mvp`

如果你要手动指定配置文件，也可以在 `Parameters` 里写：

```text
--config config/agent_config.json --bundle sample_inputs/request_bundle.json
```

## 5. Run

点击 PyCharm 右上角绿色运行按钮即可。

正常情况下你会看到类似输出：

```text
[PASS] Run ID: ...
[PASS] Status: completed
[PASS] Output directory: ...
[PASS] Audit DB: ...
[PASS] Test point gate: passed (...)
[PASS] Test case gate: passed (...)
[PASS] Workbook: ...
```

## 6. Where to see results

运行完成后，在下面目录查看结果：

`outputs\<run_id>\`

重点看这几个文件：

- `11_test_cases_workbook.xlsx`
- `07_test_cases_final.csv`
- `09_run_summary.json`
- `08_test_cases.db`

## 7. Recommended demo path

如果你是给甲方演示，建议这样展示：

1. 先打开 `sample_inputs` 中的需求、历史版本、缺陷数据
2. 在 PyCharm 中运行 `run_company_agent.py`
3. 打开输出目录
4. 展示 `11_test_cases_workbook.xlsx`
5. 再说明这套结果可以继续回写到测试管理平台或数据库
