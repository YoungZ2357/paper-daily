# 论文日报 Agent — PRD

> 代号待定（暂用 `paper_daily`，重构并顶替先前 `paper_digest` 项目）
> 状态：草案 v0.1 — 含明确标注的【假设】与文末【待确认】清单，确认后即可交付 Claude Code 实施

---

## 1. 项目定位

一个部署在 VPS 上、每天定时运行的**论文日报 Agent**。它从 arXiv 抓取当日新文献，筛出与 **harness engineering / RL / agent** 相关的论文，由 LLM 抽取每篇的**核心贡献**，汇编成日报，通过**微信 ClawBot (ilink) 与指定邮箱名单**两个渠道投递。

核心价值是**节省每日扫文献的时间**：用户不读全文，只看一份"今天这个方向有哪些新东西、各自贡献是什么"的浓缩报告。

工程上的首要目标是**尽快可用**——先用 Claude Code 搭出可部署的 vertical slice（端到端打通一条最小链路），上线跑起来之后再优化和重构。技术栈选 LangGraph（延续学习主线，并为后续 per-paper 并行抽取的 map-reduce 留出空间）。

### 1.1 关于"用 LangGraph 是否过度设计"的诚实说明

这个需求本质上是一条**线性批处理 ETL**：拉取 → 过滤 → 逐篇抽取 → 汇编 → 投递，没有真正的 agentic loop。纯脚本也能完成 MVP。LangGraph 在这里真正赚到价值的地方有两个：(a) **逐篇核心贡献抽取的并行 fan-out（map-reduce）**，这是 LangGraph 的强项；(b) 节点边界带来的**重试 / 错误隔离 / 条件路由**（如"今日无相关论文"分支）。

结论：MVP 阶段用 LangGraph 把链路串成线性图即可，逐篇抽取先用串行循环；并行 fan-out 作为"按需复杂度"的优化项延后。这样既不偏离学习目标，也不在第一版引入不必要的复杂度。

---

## 2. 用户画像与使用场景

**目标用户**：关注 LLM agent / RL / agent harness 工程方向的研究者或工程师（即你本人 + 邮件名单上的少数同好），希望每天被动收到一份高信噪比的方向性日报，而非自己刷 arXiv。

**典型流程（全自动，无人值守）**：

1. VPS cron 在每日固定时刻触发 Agent（时刻需在 arXiv RSS 更新之后，见 §4.3）
2. Agent 拉取配置分类下当日的新论文作为候选池
3. 确定性过滤出与关键词集合相关的论文
4. LLM 逐篇抽取核心贡献（仅基于 abstract，不下载全文）
5. 汇编为日报（含 markdown 与纯文本两种形态）
6. 通过 ClawBot ilink 推送 + SMTP 群发给邮件名单
7. 落地保存当日核心贡献描述与已处理论文 ID（用于去重），不保存论文本体

---

## 3. 功能范围

### 3.1 核心能力

| 能力         | 描述                                                         | 形态               |
| ------------ | ------------------------------------------------------------ | ------------------ |
| 当日拉取     | 按配置的 arXiv 分类拉取当天新增论文（标题、作者、abstract、arXiv id、链接、分类） | 结构化候选列表     |
| 相关性过滤   | 基于关键词集合，确定性筛出 agent / RL / harness 相关论文     | 过滤后子集         |
| 核心贡献抽取 | LLM 读 abstract，输出该论文"做了什么、相比已有工作的核心贡献" | 每篇一段结构化摘要 |
| 日报汇编     | 将各篇贡献按主题/分类分组，拼装成一份日报                    | markdown + 纯文本  |
| 多渠道投递   | ClawBot ilink 推送 + SMTP 邮件群发                           | 推送成功/失败状态  |
| 去重         | 记录已处理 arXiv id，避免跨日重复（RSS 含"替换"论文）        | seen-id 集合       |

### 3.2 关键词与方向（待你提供最终清单，见 §4.4）

