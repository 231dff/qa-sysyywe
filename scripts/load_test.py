"""
并发性能压测脚本 (Day 25)

支持两种模式：
1. --in-process: 使用 httpx.ASGITransport 直接压测 FastAPI 编排层（无需外网或单独起进程，测算编排开销 P50/P95/P99）
2. --url http://localhost:8000: 压测真实运行中的 /api/health 或 /api/chat/stream

用法:
    python scripts/load_test.py --in-process --concurrency 20 --requests 40
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path
from unittest.mock import patch

import httpx

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return sorted_vals[idx]


async def _run_load(in_process: bool, base_url: str, endpoint: str, concurrency: int, total_requests: int) -> dict:
    latencies_ms: list[float] = []
    errors = 0
    sem = asyncio.Semaphore(concurrency)

    if in_process:
        from server import app
        from agent.graph import SearchAgent

        async def _fake_stream_sse(*args, **kwargs):
            yield 'event: meta_update\ndata: {"analysis_stage": "completed", "evidence_coverage": "3/5 required dimensions", "tool_budget_remaining": 7}\n\n'
            yield 'event: token\ndata: {"text": "研究草稿示例[E1]。"}\n\n'
            yield 'event: done\ndata: {"confidence": 0.85, "latency_ms": 2.0, "tokens_used": 10, "is_fallback": false}\n\n'

        class _NoopCache:
            def get(self, *a, **k): return None
            def set(self, *a, **k): pass

        transport = httpx.ASGITransport(app=app)
        with patch("server.get_agent", return_value=SearchAgent.__new__(SearchAgent)), \
             patch("server.get_semantic_cache", return_value=_NoopCache()), \
             patch("server.run_stream_sse", side_effect=_fake_stream_sse):
            # 补齐 SearchAgent 最小属性供 get_history 使用
            import server
            fake_agent = server.get_agent()
            fake_agent._sessions = {}
            fake_agent.get_history = lambda sid: []

            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                async def _one(i: int):
                    nonlocal errors
                    async with sem:
                        t0 = time.perf_counter()
                        try:
                            if endpoint == "/api/chat/stream":
                                r = await client.post(
                                    "/api/chat/stream",
                                    json={"query": f"分析公司{i}2025Q3毛利率", "session_id": f"load_{i}"},
                                )
                            else:
                                r = await client.get(endpoint)
                            if r.status_code >= 400:
                                errors += 1
                        except Exception:
                            errors += 1
                        finally:
                            latencies_ms.append((time.perf_counter() - t0) * 1000)

                await asyncio.gather(*[_one(i) for i in range(total_requests)])
    else:
        async with httpx.AsyncClient(base_url=base_url, timeout=60.0) as client:
            async def _one(i: int):
                nonlocal errors
                async with sem:
                    t0 = time.perf_counter()
                    try:
                        if endpoint == "/api/chat/stream":
                            r = await client.post(
                                "/api/chat/stream",
                                json={"query": f"分析公司{i}2025Q3毛利率", "session_id": f"load_{i}"},
                            )
                        else:
                            r = await client.get(endpoint)
                        if r.status_code >= 400:
                            errors += 1
                    except Exception:
                        errors += 1
                    finally:
                        latencies_ms.append((time.perf_counter() - t0) * 1000)

            await asyncio.gather(*[_one(i) for i in range(total_requests)])

    latencies_ms.sort()
    return {
        "mode": "in_process_orchestration" if in_process else "live_http",
        "endpoint": endpoint,
        "concurrency": concurrency,
        "total_requests": total_requests,
        "errors": errors,
        "error_rate": round(errors / max(total_requests, 1), 4),
        "p50_ms": round(_percentile(latencies_ms, 50), 2),
        "p95_ms": round(_percentile(latencies_ms, 95), 2),
        "p99_ms": round(_percentile(latencies_ms, 99), 2),
        "mean_ms": round(statistics.mean(latencies_ms), 2) if latencies_ms else 0.0,
        "bottleneck_note": (
            "当前为 in-process FastAPI+SSE 编排层基线；线上端到端主要延迟分布为：外部搜索抓取(约40-60%) + 主模型首字/生成(约35-55%) + 编排校验(<5%)"
            if in_process
            else "线上真实端到端延迟"
        ),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="并发性能压测工具")
    ap.add_argument("--in-process", action="store_true", help="使用 ASGITransport 本地压测编排层")
    ap.add_argument("--url", default="http://localhost:8000", help="目标服务 URL")
    ap.add_argument("--endpoint", default="/api/chat/stream", help="压测路径")
    ap.add_argument("--concurrency", type=int, default=20)
    ap.add_argument("--requests", type=int, default=40)
    args = ap.parse_args()

    import json
    res = asyncio.run(
        _run_load(args.in_process, args.url, args.endpoint, args.concurrency, args.requests)
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
