# paper_daily

每日 arXiv 论文日报 Agent —— 抓取当日新文，筛出 agent / RL / harness 方向，LLM 抽取核心贡献，汇编为日报并投递。

详细设计见 `local/prd.md`，分阶段任务见 `tasks/`。当前进度：**S1 投递接通**（SMTP 邮件 + 微信 ClawBot ilink）。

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

投递渠道按配置自动启用，缺省则跳过该渠道：

- **邮件**：填 `SMTP_HOST` / `SMTP_FROM`（及 `SMTP_USER`/`SMTP_PASSWORD`），收件人见 `config/recipients.yaml`。端口 465 走隐式 TLS，其余（如 587）走 STARTTLS。
- **微信 ilink**：填 `CLAWBOT_API_URL` + `CLAWBOT_TO_USER_ID`（推送目标的微信 user id，可从冒烟测试收到的消息 `from_user_id` 取得）。正文发纯文本精简版，并附带完整 markdown 报告文件。

## 运行

```powershell
.venv\Scripts\python.exe main.py            # 用本地日期
.venv\Scripts\python.exe main.py 2026-06-15 # 指定 arXiv 公告日
```

行为：拉取单分类当日 RSS → 关键词过滤 + top-N 截断 → DeepSeek 逐篇抽取中文核心贡献 → 汇编 markdown（按分类分组）+ 纯文本 → 投递到邮件与微信（单渠道失败不阻塞另一渠道）。暂未去重 / 落地（S2）。

## 测试

```powershell
.venv\Scripts\python.exe -m pytest -q
```

- `tests/test_filters.py` —— 关键词过滤纯函数（命中/词边界/大小写/top-N）
- `tests/test_sources.py` —— feed 解析（本地样例 XML，不打网络）
- `tests/test_notifiers.py` —— SMTP / ilink 投递（mock smtplib 与 clawbot，不打网络）
- `tests/test_deliver.py` —— deliver 节点的渠道隔离与状态记录

## 路线图

| 阶段 | 状态 | 内容 |
| --- | --- | --- |
| S0 | ✅ 已完成 | 端到端最小切片，打印 stdout |
| S1 | ✅ 已完成 | 接 SMTP + ClawBot ilink 投递（渠道隔离） |
| S2 | 待做 | 多分类 + 去重 + JSONL 落地 |
| S3 | 待做 | VPS cron 部署、时区校准 |
| S4 | 待做 | 过滤调优、并行抽取等优化 |
