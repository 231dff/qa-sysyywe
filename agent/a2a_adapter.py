"""
A2A (Agent-to-Agent) 适配器抽象接口 (Day 23)

当前架构基于“单 Agent + Skills”以控制延迟、成本与上下文一致性。
本模块预留标准 A2A 协议接入点，仅当满足拆分触发条件（如多标的并行深挖、
上下文容量超限、或合规审查与投研生成需要强制上下文隔离）时启用具体实现。
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentCard:
    agent_id: str
    name: str
    capabilities: list[str] = field(default_factory=list)
    endpoint: str = ""


@dataclass
class A2ATaskResult:
    task_id: str
    status: str  # completed | failed | deferred
    payload: dict[str, Any] = field(default_factory=dict)
    evidence_items: list[dict[str, Any]] = field(default_factory=list)


class A2AAdapter(ABC):
    """标准 A2A 协同适配器抽象基类（预留接口，当前单 Agent 架构暂不实现具体网络调用）。"""

    @abstractmethod
    async def discover(self, capability: str) -> list[AgentCard]:
        """发现具备指定能力（如合规条款审查、宏观数据提取）的外部/对等 Agent。"""
        raise NotImplementedError

    @abstractmethod
    async def delegate(
        self,
        agent_id: str,
        task_payload: dict[str, Any],
        timeout_s: float = 30.0,
    ) -> str:
        """向目标 Agent 委派隔离上下文的子任务，返回 task_id。"""
        raise NotImplementedError

    @abstractmethod
    async def receive_result(self, task_id: str) -> A2ATaskResult:
        """获取子任务执行结果与可溯源证据对象。"""
        raise NotImplementedError