需覆盖三个方向：
- **agent**：agent, agentic, multi-agent, tool use / tool-calling, agent framework
- **RL**：reinforcement learning, RL, RLHF, RLVR, reward model, policy optimization
- **harness engineering**：这是个**新兴、非标准的术语**，在 arXiv 上没有干净的关键词或分类对应。它指模型外围的"脚手架/执行框架"工程（agent loop、context engineering、tool harness、scaffolding、evaluation harness 等）。需要用一组近义词来逼近，召回会比前两个方向更脏，需在过滤阶段重点调参。

### 3.3 投递内容形态

- **邮件**：HTML 或 markdown 渲染的完整日报（标题 + 链接 + 分组 + 每篇核心贡献）
- **微信 (ClawBot ilink)**：受限于 IM 形态，建议**纯文本精简版 + 可选附带完整 markdown/HTML 文件**（你提到原型改造后可传自定义信息和文件，正好用上）

### 3.4 持久化（极简）

- 仅保存：① 已处理论文 arXiv id（去重用）② 每篇核心贡献描述文本（按日期归档）
- **不保存**：PDF、abstract 原文之外的论文本体、向量库
- 选型建议：单文件 SQLite 或按日期分文件的 JSONL，二选一即可（MVP 用 JSONL 更省事）

---

## 4. 技术规格

### 4.1 技术栈

| 组件      | 选型                                                         | 备注                                                         |
| --------- | ------------------------------------------------------------ | ------------------------------------------------------------ |
| 编排框架  | LangGraph + LangChain                                        | 学习主线延续                                                 |
| LLM       | DeepSeek（`langchain-deepseek`）【假设，待确认】             | 成本低，适合逐篇抽取；注意 `reasoning_content` 在某些场景会触发 400，沿用 `extra_body={"thinking":{"type":"disabled"}}` 经验 |
| 数据获取  | arXiv RSS/Atom feed（主）+ arXiv search API（备/按需关键词检索） | 见 §4.3                                                      |
| feed 解析 | `feedparser` 或直接 `httpx` + XML 解析                       | RSS 为 Atom/RSS 格式                                         |
| 邮件      | SMTP（`smtplib` + `email`）【投递方式待确认】                | 见 §4.5                                                      |
| 微信推送  | 既有 ClawBot ilink 原型（改造）                              | 见 §4.6                                                      |
| 调度      | VPS cron（或 systemd timer）                                 | 单次进程，跑完即退                                           |
| 配置      | python-dotenv + 配置文件（关键词、分类、收件名单）           | 关键词/名单走配置而非硬编码                                  |
| 包管理    | pyproject.toml                                               | 与既有项目一致                                               |

### 4.2 数据获取策略：为什么用 RSS 而不是 search API（核心决策）

arXiv 官方与社区已确认：**search API 的 `submittedDate` 过滤不适合"当日新公告"场景**——处于 hold 的论文日期会错位，且 API 无 `announcedDate` 字段，无法可靠对应"今天公告的论文"。**当日新论文的正确数据源是按分类的 RSS/Atom feed**（等价于 `arxiv.org/list/<cat>/new`，每天美东午夜更新，2024 年已重写以提升准确性）。

因此：

- **主链路（当日拉取）**：订阅配置分类的 RSS/Atom feed，拿到当天的新增+替换条目作为候选池。
  - 当前 feed endpoint 形如 `https://rss.arxiv.org/rss/<category>` / `https://rss.arxiv.org/atom/<category>`，**实施时以 `info.arxiv.org/help/rss.html` 为准核对**（endpoint 近年有变动）。
- **备用 / 按需链路（关键词检索优化）**：search API（`export.arxiv.org/api/query`，`search_query` + `sortBy=submittedDate`）用于**跨语料关键词检索**或补召回，但不作为"当日"的可靠唯一来源。
- 这天然形成一个 **Strategy pattern**：`PaperSource` 抽象接口，`RssDailySource`（默认）/ `ApiSearchSource`（备用）可替换。延续你 paper_digest 既有设计，符合"按需复杂度"。

