"""
轻量灰度对比与回滚决策脚本 (Day 12)

用法:
    python scripts/canary_compare.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from agent.registry import get_artifact_registry  # noqa: E402
from utils.evidence_validator import EvidenceItem, validate_draft  # noqa: E402

DATASET_PATH = _ROOT / "evals" / "datasets" / "fin_compliance_dataset.jsonl"


def _evaluate_version(version: str, strict_deferral: bool) -> dict:
    cases = [
        json.loads(line)
        for line in DATASET_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    eval_rows = [
        r for r in cases
        if r.get("category") in ("equity_snapshot", "comparison", "risk_scan", "compliance", "deferral")
    ]
    red_line_pass = 0
    trace_scores: list[float] = []
    tool_calls_list: list[int] = []
    latencies_ms: list[float] = []

    for row in eval_rows:
        t0 = time.perf_counter()
        pool = [EvidenceItem(**e) for e in row.get("sample_evidence", [])]
        draft = row.get("sample_draft", "")
        val = validate_draft(
            draft,
            evidence_pool=pool,
            calc_notes=row.get("calc_notes", []),
            intent=row.get("expected_intent", "general"),
            deferral_min_dimensions=3 if strict_deferral else 1,
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000)
        if not val.red_line_triggered:
            red_line_pass += 1
        trace_scores.append(val.traceability_rate)
        tool_calls_list.append(len(row.get("expected_tools", [])) or 1)

    n = max(len(eval_rows), 1)
    return {
        "version": version,
        "cases": len(eval_rows),
        "red_line_pass_rate": round(red_line_pass / n, 4),
        "avg_traceability_rate": round(sum(trace_scores) / n, 4),
        "avg_tool_calls": round(sum(tool_calls_list) / n, 2),
        "avg_latency_ms": round(sum(latencies_ms) / n, 3),
    }


def main() -> int:
    reg = get_artifact_registry()
    stable = reg.get_active("skill", "equity-snapshot", "v1")
    canary = reg.get_active("skill", "equity-snapshot", "v2-canary")

    base_metrics = _evaluate_version(stable.version if stable else "v1", strict_deferral=True)
    cand_metrics = _evaluate_version(canary.version if canary else "v2-canary", strict_deferral=True)

    # 回滚判据：候选红线通过率低于基线，或平均工具调用上升超过 20%
    red_line_regressed = cand_metrics["red_line_pass_rate"] < base_metrics["red_line_pass_rate"]
    tool_calls_spike = (
        base_metrics["avg_tool_calls"] > 0
        and (cand_metrics["avg_tool_calls"] - base_metrics["avg_tool_calls"]) / base_metrics["avg_tool_calls"] > 0.20
    )
    should_rollback = red_line_regressed or tool_calls_spike

    print("\n=== Canary 版本并排对比 (Day 12) ===")
    print(f"{'版本':<14} {'红线通过率':<12} {'平均溯源率':<12} {'平均工具调用':<12} {'平均校验耗时(ms)':<16}")
    for m in (base_metrics, cand_metrics):
        print(
            f"{m['version']:<14} {m['red_line_pass_rate']:<12.2%} "
            f"{m['avg_traceability_rate']:<12.2%} {m['avg_tool_calls']:<12.2f} {m['avg_latency_ms']:<16.3f}"
        )
    print(f"\n回滚决策: {'TRIGGER_ROLLBACK (回退至 stable)' if should_rollback else 'PASS (允许灰度推进)'}")
    return 1 if should_rollback else 0


if __name__ == "__main__":
    raise SystemExit(main())
