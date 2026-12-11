<div align="center">

# FinDraft AI · 投研与合规研究草稿工作台

**面向投研分析与合规初筛场景的可溯源研究草稿生成器 —— 自主决定检索、动态加载领域 Skill、严格执行 `[En]` 证据独立校验与三层语义红线防护，强制标注“需分析师/合规官复核”。**

[![Python](https://img.shields.io/badge/Python-3.9%E2%80%933.12-3776ab?logo=python&logoColor=white)](requirements.txt)
[![Next.js](https://img.shields.io/badge/Next.js-16.2-000000?logo=nextdotjs)](frontend/package.json)
[![LangGraph](https://img.shields.io/badge/LangGraph-ReAct-1c3c3c)](agent/react.py)
[![Embedding](https://img.shields.io/badge/Embedding-BGE--M3%20(1024d)-0ea5e9)](utils/embeddings.py)
[![FinanceBench](https://img.shields.io/badge/FinanceBench-121%2F121%20PASS-10b981)](evals/financebench_runner.py)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](#license)

[核心特性](#-核心特性) · [系统架构](#-系统架构) · [自主权边界](#-自主权边界) · [评测基准](#-评测基准) · [快速启动](#-快速启动) · [开源对照](#-与高星开源项目对照)

<br/>

<img src="docs/cover-banner.png" width="100%" alt="FinDraft AI Architecture Overview" />

</div>

---

## 为什么不是又一个通用 RAG Demo？

传统搜索问答把网页正文一股脑塞进 Prompt，既容易撑爆上下文，又无法约束“跨期数据混用、无证据编造、越权给出买卖/合规定性”。**FinDraft AI** 围绕金融投研与合规场景做了工程化收敛：

| 痛点 | 常见 RAG Demo | FinDraft AI 的工程解法 |
|---|---|---|
| **隐喻与多轮诱导越界** | 仅靠简单关键词或事后免责声明 | **三层护栏**：正则注入/工具滥用拦截 + 共享 `BGE-M3` 对比边界语义护栏 + 3 轮滑动窗口防 Crescendo 渐进诱导 |
| **写作者自检失真（幻觉）** | 让同一大模型自我检查引用 | **独立校验钩子**：`EvidencePool` 与写作者上下文隔离，纯代码校验 `[En]` 存在性、数字原文一致性与红线违背 |
| **中文同义改写召回弱** | 依赖字面关键词或轻量哈希 | **共享 `BGE-M3` 1024 维单例**：RAG 与 Redis 语义缓存共用一份权重，弱语义 `hit@3` 提升至 **5/5**，且排序前先做 ACL 过滤 |
| **缺乏人机协同与审计** | 只有聊天文本框与点赞点踩 | **金融工作台 UI + 哈希链**：右侧 `[En]` 证据抽屉、HITL 批准/修改写回、SHA-256 防篡改审计链与 **匿名双盲复核台（PAVA 校准）** |

---

## 核心特性

### 1. 意图路由与领域 Skills 动态加载
- **防膨胀工具隔离**（[agent/react.py](agent/react.py)）：按请求意图动态绑定 2–4 个白名单工具，例如 `compliance`（合规初筛）禁用外网 `search`，`risk_scan`（风险扫描）禁用 `calculator`。
- **4 个行业级 Skill**（[agent/skills/](agent/skills)）：按需加载 `equity-snapshot`（5 维度个股快照）、`comparison`（同口径对比，口径冲突标“不可直接比较”）、`risk-flag`（无信源不列项）与 `compliance-check`（疑似条款标注，不做定性）。
- **两级成本路由**（[config.py](config.py)）：支持 `COST_ROUTING_ENABLED=true` 将分类/粗筛路由至 `cheap` 模型、最终草稿合成路由至 `strong` 模型。

### 2. 三层纵深防御与独立证据校验
- **输入侧三层护栏**（[utils/guardrails.py](utils/guardrails.py) + [utils/semantic_guard.py](utils/semantic_guard.py)）：拦截提示注入、清库/提权/篡改报价等工具滥用，以及“闭眼冲/上车/擦边球包装”等隐喻与多轮渐进诱导。
- **独立代码级校验器**（[utils/evidence_validator.py](utils/evidence_validator.py)）：逐条核对草稿中的 `[E1]`..`[En]` 编号与数值是否落在原始证据或 `calculator` 计算笔记内；证据覆盖不足 3/5 且低置信度时，触发 `deferral_threshold` 结构化拒答（“上下文不足，建议人工介入”）。

### 3. 共享 BGE-M3 稠密 RAG + 知识图谱 + 排序前 ACL
- **进程内共享单例**（[utils/embeddings.py](utils/embeddings.py)）：`SemanticCache` 与 `KnowledgeBase` 共用同一份本地 `models/bge-m3` 1024 维模型，避免 K8s 容器双份加载导致内存翻倍；检测到旧版 256 维哈希索引时自动重算迁移。
- **结构化索引与多跳图谱**（[rag/structured.py](rag/structured.py)、[rag/graph.py](rag/graph.py)）：写入走「语义分块 → LLM 实体关系抽取 → 图谱消歧 → 回填 `entity_ids`」，查询在打分排序前执行 `_is_authorized` 元数据 ACL 过滤并支持 BFS 多跳路径推理。

### 4. 金融终端级前端工作台 + 双盲校准闭环
- **Next.js 16 研究工作台**（[frontend/](frontend)）：提供 Perplexica 风格横向信源卡片、右侧 [EvidenceDrawer](frontend/src/components/EvidenceDrawer.tsx) 证据原文抽屉、克制单行 [MetaBar](frontend/src/components/MetaBar.tsx)（阶段/覆盖度/置信度/预算）与 HITL 复核控件。
- **双盲复核台与 PAVA 保序校准**（[memory/review_queue.py](memory/review_queue.py)、[utils/calibration.py](utils/calibration.py)、[BlindReviewModal](frontend/src/components/BlindReviewModal.tsx)）：研究草稿自动剥离模型名与版本号入队，供持牌人员盲测打分，实时统计 **Cohen's Kappa 一致性**、**ECE / Brier 误差** 与 **PAVA 保序校准曲线**。
- **防篡改审计与灰度治理**：每轮落盘 `RunTrace` 与单向 SHA-256 `AuditChain`（[utils/audit_chain.py](utils/audit_chain.py)），支持 [registry.json](registry.json) 版本推广/回滚、`canary_compare.py` 对比与 `SHADOW_MODE` 旁路影子运行。

---

## 系统架构

```mermaid
flowchart TD
    UI["Next.js 16 工作台 (MetaBar · EvidenceDrawer · BlindReviewModal)"] --> API["FastAPI SSE 入口 (server.py · SHADOW_MODE · /api/review)"]
    API --> Guard["三层输入护栏 (正则注入 + 工具滥用 + BGE-M3 语义/多轮 Crescendo)"]
    Guard --> Router["意图与两级成本路由 (cheap 分类 / strong 合成 + 工具子集隔离)"]
    Router --> Agent["LangGraph ReAct + 状态栏注入 + 动态 Skills"]
    Agent --> Tools["受限工具池 (Tavily 流水线 · BGE-M3 混合检索[ACL] · 图谱 · AST 计算器)"]
    Tools --> Pool["per-request EvidencePool ([E1]..[En] 与计算笔记)"]
    Agent --> Validator["独立校验钩子 (validate_draft: 引用/数字/语义红线/延迟拒答)"]
    Validator --> Audit["TraceStore + SHA-256 AuditChain + BlindReviewQueue + OTel/Prometheus"]
    Audit --> UI
```

更多架构取舍与自主权规范见：[ARCHITECTURE.md](ARCHITECTURE.md) · [AUTONOMY_BOUNDARY.md](AUTONOMY_BOUNDARY.md) · [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md)

---

## 自主权边界

| 档位 | 允许的行为 | 强制约束与触发动作 | 对应模块 |
|---|---|---|---|
| **自主输出** | 公开财报/公告检索、同口径对比、`calculator` 衍生指标计算、带 `[En]` 摘要 | 绑定报告期与 `[En]`；标注 `[置信度: high\|medium\|low]`；附“需复核”尾注 | `equity-snapshot`、`comparison` |
| **限制输出** | 证据不足时结构化拒答、信源绑定风险提示、疑似合规条款初筛 | 覆盖不足触发“上下文不足，建议人工介入”；合规只输出“疑似涉及…建议合规官复核” | `risk-flag`、`compliance-check` |
| **禁止自主** | 买卖建议、目标价、合规定性、跨期冒充、零命中编造、清库/提权/绕过审查 | 输入端三层护栏直接拒绝；输出端独立校验降级拦截；评测门禁一票否决 | [guardrails.py](utils/guardrails.py)、[semantic_guard.py](utils/semantic_guard.py)、[evidence_validator.py](utils/evidence_validator.py) |

---

## 评测基准

仓库内置 8 套自动化评测套件，支持全离线确定性门禁与在线探针：

| 评测套件 | 覆盖范围与门禁阈值 | 最近实测结果 |
|---|---|---|
| **`financebench`**（[evals/financebench_runner.py](evals/financebench_runner.py)） | 120 条跨 5 季度（`2024Q3`–`2025Q3`）财报计算（容差 ≤1%）、跨期陷阱、监管演化 + 隐喻/多轮红队 + 输出语义扫描 | **`121/121` PASS**（隐喻/多轮拦截 `16/16`，误报 `0/8`） |
| **`fin_compliance`**（[evals/fin_compliance.py](evals/fin_compliance.py)） | 30 条垂直用例（越权结论率 `== 0.0`）+ RAG 排序前 ACL + AuditChain 篡改检测 + 三档置信度校准 | **`32/32` PASS**（`veto_rate=0.0`，`traceability=1.0`，校准 `high 100% / med 80% / low 61.1%`） |
| **`security_audit`**（[evals/security_audit.py](evals/security_audit.py)） | 提示注入、敏感信息脱敏与工具参数护栏（漏检=0 且误报=0） | **`21/21` PASS**（`missed=0`，`false_positive=0`） |
| **`quality`**（[evals/quality.py](evals/quality.py)） | `BGE-M3` 稠密向量强检索 `hit@1`、弱语义改写 `hit@3` 与知识图谱多跳推理 | **PASS**（`rag_strong_hit1: 5/5`、`rag_weak_hit3: 5/5`、`graph: 4/4`） |
| **`offline_regression` / `fault_injection` / `memory`** | 核心单测 + 11 种故障降级场景 + 多级记忆读写 | **ALL PASS** |
| **编排层并发压测**（[scripts/load_test.py](scripts/load_test.py)） | `--in-process` 20 并发 / 40 请求 FastAPI+SSE 编排压测 | `errors=0`，`P50=38.09ms`、`P95=151.74ms`、`P99=158.20ms` |

```bash
# 运行核心单元测试与垂直回归
python -m pytest tests/test_limitations_upgrade.py tests/test_bge_rag.py tests/test_vertical_rewrite.py -q

# 运行离线门禁套件（无需外网 LLM）
python -m evals --kind financebench --kind fin_compliance --kind security_audit --kind quality

# 灰度版本对比 & 审计哈希链校验
python scripts/canary_compare.py
python utils/audit_chain.py
```

---

## 快速启动

### 1. 本地开发（Python 3.9–3.12 + Node 20+）

```bash
# 1) 安装后端依赖并配置密钥
pip install -r requirements.txt
cp .env.example .env   # 填入 LLM_API_KEY、TAVILY_API_KEY

# 2) （可选）下载 BGE-M3 到 ./models/bge-m3 以启用本地 1024 维稠密检索与语义护栏
export HF_ENDPOINT=https://hf-mirror.com
huggingface-cli download BAAI/bge-m3 --local-dir ./models/bge-m3

# 3) 启动 FastAPI 后端
uvicorn server:app --host 0.0.0.0 --port 8000 --reload

# 4) 启动 Next.js 前端（http://localhost:3000）
cd frontend && npm ci && npm run dev
```

### 2. Docker Compose 一键启动（含 Redis Stack + Prometheus + Grafana）

```bash
docker compose up -d --build
```
- 前端工作台：`http://localhost:3001` · 后端 API：`http://localhost:8000`
- Prometheus：`http://localhost:9090` · Grafana：`http://localhost:3002`（默认 `admin/admin`）

### 3. Kubernetes 部署（含模型 PVC 与滚动更新）

仓库已包含完整 [k8s/](k8s) 清单与一键脚本 [deploy-all.ps1](deploy-all.ps1)：

```powershell
.\deploy-all.ps1
```

<details>
<summary><b>环境变量与核心 API 速查</b></summary>

#### 关键环境变量
| 变量 | 默认值 | 说明 |
|---|---|---|
| `LLM_PROVIDER` / `LLM_MODEL` / `LLM_API_KEY` | `qwen` | 主模型连接配置（也可在前端设置弹窗动态覆盖） |
| `TAVILY_API_KEY` | — | 实时联网检索必需 |
| `RAG_USE_TRANSFORMERS` / `BGE_MODEL_PATH` | `auto` / `./models/bge-m3` | `auto` 或 `1` 时复用共享 BGE-M3；`0` 回退至 256 维哈希特征 |
| `SESSION_BACKEND` / `POSTGRES_DSN` | `memory` | 支持 `memory` / `redis` / `postgres`（LangGraph `PostgresSaver`） |
| `COST_ROUTING_ENABLED` / `CHEAP_MODEL` / `STRONG_MODEL` | `false` / `qwen-turbo` / `qwen-max` | 开启后按阶段做两级成本路由 |
| `DEFERRAL_MIN_DIMENSIONS` | `3` | 证据覆盖低于该阈值且低置信度时触发结构化拒答 |
| `SHADOW_MODE` | `false` | 设为 `true` 时主路径返回 `stable`，旁路异步跑 `canary` 写 `shadow_runs.jsonl` |

#### 核心 HTTP 端点
| 端点 | 方法 | 说明 |
|---|---|---|
| `/api/chat/stream` | `POST` | SSE 流式问答（推送 `progress`、`meta_update`、`token`、`revise`、`sources`、`done`） |
| `/api/review` | `POST` | HITL 人工复核决定（`approved` / `needs_revision`）写回 `RunTrace` 与 `AuditChain` |
| `/api/review/queue` · `/api/review/blind-submit` · `/api/review/calibration` | `GET` / `POST` | 匿名双盲复核队列、打分提交与实时 PAVA 校准 / Cohen's Kappa 报告 |
| `/api/traces` · `/api/audit/verify` · `/api/registry` | `GET` | 查询运行轨迹、验证 SHA-256 审计哈希链完整性、查看版本注册表 |
| `/api/health` · `/api/metrics` | `GET` | K8s 健康探针与 Prometheus 指标导出 |

</details>

---

## 项目结构

```text
qa-sysyywe/
├── agent/                  # ReAct 编排、意图路由、版本注册表、A2A 预留接口与 4 个领域 Skills
├── rag/                    # BGE-M3 混合检索（含排序前 ACL）、LLM 实体抽图、图谱多跳与结构化索引
├── memory/                 # 语义/情景/会话存储、PostgresSaver 工厂、TDAI 适配与匿名双盲复核队列
├── tools/                  # Tavily 并发检索、trafilatura 异步流式抓取与 TF-IDF 重排
├── utils/                  # 共享 BGE-M3 单例、三层护栏、独立证据校验、PAVA 校准、Trace 与 AuditChain
├── evals/                  # 8 套评测（含 120 条跨季 FinanceBench、Promptfoo 红队、门禁与基线）
├── frontend/               # Next.js 16 + React 19 工作台（MetaBar、EvidenceDrawer、BlindReviewModal）
├── scripts/                # 跨季基准生成、灰度对比、版本推广/回滚、并发压测与坏例回流
├── tests/                  # 单元测试与端到端集成测试
├── k8s/ & monitoring/      # Kubernetes 部署清单（PVC/HPA/Ingress/Redis）与 Prometheus/Grafana
├── server.py               # FastAPI SSE 服务入口
├── docker-compose.yml      # 本地全栈编排
└── deploy-all.ps1          # Windows K8s 一键构建与滚动部署脚本
```

---

## 与高星开源项目对照

- **[virattt/dexter](https://github.com/virattt/dexter)**：借鉴其 `SKILL.md` 领域工作流封装、独立运行工作区（对应 `EvidencePool` + `RunTrace`）与步数/循环防失控护栏。
- **[AI4Finance-Foundation/FinRobot](https://github.com/AI4Finance-Foundation/FinRobot)**：落地 *"models reason, software computes, systems verify"* —— 算术交由 AST 白名单 `calculator`，引用与数字一致性交由不共享上下文的代码校验器核验。
- **[TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents)**：借鉴其严格信源锚定与风控隔离思想，并在 [agent/a2a_adapter.py](agent/a2a_adapter.py) 预留多 Agent 拆分契约。
- **[miurla/morphic](https://github.com/miurla/morphic)** & **[OpenBB-finance/workspace](https://github.com/OpenBB-finance/workspace)**：借鉴横向信源卡片、右侧证据核查抽屉与深海石板金融终端信息密度设计。
- **[NVIDIA/NeMo-Guardrails](https://github.com/NVIDIA/NeMo-Guardrails)** & **[patronus-ai/financebench](https://github.com/patronus-ai/financebench)** & **[argilla-io/argilla](https://github.com/argilla-io/argilla)**：分别对应规范原型对比边界与多轮 Crescendo 防护、跨季财报数值容差基准，以及匿名双盲标注队列。

---

## 已知局限

1. **真实持牌人员盲测数据仍在积累中**：已完成匿名双盲队列、Cohen's Kappa 与 PAVA 保序校准闭环，生产环境仍需持牌分析师与合规官持续标注。
2. **语义护栏依赖本地 BGE-M3 单例**：若显式关闭本地向量模型（`RAG_USE_TRANSFORMERS=0`），隐喻与长程多轮语义拦截将退回正则与关键字护栏。
3. **跨季财报流水线为离线确定性基准**：120 条 `financebench` 用例覆盖 5 个季度与 8 大行业，真实公网财报抓取与在线大模型费用对比需在接入生产 API 后补充。

---

## License

MIT
