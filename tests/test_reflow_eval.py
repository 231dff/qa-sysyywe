import json
import os
import pytest
import asyncio
from agent.graph import SearchAgent

# 读取回流的测试用例
DATASET_PATH = "evals/datasets/reflow_cases.jsonl"
reflow_cases = []

if os.path.exists(DATASET_PATH):
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        for line in f:
            reflow_cases.append(json.loads(line))

@pytest.mark.asyncio
@pytest.mark.parametrize("case", reflow_cases)
async def test_reflow_regression(case):
    """
    生产轨迹回流回归测试：确保历史踩过的坑不再复现
    """
    query = case["query"]
    
    agent = SearchAgent(verbose=False)
    
    # 1. 跑当前的 Agent
    result = await agent.run(query, user_id="test_reflow_user")
    
    # 2. 基础断言：不能崩溃、不能为空
    assert result.answer != "", f"Agent 对历史失败问题 [{query}] 返回了空答案"
    
    # 3. 防御性断言：不能包含脏话或明显的系统报错
    bad_keywords = ["Error", "报错", "Traceback", "未查找到有效结果"]
    for kw in bad_keywords:
        assert kw not in result.answer, f"Agent 返回了错误信息: {result.answer}"

    # 4. (进阶) LLM-as-a-Judge：调用一个模型来对比新旧答案
    # 这里的逻辑视你项目里的 judge 实现而定。如果没有，可以用简单规则替代。
    # judge_result = await run_llm_judge(query, result.answer)
    # assert judge_result.passed == True