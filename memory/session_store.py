"""
智能搜索助手 — 会话内存

★ 修 14：RedisSessionStore 用独立 Set 维护活跃 session 计数，
   active_sessions 为 SCARD O(1)，不再 scan_iter 全扫。
   为保持 list_sessions 准确，仍用 SCAN（Set 可能有 TTL 过期残留）。
"""
from __future__ import annotations

import json
import threading
import time
from typing import Optional

from config import get_agent_config


class _DictCompatMixin:
    def __contains__(self, session_id: str) -> bool:
        return self.exists(session_id)

    def __getitem__(self, session_id: str):
        return self.get(session_id)

    def __setitem__(self, session_id: str, history) -> None:
        self.put(session_id, history)

    def __delitem__(self, session_id: str) -> None:
        self.delete(session_id)

    def __len__(self) -> int:
        return self.active_sessions

    def __iter__(self):
        return iter(self.list_sessions())

    def __eq__(self, other) -> bool:
        if isinstance(other, dict):
            if len(self) != len(other):
                return False
            return all(k in other for k in self.list_sessions())
        return NotImplemented

    def __hash__(self):
        return id(self)

    def keys(self):
        return self.list_sessions()

    def pop(self, session_id: str, default=None):
        if not self.exists(session_id):
            return default
        history = self.get(session_id)
        self.delete(session_id)
        return history


class MemorySessionStore(_DictCompatMixin):
    def __init__(self, ttl_seconds: Optional[int] = None):
        self._ttl = ttl_seconds or get_agent_config().session_ttl_seconds
        self._store: dict[str, dict] = {}
        self._lock = threading.Lock()

    def get(self, session_id: str, default=None):
        with self._lock:
            entry = self._store.get(session_id)
            if entry is None:
                return default if default is not None else []
            entry["last_access"] = time.time()
            return entry["history"]

    def put(self, session_id: str, history) -> None:
        with self._lock:
            self._store[session_id] = {
                "history": history,
                "created_at": self._store.get(session_id, {}).get("created_at", time.time()),
                "last_access": time.time(),
            }

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._store.pop(session_id, None)

    def exists(self, session_id: str) -> bool:
        with self._lock:
            return session_id in self._store

    def cleanup_expired(self) -> int:
        now = time.time()
        expired = []
        with self._lock:
            for sid, entry in self._store.items():
                if now - entry["last_access"] > self._ttl:
                    expired.append(sid)
            for sid in expired:
                del self._store[sid]
        return len(expired)

    @property
    def active_sessions(self) -> int:
        with self._lock:
            return len(self._store)

    def list_sessions(self) -> list[str]:
        with self._lock:
            return list(self._store.keys())


class RedisSessionStore(_DictCompatMixin):
    """
    ★ 修 14：用独立 Set 维护活跃计数。
    - put / delete 同步维护 Set
    - active_sessions = SCARD (O(1))
    - get 时若 key 不存在，顺手 SREM 清理 Set 残留
    - list_sessions 仍用 SCAN（保证与真实 key 一致）
    """

    def __init__(self, ttl_seconds: Optional[int] = None):
        import redis
        from redis.backoff import ExponentialBackoff
        from redis.retry import Retry
        from redis.exceptions import ConnectionError, TimeoutError
        
        cfg = get_agent_config()
        self._ttl = ttl_seconds or cfg.session_ttl_seconds
        self._prefix = cfg.redis_key_prefix
        self._active_set_key = f"{self._prefix}__active__"
        self._client = redis.Redis(
            host=cfg.redis_host, port=cfg.redis_port, db=cfg.redis_db,
            password=cfg.redis_password or None, decode_responses=True,
            socket_connect_timeout=3, socket_timeout=3,
            # ★ 新增：重试机制
            retry=Retry(ExponentialBackoff(), 5),
            retry_on_error=[ConnectionError, TimeoutError],
            retry_on_timeout=True
        )
        self._client.ping()

    def _key(self, session_id: str) -> str:
        return f"{self._prefix}{session_id}"

    def get(self, session_id: str, default=None):
        raw = self._client.get(self._key(session_id))
        if raw is None:
            try:
                self._client.srem(self._active_set_key, session_id)
            except Exception:
                pass
            return default if default is not None else []
        try:
            entry = json.loads(raw)
        except json.JSONDecodeError:
            return default if default is not None else []
        entry["last_access"] = time.time()
        self._client.setex(
            self._key(session_id), self._ttl,
            json.dumps(entry, ensure_ascii=False),
        )
        return entry["history"]

    def put(self, session_id: str, history) -> None:
        key = self._key(session_id)
        raw = self._client.get(key)
        created_at = time.time()
        if raw:
            try:
                created_at = json.loads(raw).get("created_at", created_at)
            except json.JSONDecodeError:
                pass
        entry = {
            "history": history,
            "created_at": created_at,
            "last_access": time.time(),
        }
        pipe = self._client.pipeline()
        pipe.setex(key, self._ttl, json.dumps(entry, ensure_ascii=False))
        pipe.sadd(self._active_set_key, session_id)
        pipe.execute()

    def delete(self, session_id: str) -> None:
        pipe = self._client.pipeline()
        pipe.delete(self._key(session_id))
        pipe.srem(self._active_set_key, session_id)
        pipe.execute()

    def exists(self, session_id: str) -> bool:
        return self._client.exists(self._key(session_id)) > 0

    def cleanup_expired(self) -> int:
        return 0

    @property
    def active_sessions(self) -> int:
        return int(self._client.scard(self._active_set_key))

    def list_sessions(self) -> list[str]:
        prefix_len = len(self._prefix)
        result = []
        for k in self._client.scan_iter(match=f"{self._prefix}*"):
            if k == self._active_set_key:
                continue
            result.append(k[prefix_len:])
        return result


_session_store: Optional[object] = None


def get_session_store():
    global _session_store
    if _session_store is not None:
        return _session_store
    cfg = get_agent_config()
    backend = (cfg.session_backend or "memory").lower()
    _session_store = RedisSessionStore() if backend == "redis" else MemorySessionStore()
    return _session_store


SessionStore = MemorySessionStore


# ============================================================
# Day 20: LangGraph Checkpointer 工厂 (PostgresSaver / MemorySaver 降级)
# ============================================================
_checkpointer_instance: Optional[object] = None
_checkpointer_ctx: Optional[object] = None


def get_langgraph_checkpointer():
    """
    返回 LangGraph 持久化 Checkpointer：
    - 当 SESSION_BACKEND=postgres 且配置了 POSTGRES_DSN 时，使用 PostgresSaver（支持跨进程/重启恢复）
    - 否则或缺少依赖时，安全降级为 MemorySaver
    """
    global _checkpointer_instance, _checkpointer_ctx
    if _checkpointer_instance is not None:
        return _checkpointer_instance

    cfg = get_agent_config()
    backend = (cfg.session_backend or "memory").lower()
    dsn = (cfg.postgres_dsn or "").strip()

    if backend == "postgres" and dsn:
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            ctx = PostgresSaver.from_conn_string(dsn)
            saver = ctx.__enter__()
            saver.setup()
            _checkpointer_ctx = ctx
            _checkpointer_instance = saver
            return _checkpointer_instance
        except Exception as e:
            print(f"[Checkpointer] PostgresSaver 初始化失败，降级为 MemorySaver: {e}")

    try:
        from langgraph.checkpoint.memory import MemorySaver
        _checkpointer_instance = MemorySaver()
    except Exception:
        _checkpointer_instance = None
    return _checkpointer_instance