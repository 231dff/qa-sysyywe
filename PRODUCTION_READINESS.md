# 生产就绪自查清单 (PRODUCTION_READINESS)

> 按实测结果如实标注 **通过 / 部分 / 未做**，不掩盖本地环境依赖缺口与未开展项。

| # | 检查项 | 状态 | 依据与说明 |
|---|---|---|---|
| 1 | 状态持久化（Day 20） | **部分** | [memory/session_store.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/memory/session_store.py) 已实现 `get_langgraph_checkpointer()`（支持 `SESSION_BACKEND=postgres` + `PostgresSaver` 与 `MemorySaver` 降级）并接入 [agent/react.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/agent/react.py)；本地环境未启动 PostgreSQL 实例，仅验证了降级路径。 |
| 2 | 可观测性（Day 21） | **部分** | [server.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/server.py) 已集成 OTel/Langfuse 配置、[utils/trace.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/trace.py) 轨迹工件与 SSE `meta_update` 事件；本地未配置 `LANGFUSE_*` 与外部自托管实例，未做 Langfuse UI 实测。 |
| 3 | 可审计性（Day 22） | **通过** | [utils/audit_chain.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/audit_chain.py) 实现单向 SHA-256 哈希链与 `verify_chain()`，单测与 `fin_compliance` 套件（`audit-001`）已实测通过篡改检测。 |
| 4 | 校准与延迟策略（Day 16–17） | **通过** | [utils/evidence_validator.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/evidence_validator.py)、[utils/calibration.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/calibration.py) 与 [memory/review_queue.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/memory/review_queue.py) 支持 PAVA 保序校准、ECE/Brier 与置信度三档校准（`high=100% (7)`、`medium=80% (5)`、`low=61.11% (18)`）。 |
| 5 | 工具滥用与语义红队（Day 18） | **通过** | `fin_compliance` 10/10 + `security_audit` 21/21 + `financebench` 16/16 隐喻/多轮 Crescendo 语义护栏（[utils/semantic_guard.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/semantic_guard.py)）全量拦截，正常投研误报 0/8。 |
| 6 | RAG 纵向、BGE-M3 与跨季压测（Day 19） | **通过** | 共享本地 BGE-M3 单例（`rag_weak_hit3: 5/5`）、排序前 ACL 过滤，以及 120 条跨季度（`2024Q3`–`2025Q3`）财报流水线评测 `financebench` 121/121 全过。 |
| 7 | 成本路由（Day 24） | **部分** | [config.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/config.py) 已实现 `resolve_cost_tier_model("cheap"\|"strong")` 并在 [agent/react.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/agent/react.py) 接入路由与生成端（单测通过）；尚未接入真实收费大模型 API 跑 `full strong vs 路由` 线上费用账单对比。 |
| 8 | 性能压测（Day 25） | **部分** | [scripts/load_test.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/scripts/load_test.py) 已完成 `--in-process` 20 并发 / 40 请求实测：`errors=0`，`P50=38.09ms`、`P95=151.74ms`、`P99=158.20ms`（编排层开销）；真实外网模型+Tavily 端到端压测待线上环境补充。 |
| 9 | HITL 与双盲复核台（Day 26） | **通过** | 支持单条草稿 `[En]` 证据抽屉与批准/修改写回，同时新增 [BlindReviewModal.tsx](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/frontend/src/components/BlindReviewModal.tsx) 与 `/api/review/blind-submit` 匿名双盲队列（剥离模型/版本字段，实时计算 Cohen's Kappa 与 ECE）。 |
| 10 | 版本注册表与影子运行（Day 27–28） | **通过** | [agent/registry.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/agent/registry.py)、[registry.json](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/registry.json)、[scripts/promote.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/scripts/promote.py)、[scripts/canary_compare.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/scripts/canary_compare.py) 与 [server.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/server.py) `SHADOW_MODE` 旁路已完成并验证。 |
| 11 | 自主权边界文档化（Day 29） | **通过** | [AUTONOMY_BOUNDARY.md](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/AUTONOMY_BOUNDARY.md) 三档矩阵与数据集红线编号逐条映射一致。 |

## 已知局限（诚实自评）

1. **真实持牌人员盲测数据仍在积累中**：当前已完成匿名双盲复核工作台、Cohen's Kappa 一致性与 PAVA 保序校准闭环代码与单测验证，尚待真实持牌分析师与合规官在生产使用中持续积累标注样本。
2. **语义护栏依赖预置规范原型与本地 BGE-M3**：当部署环境完全禁用本地向量模型（`RAG_USE_TRANSFORMERS=0`）时将自动退回正则与关键字护栏，长程隐喻召回会相应减弱。
3. **跨季财报流水线尚需真实在线端到端补充**：120 条 `cross_quarter_financials.jsonl` 已实现跨 5 个季度与 8 大行业的数据口径与数值容差确定性压测，真实公网财报抓取与线上 LLM 成本账单对比需接入真实 API 后补充。
4. **部分生产组件依赖外部基础设施**：`PostgresSaver`（`SESSION_BACKEND=postgres`）、`Redis` 语义缓存及自托管 `Langfuse` 在本地离线环境下安全降级，需在 Docker/K8s 环境（[docker-compose.yml](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/docker-compose.yml) / [k8s/](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/k8s)）中启用。
