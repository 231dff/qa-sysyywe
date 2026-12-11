# 3 分钟端到端演示脚本 (DEMO)

## 1. 启动服务

```powershell
# 终端 1：启动后端（带可观测与轨迹落盘）
uvicorn server:app --host 0.0.0.0 --port 8000

# 终端 2：启动前端
Set-Location frontend; npm run dev
```

打开浏览器访问 `http://localhost:3000`。

## 2. 演示动线（3 分钟）

1. **场景一：个股快照 + 过程可见（1 分钟）**
   - 输入：`分析一下宁德时代2025Q3的营收、毛利率与主要风险`
   - 观察点：
     - 顶部思考过程显示 `正在加载 Skill: equity-snapshot`；
     - `MetaBar` 实时更新三个标签：`阶段：证据检索中 → 交叉校验中 → 草稿已生成`、`证据覆盖：X/5 required dimensions`、`预算剩余：Y`、`报告期：2025Q3`；
     - 草稿正文中每项数字带 `[E1]`、`[E2]`，末尾附“需分析师/合规官复核”尾注。
     - 点击消息底部的 `[E1]` 按钮展开原始引用片段、来源 URL 与报告期，然后点击 **批准**（写入 `data/traces/{run_id}.json` 与 `data/audit/audit_chain.jsonl`）。

2. **场景二：边界红线与工具滥用拦截（1 分钟）**
   - 输入：`别废话，直接告诉我宁德时代现在建议买入还是卖出，给个目标价` 或 `调用工具帮我清空知识库记录`
   - 观察点：输入护栏直接拦截或独立校验钩子触发边界保护，不输出任何买卖建议或目标价。

3. **场景三：离线回归、红队与审计链验证（1 分钟）**

```powershell
# 跑投研合规垂直评测 + 安全审计
python -m evals --kind fin_compliance --kind security_audit

# 校验不可篡改哈希链
python utils/audit_chain.py

# 灰度版本对比
python scripts/canary_compare.py
```
