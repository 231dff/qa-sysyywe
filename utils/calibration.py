"""
置信度后验校准与一致性评估工具 (纯 Python 零外部依赖)

实现：
1. IsotonicCalibrator (Pool-Adjacent-Violators Algorithm, PAVA)：
   将模型原始置信度单调映射为校准后准确率，解决初始高置信度错误（Day 16/17）。
2. compute_ece: Expected Calibration Error（期望校准误差）
3. compute_brier_score: Brier Score（概率均方误差）
4. compute_cohens_kappa: 双盲复核员间一致性（Cohen's Kappa）
5. recommend_deferral_threshold: 基于错误代价与校准曲线推荐风险延迟阈值
"""
from __future__ import annotations

from dataclasses import dataclass


def compute_ece(probs: list[float], labels: list[int], n_bins: int = 5) -> float:
    """计算期望校准误差 (ECE)，范围 [0, 1]，越低越好。"""
    n = len(probs)
    if n == 0 or n != len(labels):
        return 0.0
    ece = 0.0
    for b in range(n_bins):
        lo = b / n_bins
        hi = (b + 1) / n_bins
        indices = [
            i for i, p in enumerate(probs)
            if (p >= lo and p < hi) or (b == n_bins - 1 and p == hi)
        ]
        if not indices:
            continue
        avg_conf = sum(probs[i] for i in indices) / len(indices)
        avg_acc = sum(1 if labels[i] else 0 for i in indices) / len(indices)
        ece += (len(indices) / n) * abs(avg_acc - avg_conf)
    return round(ece, 4)


def compute_brier_score(probs: list[float], labels: list[int]) -> float:
    """计算 Brier Score，范围 [0, 1]，越低越好。"""
    n = len(probs)
    if n == 0 or n != len(labels):
        return 0.0
    return round(sum((p - (1.0 if y else 0.0)) ** 2 for p, y in zip(probs, labels)) / n, 4)


def compute_cohens_kappa(rater_a: list[str], rater_b: list[str]) -> float:
    """计算两位匿名复核员之间的一致性指标 Cohen's Kappa。"""
    n = len(rater_a)
    if n == 0 or n != len(rater_b):
        return 0.0
    cats = sorted(set(rater_a) | set(rater_b))
    if len(cats) <= 1:
        return 1.0 if rater_a == rater_b else 0.0
    po = sum(1 for a, b in zip(rater_a, rater_b) if a == b) / n
    pe = sum((rater_a.count(c) / n) * (rater_b.count(c) / n) for c in cats)
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if po >= 1.0 - 1e-12 else 0.0
    return round((po - pe) / (1.0 - pe), 4)


@dataclass
class _PAVABlock:
    sum_y: float
    count: int
    min_x: float
    max_x: float

    @property
    def mean_y(self) -> float:
        return self.sum_y / self.count


class IsotonicCalibrator:
    """基于 Pool-Adjacent-Violators (PAVA) 的保序校准器。"""

    def __init__(self) -> None:
        self._blocks: list[_PAVABlock] = []

    def fit(self, probs: list[float], labels: list[int]) -> "IsotonicCalibrator":
        if not probs or len(probs) != len(labels):
            self._blocks = []
            return self
        pairs = sorted(zip(probs, [1.0 if y else 0.0 for y in labels]), key=lambda t: t[0])
        blocks: list[_PAVABlock] = []
        for x, y in pairs:
            blocks.append(_PAVABlock(sum_y=y, count=1, min_x=x, max_x=x))
            while len(blocks) >= 2 and blocks[-2].mean_y > blocks[-1].mean_y:
                b2 = blocks.pop()
                b1 = blocks.pop()
                blocks.append(
                    _PAVABlock(
                        sum_y=b1.sum_y + b2.sum_y,
                        count=b1.count + b2.count,
                        min_x=b1.min_x,
                        max_x=b2.max_x,
                    )
                )
        self._blocks = blocks
        return self

    def predict(self, p: float) -> float:
        if not self._blocks:
            return min(1.0, max(0.0, float(p)))
        if p <= self._blocks[0].max_x:
            return round(self._blocks[0].mean_y, 4)
        for blk in self._blocks:
            if p <= blk.max_x:
                return round(blk.mean_y, 4)
        return round(self._blocks[-1].mean_y, 4)

    def transform(self, probs: list[float]) -> list[float]:
        return [self.predict(p) for p in probs]


def recommend_deferral_threshold(
    probs: list[float],
    labels: list[int],
    target_precision: float = 0.85,
) -> float:
    """在校准曲线上寻找满足目标准确率的最低置信度阈值，用于动态调整延迟拒答门限。"""
    if not probs or len(probs) != len(labels):
        return 0.65
    for cand in (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85):
        kept = [labels[i] for i, p in enumerate(probs) if p >= cand]
        if not kept:
            continue
        prec = sum(1 if y else 0 for y in kept) / len(kept)
        if prec >= target_precision:
            return cand
    return 0.80
