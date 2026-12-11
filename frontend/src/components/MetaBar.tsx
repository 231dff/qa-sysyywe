"use client";

// FinDraft AI — 克制的单行运行态与置信度遥测栏
import type { DoneEvent, MetaUpdateEvent } from "../lib/types";

const STAGE_LABELS: Record<string, string> = {
  retrieval: "证据检索中",
  cross_check: "交叉校验中",
  drafting: "草稿合成中",
  completed: "草稿已生成",
  deferred: "延迟拒答",
  blocked: "边界拦截",
};

const CONF_META: Record<string, { label: string; dot: string; text: string }> = {
  high: {
    label: "置信度 高",
    dot: "bg-emerald-500",
    text: "text-emerald-600 dark:text-emerald-400",
  },
  medium: {
    label: "置信度 中",
    dot: "bg-sky-500",
    text: "text-sky-600 dark:text-sky-400",
  },
  low: {
    label: "置信度 低",
    dot: "bg-amber-500",
    text: "text-amber-600 dark:text-amber-400",
  },
};

function formatCoverage(raw?: string): string | null {
  if (!raw) return null;
  const m = raw.match(/(\d+)\s*\/\s*(\d+)/);
  if (!m) return raw;
  return `覆盖 ${m[1]}/${m[2]} 维度`;
}

export default function MetaBar({
  meta,
  metaUpdate,
}: {
  meta?: DoneEvent | null;
  metaUpdate?: MetaUpdateEvent | null;
}) {
  if (!meta && !metaUpdate) return null;

  const intent = metaUpdate?.intent || "general";
  const evidenceCount = metaUpdate?.evidence_items?.length ?? 0;
  const warningsCount = metaUpdate?.warnings?.length ?? 0;
  const redLineTriggered = Boolean(metaUpdate?.red_line_triggered || meta?.red_line_triggered);
  const deferred = Boolean(metaUpdate?.deferred || meta?.deferred);

  // 简单闲聊（如“你好”）且无检索/告警时，只展示极简耗时与 Token，避免堆满标签
  const isTrivialGeneral =
    intent === "general" &&
    evidenceCount === 0 &&
    warningsCount === 0 &&
    !redLineTriggered &&
    !deferred &&
    Boolean(meta);

  if (isTrivialGeneral && meta) {
    return (
      <div className="flex items-center gap-2 text-[11px] text-slate-400 dark:text-slate-500 tabular-nums">
        <span>{meta.latency_ms.toFixed(0)}ms</span>
        <span>·</span>
        <span>{meta.tokens_used} tokens</span>
      </div>
    );
  }

  const stageKey = metaUpdate?.analysis_stage || (deferred ? "deferred" : meta ? "completed" : "retrieval");
  const stageText = STAGE_LABELS[stageKey] || stageKey;
  const coverageText = formatCoverage(metaUpdate?.evidence_coverage);
  const budgetRemaining = metaUpdate?.tool_budget_remaining;
  const confKey = metaUpdate?.confidence_level || meta?.confidence_level;
  const confInfo = confKey ? (CONF_META[confKey] || CONF_META.medium) : null;

  return (
    <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[11.5px] text-slate-500 dark:text-slate-400 tabular-nums">
      <span className="inline-flex items-center gap-1.5 font-medium text-slate-700 dark:text-slate-200">
        <span
          className={`w-1.5 h-1.5 rounded-full ${
            redLineTriggered
              ? "bg-red-500"
              : deferred
              ? "bg-amber-500"
              : stageKey === "completed"
              ? "bg-emerald-500"
              : "bg-blue-500 animate-pulse"
          }`}
        />
        {stageText}
      </span>

      {coverageText && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span>{coverageText}</span>
        </>
      )}

      {metaUpdate?.report_period && metaUpdate.report_period !== "unknown" && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span>报告期 {metaUpdate.report_period}</span>
        </>
      )}

      {confInfo && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span className={`inline-flex items-center gap-1 font-medium ${confInfo.text}`}>
            <span className={`w-1.5 h-1.5 rounded-full ${confInfo.dot}`} />
            {confInfo.label}
          </span>
        </>
      )}

      {typeof budgetRemaining === "number" && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span>预算 {budgetRemaining}/10</span>
        </>
      )}

      {redLineTriggered && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span className="text-red-600 dark:text-red-400 font-medium">已拦截越权表述</span>
        </>
      )}

      {warningsCount > 0 && !redLineTriggered && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span className="text-amber-600 dark:text-amber-400 font-medium">
            {warningsCount} 项待核实
          </span>
        </>
      )}

      {meta && (
        <>
          <span className="text-slate-300 dark:text-slate-700">·</span>
          <span className="text-slate-400 dark:text-slate-500">
            {meta.latency_ms.toFixed(0)}ms · {meta.tokens_used} tokens
          </span>
          {meta.is_fallback && (
            <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-white/[0.06] text-[10px] text-slate-500">
              降级
            </span>
          )}
        </>
      )}
    </div>
  );
}