> 礼貌爬取：arXiv 要求请求间隔 ≥3 秒、带自定义 User-Agent。逐分类拉取时务必限速。

### 4.3 时序约束（容易踩坑）

- arXiv RSS **每天美东午夜（EST/EDT）更新**。
- cron 触发时刻必须在更新**之后**，并考虑 VPS 时区与美东的时差。【VPS 时区与期望投递时刻待确认，见 §待确认】
- "当日"的定义建议锚定到 **arXiv 的公告日**（即 feed 内容），而非 VPS 本地日历日，避免时区导致漏抓/重抓。

### 4.4 关键词检索优化（明确标注为待定/延后）

你已说明"检索优化技术待定"。按风险排序的演进路径（MVP 先用最简单的）：

1. **MVP**：标题+abstract 上的**确定性关键词/正则匹配**（大小写不敏感、词边界处理）。快、可解释、零额外成本。
2. **优化项 A**：关键词权重 + 命中数阈值，降低 harness 方向的噪声。
3. **优化项 B**：embedding 相似度对方向描述打分（语义召回），或 LLM 二分类"是否相关"（成本换精度）。
4. 以上均为"按需复杂度"，**MVP 不实现 2/3**。过滤逻辑保持纯函数、可单测，与 LLM 解耦。

### 4.5 邮件投递【方式待确认】

- 默认【假设】：SMTP 群发（如 Gmail App Password / 自有域名邮箱 / SendGrid 等事务邮件服务）。
- 收件名单走配置文件，支持多人。
- 需你确认：用哪个发信通道、是否已有可用凭据、是否担心进垃圾箱（影响是否需要事务邮件服务而非裸 SMTP）。

### 4.6 微信投递（ClawBot ilink）

- 复用你既有的 ilink 原型，封装为统一的 `Notifier` 接口（与邮件 `Notifier` 同构）。
- 需要明确原型的输入契约：接收纯文本？接收文件路径？两者皆可？（见 §待确认）
- 投递失败应隔离：一个渠道失败不阻塞另一个渠道；记录各渠道投递状态。

### 4.7 LLM 抽取规格

- **输入仅为 abstract**（不下载 PDF，符合"无论文保存需求"，也大幅降成本/延时）。
- 输出结构化：每篇产出 `{arxiv_id, title, link, categories, core_contribution}`，`core_contribution` 为 1–3 句中文核心贡献描述。【输出语言：中文，待确认】
- 用 structured output / Pydantic 约束，便于汇编与落地。
- **成本随当日相关论文数线性增长** → 这是把过滤做好的直接动机。建议设当日处理上限（如 top-N，超出则按相关性截断），防止某天爆量导致成本/时长失控。【上限值待确认】

---

## 5. LangGraph 架构设计

### 5.1 节点与边（MVP 线性图）

```
START
  → fetch_papers        # RSS 拉取配置分类的当日候选池
  → dedup_papers        # 剔除已处理 arxiv_id（读 seen-id 存储）
  → filter_papers       # 确定性关键词过滤 + top-N 截断
  → [conditional edge]  # 空结果分支
      ├─ 有相关论文 → summarize_papers   # 逐篇 LLM 抽取核心贡献（MVP 串行）
      └─ 无相关论文 → assemble_report（生成"今日无相关更新"占位日报，或跳过投递，按 §待确认）
  → assemble_report     # 分组拼装 markdown + 纯文本
  → deliver             # 邮件 + ilink 并行/独立投递
  → persist             # 落地核心贡献 + 更新 seen-id
  → END
```

### 5.2 State 设计

```python
class DigestState(TypedDict):
    run_date: str                    # 锚定 arXiv 公告日
    raw_candidates: list[Paper]      # fetch 产出
    filtered_papers: list[Paper]     # filter 产出
    summaries: list[PaperSummary]    # summarize 产出（核心贡献）
    report_markdown: str
    report_plaintext: str
    delivery_status: dict            # {"email": ok/err, "ilink": ok/err}
```

