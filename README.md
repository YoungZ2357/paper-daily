# paper_daily

每日 arXiv 论文日报 Agent —— 抓取当日新文，筛出 agent / RL / harness 方向，LLM 抽取核心贡献，汇编为日报并投递。

详细设计见 `local/prd.md`，分阶段任务见 `tasks/`。当前进度：**S0 端到端最小切片**。

## 环境

- Python 3.12（`.venv`，由 conda base 创建）
- 依赖通过 `pyproject.toml` 管理

```powershell
# 创建虚拟环境（用 conda base 的 python 3.12）
conda run -n base python -m venv .venv

# 安装依赖
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## 配置

- `config/categories.yaml` —— 订阅的 arXiv 分类（S0 默认单分类 `cs.AI`）
- `config/keywords.yaml` —— 三方向关键词集合
- `config/recipients.yaml` —— 邮件名单（S1 起用）
- `.env` —— 凭据，从 `.env.example` 复制：

```powershell
copy .env.example .env
# 至少填入 DEEPSEEK_API_KEY
```

## 运行（S0）

```powershell
.venv\Scripts\python.exe main.py            # 用本地日期
.venv\Scripts\python.exe main.py 2026-06-15 # 指定 arXiv 公告日
```

S0 行为：拉取单分类当日 RSS → 关键词过滤 + top-N 截断 → DeepSeek 逐篇抽取中文核心贡献 → 打印 markdown 日报到 stdout（暂不投递、不去重、不落地）。

## 测试

```powershell
.venv\Scripts\python.exe -m pytest -q
```

- `tests/test_filters.py` —— 关键词过滤纯函数（命中/词边界/大小写/top-N）
- `tests/test_sources.py` —— feed 解析（本地样例 XML，不打网络）

## 路线图

| 阶段 | 状态 | 内容 |
| --- | --- | --- |
| S0 | ✅ 已搭建 | 端到端最小切片，打印 stdout |
| S1 | 待做 | 接 SMTP + ClawBot ilink 投递 |
| S2 | 待做 | 多分类 + 去重 + JSONL 落地 |
| S3 | 待做 | VPS cron 部署、时区校准 |
| S4 | 待做 | 过滤调优、并行抽取等优化 |
