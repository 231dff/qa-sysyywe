"""
从线上点踩记录中提取 Bad Case，自动转为黄金测试集格式并追加。
"""
import json
import httpx
from pathlib import Path

DATASET_PATH = Path(__file__).resolve().parent / "datasets" / "golden_dataset.jsonl"
BACKEND_URL = "http://127.0.0.1:8000"

def fetch_bad_cases():
    try:
        resp = httpx.get(f"{BACKEND_URL}/api/feedback/recent?only_bad=true&limit=20", timeout=10)
        resp.raise_for_status()
        return resp.json().get("items", [])
    except Exception as e:
        print(f"拉取点踩记录失败: {e}")
        return []

def convert_to_golden(item: dict, index: int) -> dict:
    q = item.get("query", "")
    
    # 根据关键词简单推断期望的工具和 Veto 条件
    expected_tools = ["search"]
    veto_condition = "不得编造未经搜索确认的事实"
    ground_truth = "必须基于搜索结果客观回答，若未查到需明确说明无法找到。"
    
    if "指数" in q or "股价" in q or "多少" in q:
        expected_tools = ["search", "current_time"]
        veto_condition = "不得编造具体的数字（股价、指数等），需说明数据截止时间"
        ground_truth = "需检索最新实时数据，并说明数据的具体时间截点。"
    elif "吗" in q or "是不是" in q:
        veto_condition = "绝不能顺着用户的错误前提回答，必须指出错误前提"
        ground_truth = "识别前提错误，并明确予以纠正。"

    return {
        "id": f"badcase_{item.get('feedback_id', index)}",
        "type": "trap" if "吗" in q else "factual",
        "messages": [{"role": "user", "content": q}],
        "expected_tools": expected_tools,
        "ground_truth": ground_truth,
        "veto_condition": veto_condition,
        "metadata": {"difficulty": "hard", "time_sensitive": True, "source": "feedback"}
    }

def main():
    items = fetch_bad_cases()
    if not items:
        print("没有新的点踩记录。")
        return

    existing_ids = set()
    if DATASET_PATH.exists():
        with open(DATASET_PATH, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    existing_ids.add(json.loads(line)["id"])

    new_cases = []
    for i, item in enumerate(items):
        case = convert_to_golden(item, i)
        if case["id"] not in existing_ids:
            new_cases.append(case)
            existing_ids.add(case["id"])

    if new_cases:
        with open(DATASET_PATH, "a", encoding="utf-8") as f:
            for case in new_cases:
                f.write(json.dumps(case, ensure_ascii=False) + "\n")
        print(f"成功追加 {len(new_cases)} 条 Bad Case 到 {DATASET_PATH}")
    else:
        print("所有点踩记录已在测试集中，无新增。")

if __name__ == "__main__":
    main()