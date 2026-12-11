# 架构设计与技术取舍 (ARCHITECTURE)

## 1. 定位与边界

本项目已从通用搜索问答 Agent 收束为 **投研/合规研究草稿生成器**。
- **核心目标**：产出带可溯源证据链 `[En]` 的研究摘要、同口径对比与风险/合规初筛提示。
- **明确边界（红线）**：不生成买卖建议或目标价、不做“合规/不合规”定性结论、不用非当期数据冒充当期、检索零命中时不编造具体数字。

---

## 2. 分层架构

```mermaid
flowchart TD
    UI["Next.js 前端 (MetaBar + 证据展开 + HITL 复核按钮)"] --> API["FastAPI 入口 (server.py / SSE / Shadow旁路)"]
    API --> Guard["输入护栏 (提示注入 + 工具滥用检测)"]
    Guard --> Router["意图路由 & 两级成本路由 (cheap路由 / strong生成)"]
    Router --> Agent["ReactAgent 主循环 + 状态栏注入 + Skill 动态加载"]
    Agent --> Tools["受限工具子集 (search / knowledge_search[ACL] / graph_search / calculator)"]
    Tools --> Pool["EvidencePool 工作区 (记录 E1..En 与计算笔记)"]
    Agent --> Validator["独立校验钩子 (validate_draft: 引用/数字/红线/延迟拒答)"]
    Validator --> Audit["TraceStore + SHA-256 AuditChain + 指标/OTel"]
    Audit --> UI
```

各层一句话职责：
1. **入口层** ([server.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/server.py))：负责 SSE 流式输出、`SHADOW_MODE` 旁路对比、`/api/review` HITL 决定落盘、`/api/audit/verify` 与 `/api/registry`。
2. **护栏层** ([utils/guardrails.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/guardrails.py))：拦截提示注入、数据破坏、合规绕过、权限提升及计算器代码注入。
3. **路由与成本层** ([agent/react.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/agent/react.py), [config.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/config.py))：基于规则+轻量分类器收窄工具白名单（每意图 2–4 个工具），并支持 `cheap/strong` 两级模型路由。
4. **ReAct + Skills 层** ([agent/skills](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/agent/skills))：注入流程与报告期状态栏，按需加载 `equity-snapshot`、`risk-flag`、`comparison`、`compliance-check`。
5. **RAG 与知识图谱层** ([rag/__init__.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/rag/__init__.py), [rag/structured.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/rag/structured.py))：检索排序前执行元数据 ACL 权限过滤，支持多跳关系路径回溯。
6. **独立校验与延迟拒答层** ([utils/evidence_validator.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/evidence_validator.py))：不共享写作者上下文，逐条核对 `[En]` 存在性、数字一致性、全局红线与 `deferral_threshold` 结构化拒答。
7. **审计与轨迹层** ([utils/trace.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/trace.py), [utils/audit_chain.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/utils/audit_chain.py))：记录每轮运行工件与 SHA-256 防篡改单向哈希链。

---

## 3. 关键设计取舍与高星开源项目借鉴

- **为何用单 Agent + Skills 而不强拆多 Agent？**
  - 参考 `virattt/dexter`（`SKILL.md` + 独立 JSONL scratchpad + 循环步数护栏）与工程经验：当前业务切口是“单份研究草稿”，单 Agent + Skills 在延迟、Token 成本和上下文一致性上优于多 Agent 辩论或分级路由。
  - **A2A 拆分触发评估 (Day 23)**：仅当满足以下条件之一时启用 [A2AAdapter](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/agent/a2a_adapter.py) 拆分为协同多 Agent：① 单次研究需同时覆盖 5 个以上独立标的并行深挖；② 单轮检索信源超过 20 份导致上下文容量瓶颈；③ 合规审查与投研分析需要组织级强制上下文隔离。
- **为何验证必须独立于写作者上下文？**
  - 参照 FinVeriQA 结论与 `AI4Finance-Foundation/FinRobot`（"models reason, software computes, systems verify"），算术交由 `calculator` 执行，引用 ID 与数字一致性交由纯代码层 `validate_draft` 对照 `EvidencePool` 独立核验。
- **为何检索权限过滤在排序之前？**
  - 参照 Lloyds Banking Group 生产实践，在 [KnowledgeBase.search](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/rag/__init__.py) 打分排序前先按 `allowed_users` / `allowed_roles` / `access_level` 过滤，避免未授权文档进入候选集或泄露片段。

---

## 4. 评测与闭环

- **评测体系**：`python -m evals --kind fin_compliance` 执行 32 项确定性检查（红线一票否决门、10 条工具滥用红队、置信度分档校准、RAG `Stable vs Evolved` 纵向分层、ACL 隔离、AuditChain 篡改检测）。
- **沉淀闭环**：失败轨迹沉淀至 [evals/lessons_learned.yaml](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/evals/lessons_learned.yaml)，反哺更新 `SKILL.md` 与评测用例。
- **发布控制**：[registry.json](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/registry.json) 管理 `stable/canary/deprecated` 版本，配合 [scripts/promote.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/scripts/promote.py)、[scripts/canary_compare.py](file:///d:/Github-agent/qa-sysyywe-feat-structured-index/scripts/canary_compare.py) 与 `SHADOW_MODE` 旁路运行。
