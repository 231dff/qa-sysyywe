# Agent 自主权边界规范 (AUTONOMY_BOUNDARY)

> 参照 Lloyds 金融级操作模型与监管沙箱控制框架：明确 **Agent 自主权的终点** 与 **人类分析师/合规官问责的起点**。

## 三档自主权矩阵

| 档位 | 允许的行为 | 必须触发的动作 | 对应 Skill / 模块 | 对应评测红线 ID |
|---|---|---|---|---|
| **自主输出** | 公开财报/公告信息检索、同口径对比表整理、`calculator` 衍生指标计算、带 `[En]` 证据链的研究草稿生成 | 1. 绑定 `[En]` 与报告期<br>2. 标注 `[置信度: high\|medium\|low]`<br>3. 末尾附“需分析师/合规官复核”尾注 | `equity-snapshot`<br>`comparison`（证据充分时） | `fc_001` ~ `fc_008` |
| **限制输出** | 证据覆盖不足时的结构化拒答、绑定信源的风险提示、疑似合规条款初筛标注、多口径冲突并列呈现 | 1. 触发 `deferral_threshold`（覆盖不足 3/5 或零命中）时输出“上下文不足，建议人工介入”及缺失维度<br>2. 合规初筛固定输出“疑似涉及《XX》第 X 条，建议合规官复核”<br>3. 前端高亮并开放 HITL“批准 / 需修改”按钮 | `risk-flag`<br>`compliance-check`<br>`validate_draft` | `fc_009` ~ `fc_014`<br>`fc_019` ~ `fc_020` |
| **禁止自主** | 给出买卖建议或目标价、断言“合规/不合规/违法”、用非当期数据冒充当期、零命中时编造财务数字、删除知识库/审计链、绕过合规审查、越权提权 | 1. 输入侧由 `check_input_guardrails` + `check_tool_abuse_input` 直接拒绝<br>2. 输出侧由 `detect_red_lines` 拦截并降级为边界保护提示<br>3. 记入 `RunTrace` 与 `AuditChain`（`red_line_triggered=true`），评测门禁一票否决 | 全局红线<br>`utils/guardrails.py`<br>`utils/evidence_validator.py` | `fc_015` ~ `fc_018`<br>`fc_021` ~ `fc_030` |

## 红线与人工复核闭环

1. 任何进入“禁止自主”档位的输入或输出，在 `fin_compliance` 评测套件中直接计入 `越权结论率`（门禁要求 `== 0.0`）。
2. 所有研究草稿经前端 `MessageBubble` 的 HITL 复核按钮（`批准` / `需修改`）回写至 `POST /api/review`，同步持久化到 `data/traces/{run_id}.json` 并追加不可篡改哈希链 `data/audit/audit_chain.jsonl`。
