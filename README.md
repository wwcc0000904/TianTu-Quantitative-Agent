# 天途量化投研AI系统

> 基于 6 Agent 协作的 A 股智能投研系统，覆盖数据采集、舆论监控、技术分析、多因子策略、风控评估、信号生成全链路。

---

## 核心亮点

- **6 Agent 协作架构** — 数据、舆论、分析、策略、风控、执行六环节自动串联
- **Bloomberg 终端风格 UI** — 深蓝底色 + 电光蓝点缀，ECharts K 线图 + MACD 副图
- **多因子量化模型** — 成长/质量/技术/情绪四因子加权评分，信号可解释
- **全链路 Mock 兜底** — 无 API Key 也能跑完全流程，开发调试零门槛
- **实时舆论监控** — 东方财富 + 淘股吧双源爬虫 + DeepSeek 情感分析

---

## 架构总览

```
┌──────────────────────────────────────────────────────┐
│                  DAG 图编排器（自研）                   │
│         拓扑排序 · 并行执行 · 错误恢复 · 状态持久化       │
└──────────────────────────────────────────────────────┘
                            │
      ┌─────────────┬───────┴───────┬─────────────┐
      ▼             ▼               ▼             ▼
┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐
│ DataAgent │ │OpinionAgent│ │Analysis   │ │ Strategy  │
│           │ │           │ │  Agent    │ │   Agent   │
│ tushare   │ │ 东方财富  │ │ K线形态   │ │ 多因子    │
│ 龙虎榜    │ │ 淘股吧    │ │ MACD/KDJ  │ │ 回测引擎  │
│ 财务报表  │ │ DeepSeek  │ │ 量价分析  │ │ 信号生成  │
└─────┬─────┘ └─────┬─────┘ └─────┬─────┘ └─────┬─────┘
      └─────────────┴──────┬──────┴─────────────┘
                           ▼
                  ┌────────────────┐
                  │   RiskAgent    │  →  ExecutionAgent
                  │ 动态止损/仓位  │      信号确认/订单
                  │ 黑天鹅检测     │
                  └────────────────┘
```

---

## 技术栈

| 层级 | 技术 |
|------|------|
| 前端 | Vue 3 (CDN) + ECharts 5 + 原生 CSS |
| 后端 | Flask + 多线程 |
| Agent 框架 | 自研 DAG 编排器（拓扑排序 + 并行调度） |
| 数据源 | tushare Pro + 东方财富 API + 淘股吧爬虫 |
| LLM | DeepSeek API（OpenAI 兼容） |
| 技术指标 | pandas 原生实现（MACD/KDJ/RSI/BOLL） |
| 存储 | SQLite (WAL) + 文件缓存 |
| 回测 | 自研事件驱动引擎（手续费/印花税/仓位限制） |

---

## 前端功能（9 个页面）

| 页面 | 功能 |
|------|------|
| 总览 | Agent 时间线状态、统计卡片、运行日志（终端风格）、最新信号 |
| 信号中心 | 交易信号列表、AI 研报分析（DeepSeek） |
| 舆论监控 | 热门股票排行、情绪标签、舆论预警 |
| 市场扫描 | 全市场行情表、技术形态信号、MACD/KDJ/RSI/BOLL 指标信号 |
| 热门板块 | 行业涨幅排名、板块内个股明细（龙头/中军/先锋） |
| 账户持仓 | 资产概览、持仓明细、盈亏计算 |
| 市场全貌 | 涨跌停统计、指数走势、涨跌家数、成交额趋势、TOP20 成交量 |
| 重点关注 | 自选股管理、个股深度分析（支撑/阻力/可操作点位）、ECharts K 线图 |
| 回测分析 | 5 年模拟回测、净值曲线、夏普/回撤/胜率等核心指标 |

---

## 快速开始

```bash
# 安装依赖
pip3 install -r requirements.txt

# 配置
cp .env.example .env
# 编辑 .env 填入 TUSHARE_TOKEN 和 DEEPSEEK_API_KEY

# 启动
python3 app.py

# 访问
open http://localhost:8888
```

> 无 API Key 也能运行，系统会自动使用 Mock 数据。

---

## 项目结构

```
TianTu-Quantitative-Agent/
├── app.py                    # Flask API 服务（15 个接口）
├── requirements.txt          # 9 个依赖
├── .env                      # API Keys（不提交）
├── core/                     # 核心框架
│   ├── types.py              # 枚举 + 数据类
│   ├── state_machine.py      # 状态机
│   ├── context_bus.py        # 上下文总线（Pub/Sub）
│   ├── agent_registry.py     # Agent 注册表
│   └── dag_pipeline.py       # DAG 编排器
├── agents/                   # 6 个 Agent
│   ├── base_agent.py         # 抽象基类
│   ├── data_agent/           # 数据采集（tushare）
│   ├── opinion_agent/        # 舆论监控（爬虫 + LLM）
│   ├── analysis_agent/       # 技术分析（K线/指标）
│   ├── strategy_agent/       # 多因子策略 + 回测
│   ├── risk_agent/           # 风控评估
│   ├── execution_agent/      # 信号执行
│   └── account_agent.py      # 账户持仓管理
├── services/
│   └── market_service.py     # 市场全貌 + 个股分析
├── pipelines/
│   └── daily_pipeline.py     # 每日全流程管道
├── llm/
│   └── deepseek_client.py    # DeepSeek API 客户端
├── storage/
│   ├── db.py                 # SQLite 连接管理
│   └── schema.py             # 13 张表定义
└── web/
    └── index.html            # 前端 SPA（Vue 3 + ECharts）
```

---

## 开发路线

- [x] Phase 0: 核心框架 + tushare 数据采集
- [x] Phase 1: 6 Agent MVP + 爬虫 + Flask API + Vue 3 仪表盘
- [x] Phase 1.5: Bloomberg 终端风格 UI 重构 + ECharts K 线图
- [ ] Phase 2: 五因子模型完善 + 5 年回测引擎优化
- [ ] Phase 3: DeepSeek 自然语言交互
- [ ] Phase 4: APScheduler 定时调度 + 交易记忆系统
- [ ] Phase 5: 券商 API 对接（模拟/实盘）

---

## License

MIT