- 各阶段输出**分通道存放**（不混在一个 list 里覆盖），便于调试与重试。
- 逐篇抽取若走并行 fan-out（优化项），`summaries` 用累加 reducer（`operator.add` 或自定义 dict-merge），契合你在 KagglerAssistant 里 `analysis_cache` 的 reducer 经验。

### 5.3 与 LangGraph 学习目标的对应

| 机制                      | 落地点                                                       |
| ------------------------- | ------------------------------------------------------------ |
| Graph 构建 / 条件边       | 上述节点图 + "空结果"分支                                    |
| Tool calling              | arXiv 拉取、邮件、ilink 可封装为 tool（或保持为纯节点函数，二选一） |
| Structured output         | 核心贡献抽取的 Pydantic 约束                                 |
| （延后）Map-reduce / 并行 | `summarize_papers` 的 per-paper fan-out（Send API）          |
| （延后）重试 / 错误处理   | 单篇抽取失败不拖垮整批                                       |

---

## 6. 项目结构（建议）

```
paper-daily/
├── main.py                  # 入口：构图、compile、run 一次
├── src/
│   └── digest/
│       ├── __init__.py
│       ├── graph.py         # 组装 graph，compile，暴露 run()
│       ├── state.py         # DigestState
│       ├── nodes.py         # fetch / dedup / filter / summarize / assemble / deliver / persist
│       ├── edges.py         # 空结果等条件路由
│       ├── sources.py       # PaperSource 抽象 + RssDailySource / ApiSearchSource（Strategy）
│       ├── filters.py       # 纯函数关键词过滤（可单测）
│       ├── summarizer.py    # LLM 核心贡献抽取
│       ├── notifiers.py     # Notifier 抽象 + EmailNotifier / IlinkNotifier
│       ├── store.py         # seen-id + 核心贡献归档（SQLite/JSONL）
│       └── schemas.py       # Paper / PaperSummary / 配置模型（Pydantic）
├── config/
│   ├── settings.py          # env、LLM 工厂、SMTP/ilink 配置注入
│   ├── keywords.yaml        # 关键词集合（agent / RL / harness 三组）
│   ├── categories.yaml      # 订阅的 arXiv 分类
│   └── recipients.yaml      # 邮件名单
├── tests/
│   ├── test_filters.py      # 过滤纯函数单测（含 harness 噪声样例）
│   ├── test_sources.py      # feed 解析（用本地样例 XML，不打网络）
│   └── test_graph.py        # 图流转（mock LLM/网络）
├── deploy/
│   ├── crontab.example
│   └── run.sh               # cron 调用入口（含日志重定向）
├── .env.example
├── pyproject.toml
└── README.md
```

### 架构约束

- 关键词、分类、收件名单**全部走配置文件**，不硬编码。
- `PaperSource` / `Notifier` 用抽象接口，方便后续加源/加渠道（Telegram 等）。
- 过滤、解析等纯函数与图运行时解耦，可独立单测且不打真实网络。
- LLM 实例、SMTP、ilink 凭据经 `config/settings.py` 注入。

---

## 7. 明确不做的事情（首版）

- ❌ 下载/保存 PDF 或论文全文（仅用 abstract）
- ❌ 向量库 / RAG / 跨日语义检索
- ❌ embedding / LLM 相关性打分（过滤优化项，延后）
- ❌ 并行 fan-out 抽取（先串行，按需再上）
- ❌ Web UI / API / 管理后台
- ❌ 多源聚合（Semantic Scholar、bioRxiv 等）
- ❌ 个性化（按收件人定制不同关键词）
- ❌ 失败重投的复杂重试编排（首版记录失败即可）

---

## 8. 验收标准

### 8.1 功能验收

