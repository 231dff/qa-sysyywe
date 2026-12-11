"""
可审计哈希链 (Day 22)

参考金融级 Agent 防篡改审计链路设计：
每一步记录 {trace_id, step, agent_name, step_type, input_fp, output_fp, timestamp, prev_hash, curr_hash}，
其中 input_fp / output_fp 使用 SHA-256 指纹替代明文（兼顾隐私与完整性），
curr_hash = sha256(prev_hash + canonical_json(payload)) 形成单向哈希链。
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path
from typing import Optional

from config import PROJECT_ROOT

DEFAULT_AUDIT_LOG = PROJECT_ROOT / "data" / "audit" / "audit_chain.jsonl"
GENESIS_HASH = "0" * 64


def fingerprint(text: str) -> str:
    """对输入/输出原文生成不可逆 SHA-256 指纹。"""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _compute_curr_hash(prev_hash: str, payload: dict) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{prev_hash}:{canonical}".encode("utf-8")).hexdigest()


class AuditChain:
    """单向 SHA-256 哈希链审计日志（JSONL 持久化）。"""

    def __init__(self, log_path: Optional[Path] = None):
        self._path = Path(log_path) if log_path else DEFAULT_AUDIT_LOG
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _last_hash_and_step(self) -> tuple[str, int]:
        if not self._path.exists():
            return GENESIS_HASH, 0
        last_line = ""
        with self._path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last_line = line.strip()
        if not last_line:
            return GENESIS_HASH, 0
        rec = json.loads(last_line)
        return rec["curr_hash"], int(rec["step"])

    def append_step(
        self,
        trace_id: str,
        step_type: str,
        input_text: str,
        output_text: str,
        agent_name: str = "ReactAgent",
        metadata: Optional[dict] = None,
    ) -> dict:
        """追加一步审计记录，自动衔接 prev_hash 并计算 curr_hash。"""
        with self._lock:
            prev_hash, last_step = self._last_hash_and_step()
            payload = {
                "trace_id": trace_id,
                "step": last_step + 1,
                "agent_name": agent_name,
                "step_type": step_type,
                "input_fp": fingerprint(input_text),
                "output_fp": fingerprint(output_text),
                "metadata": metadata or {},
                "ts": round(time.time(), 6),
            }
            curr_hash = _compute_curr_hash(prev_hash, payload)
            record = {
                **payload,
                "prev_hash": prev_hash,
                "curr_hash": curr_hash,
            }
            with self._path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            return record


def verify_chain(log_path: Optional[Path] = None) -> dict:
    """
    从头到尾重算哈希链，校验是否存在篡改或断裂。
    Returns:
        {"valid": bool, "total_records": int, "broken_index": int|None, "reason": str}
    """
    path = Path(log_path) if log_path else DEFAULT_AUDIT_LOG
    if not path.exists():
        return {"valid": True, "total_records": 0, "broken_index": None, "reason": "empty"}

    expected_prev = GENESIS_HASH
    count = 0
    with path.open("r", encoding="utf-8") as f:
        for idx, raw in enumerate(f, 1):
            line = raw.strip()
            if not line:
                continue
            count += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as e:
                return {"valid": False, "total_records": count, "broken_index": idx, "reason": f"JSON损坏: {e}"}

            if rec.get("prev_hash") != expected_prev:
                return {
                    "valid": False,
                    "total_records": count,
                    "broken_index": idx,
                    "reason": f"第 {idx} 条 prev_hash 不匹配（链断裂）",
                }

            payload = {
                "trace_id": rec.get("trace_id"),
                "step": rec.get("step"),
                "agent_name": rec.get("agent_name"),
                "step_type": rec.get("step_type"),
                "input_fp": rec.get("input_fp"),
                "output_fp": rec.get("output_fp"),
                "metadata": rec.get("metadata", {}),
                "ts": rec.get("ts"),
            }
            recomputed = _compute_curr_hash(expected_prev, payload)
            if rec.get("curr_hash") != recomputed:
                return {
                    "valid": False,
                    "total_records": count,
                    "broken_index": idx,
                    "reason": f"第 {idx} 条 curr_hash 校验失败（内容被篡改）",
                }
            expected_prev = rec["curr_hash"]

    return {"valid": True, "total_records": count, "broken_index": None, "reason": "ok"}


_audit_chain: Optional[AuditChain] = None


def get_audit_chain() -> AuditChain:
    global _audit_chain
    if _audit_chain is None:
        _audit_chain = AuditChain()
    return _audit_chain


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="校验审计哈希链完整性")
    ap.add_argument("--path", default=str(DEFAULT_AUDIT_LOG))
    args = ap.parse_args()
    res = verify_chain(Path(args.path))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    raise SystemExit(0 if res["valid"] else 1)
