# Job Application Copilot

面向秋招求职者的后端服务，覆盖岗位 JD 导入、结构化解析、硬性过滤、匹配度评分、候选岗位池、投递状态跟踪和面试准备。

## 当前实现

- FastAPI 项目骨架
- 本地 `SQLite` 存储
- `Mock LLM` 解析、评分、面试题生成与复盘
- 候选岗位导入、列表、详情接口
- 求职配置读取与更新接口
- 正式岗位确认入库与状态更新接口
- 面试题生成与面试复盘接口
- `OpenAI provider` 与 `Feishu sink` 的可配置骨架

## 本地运行

1. 安装依赖：

```bash
pip install -e .[dev]
```

2. 启动服务：

```bash
uvicorn app.main:app --reload
```

3. 访问文档：

`http://127.0.0.1:8000/docs`

## 可选环境变量

- `JAC_LLM_PROVIDER=mock|openai`
- `JAC_SPREADSHEET_SINK=local|feishu`
- `JAC_OPENAI_API_KEY`
- `JAC_OPENAI_MODEL`
- `JAC_FEISHU_APP_ID`
- `JAC_FEISHU_APP_SECRET`
- `JAC_FEISHU_APP_TOKEN`
- `JAC_FEISHU_CANDIDATE_TABLE_ID`
- `JAC_FEISHU_MAIN_TABLE_ID`
- `JAC_FEISHU_REVIEW_TABLE_ID`

如果选择了 `openai` 或 `feishu`，但环境变量不完整，系统会自动回退到 `mock` 或 `local`。

## 目录

- `app/api`：HTTP 接口
- `app/application`：业务用例编排
- `app/domain`：领域模型与规则
- `app/infrastructure`：数据库、LLM、外部 sink
- `tests`：基础测试