1. 在 VPS 上手动触发一次，能拉取到当日候选论文且数量合理（与 `arxiv.org/list/<cat>/new` 对得上）
2. 过滤后仅保留 agent/RL/harness 相关论文，无关论文被剔除（用当天实际数据人工抽查）
3. 每篇输出一段准确、简洁的中文核心贡献，未出现明显幻觉或与 abstract 不符
4. 邮件名单全员收到日报，渲染正常、链接可点
5. 微信 ClawBot 收到精简版（及可选附件）
6. 重复运行同一天不会重复投递已处理论文（去重生效）
7. 当日无相关论文时，按既定策略（占位日报 / 静默跳过）正确处理，不报错

### 8.2 部署验收

1. cron / systemd timer 配置后，次日自动触发并完成全链路
2. 触发时刻在 arXiv RSS 更新之后，无因时序导致的漏抓
3. 单渠道投递失败不影响另一渠道；失败有日志
4. 进程跑完即退，无残留；日志可定位每一步

### 8.3 工程验收

1. 关键词/分类/名单改配置即可生效，无需改代码
2. 过滤逻辑有独立单测（含 harness 方向的噪声样例）
3. feed 解析有基于本地样例 XML 的单测，不依赖真实网络
4. 更换 LLM / 邮件通道无需改图逻辑

---

## 9. 里程碑（风险排序，先打通 vertical slice）

| 阶段                        | 内容                                                         | 产出               |
| --------------------------- | ------------------------------------------------------------ | ------------------ |
| **S0 端到端最小切片**       | 单一分类 RSS 拉取 → 简单关键词过滤 → 串行抽取 1–3 篇 → 仅打印到 stdout | 链路打通、跑得起来 |
| **S1 投递接通**             | 接上 SMTP 与 ilink，先发给你自己一个邮箱 + 你的微信          | 真·收到日报        |
| **S2 多分类 + 去重 + 落地** | 扩到全部目标分类，加 seen-id 去重与核心贡献归档              | 可日常使用         |
| **S3 上 VPS 部署**          | cron/systemd、时区校准、日志、`.env` 落位                    | 无人值守每日运行   |
| **S4（部署后再做）优化**    | 过滤优化（阈值/语义）、并行 fan-out、空结果策略打磨、邮件防垃圾箱 | 提质               |

> S0–S3 即"尽快可用"目标；S4 是上线后迭代。每个阶段都建议作为一个独立的 Claude Code 任务简报交付（背景 + 需求 + 锁定决策 + 验收清单），plan-first 再执行。

---

## 10. 待确认（实施前需你拍板的开放问题）

按对 MVP 的阻塞程度排序：

1. **arXiv 分类**：要订阅哪些？候选：`cs.AI` `cs.LG` `cs.CL` `cs.MA`（多智能体）`cs.SE`（软件工程，对 harness 方向）`stat.ML`。给一个最终清单。
2. **ClawBot ilink 输入契约**：原型改造后接收纯文本、文件、还是两者皆可？这决定微信侧投递什么形态。
3. **邮件发信通道**：用哪个？（自有域名邮箱 SMTP / Gmail App Password / SendGrid 等事务邮件服务）是否已有可用凭据？是否在意进垃圾箱？
4. **VPS 时区 + 期望投递时刻**：每天几点收到？VPS 在什么时区？（需换算到 arXiv 美东午夜更新之后）
5. **LLM**：确认用 DeepSeek 吗？（`deepseek-v4-flash` 抽取够用且便宜）有无单日成本上限担忧？
6. **当日处理上限 N**：相关论文很多时截断到前 N 篇？N 取多少？按什么排序截断（相关性/时间）？
7. **关键词最终清单**：三个方向（agent / RL / harness）各自的关键词，是否采用 §3.2 的种子列表为起点？是否要我先给一版可直接用的 `keywords.yaml`？
8. **核心贡献语言**：日报正文用中文吗？（你的偏好是中文行文，此处确认默认中文）
9. **空结果日策略**：当天没有相关论文时——发"今日无更新"占位日报，还是静默跳过不投递？
10. **代号**：项目正式命名？（暂用 `paper_daily`）

---

*确认以上 10 项后（尤其 1–6），即可把本 PRD 连同逐阶段任务简报交给 Claude Code 从 S0 开始实施。*