"""
Prompt / Skill / 配置的版本注册表 (Day 12 / Day 27)

记录 {artifact_type: prompt|skill|config, name, version, status: stable|canary|deprecated, content_hash, created_at}。
支持：
- 读取当前 stable 或指定版本（由 SKILL_VERSION / PROMPT_VERSION 切换）
- promote(artifact_type, name, version) 将目标版本提升为 stable，原 stable 标记为 deprecated
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

from config import PROJECT_ROOT

DEFAULT_REGISTRY_PATH = PROJECT_ROOT / "registry.json"


@dataclass
class ArtifactVersion:
    artifact_type: str  # prompt | skill | config
    name: str
    version: str
    status: str         # stable | canary | deprecated
    content_hash: str
    created_at: float
    description: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def compute_content_hash(content: str) -> str:
    return hashlib.sha256((content or "").encode("utf-8")).hexdigest()[:16]


class ArtifactRegistry:
    """极简 JSON 版本注册表。"""

    def __init__(self, path: Optional[Path] = None):
        self._path = Path(path) if path else DEFAULT_REGISTRY_PATH
        self._lock = threading.Lock()
        self._items: list[ArtifactVersion] = []
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            self._items = []
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            self._items = [ArtifactVersion(**item) for item in raw.get("artifacts", [])]
        except Exception:
            self._items = []

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps({"artifacts": [i.to_dict() for i in self._items]}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(self._path)

    def list_artifacts(
        self,
        artifact_type: Optional[str] = None,
        name: Optional[str] = None,
    ) -> list[ArtifactVersion]:
        with self._lock:
            self._load()
            return [
                i for i in self._items
                if (artifact_type is None or i.artifact_type == artifact_type)
                and (name is None or i.name == name)
            ]

    def get_active(
        self,
        artifact_type: str,
        name: str,
        preferred_version: Optional[str] = None,
    ) -> Optional[ArtifactVersion]:
        """
        读取版本记录：若指定 preferred_version 且存在则返回该版本；
        否则返回当前 status='stable' 的记录。
        """
        with self._lock:
            self._load()
            candidates = [
                i for i in self._items
                if i.artifact_type == artifact_type and i.name == name
            ]
            if preferred_version:
                for c in candidates:
                    if c.version == preferred_version:
                        return c
            for c in candidates:
                if c.status == "stable":
                    return c
            return candidates[-1] if candidates else None

    def register(
        self,
        artifact_type: str,
        name: str,
        version: str,
        content: str,
        status: str = "canary",
        description: str = "",
    ) -> ArtifactVersion:
        with self._lock:
            self._load()
            chash = compute_content_hash(content)
            for idx, item in enumerate(self._items):
                if item.artifact_type == artifact_type and item.name == name and item.version == version:
                    updated = ArtifactVersion(
                        artifact_type=artifact_type,
                        name=name,
                        version=version,
                        status=status,
                        content_hash=chash,
                        created_at=item.created_at,
                        description=description or item.description,
                    )
                    self._items[idx] = updated
                    self._save()
                    return updated
            entry = ArtifactVersion(
                artifact_type=artifact_type,
                name=name,
                version=version,
                status=status,
                content_hash=chash,
                created_at=time.time(),
                description=description,
            )
            self._items.append(entry)
            self._save()
            return entry

    def promote(self, artifact_type: str, name: str, target_version: str) -> ArtifactVersion:
        """将 target_version 设为 stable，并将原 stable 降级为 deprecated。"""
        with self._lock:
            self._load()
            found: Optional[ArtifactVersion] = None
            for item in self._items:
                if item.artifact_type == artifact_type and item.name == name and item.version == target_version:
                    found = item
                    break
            if found is None:
                raise ValueError(f"未找到版本: {artifact_type}/{name}@{target_version}")
            for item in self._items:
                if item.artifact_type == artifact_type and item.name == name:
                    if item.version == target_version:
                        item.status = "stable"
                    elif item.status == "stable":
                        item.status = "deprecated"
            self._save()
            return found


_registry: Optional[ArtifactRegistry] = None


def get_artifact_registry() -> ArtifactRegistry:
    global _registry
    if _registry is None:
        _registry = ArtifactRegistry()
    return _registry
