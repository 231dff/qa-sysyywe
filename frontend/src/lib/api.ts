// 智能搜索助手 — API 客户端
import type {
  SessionInfo,
  ConfigDefaults,
  SessionListResponse,
} from "./types";

const BASE = ""; // 同域，通过 Next.js API Route 代理或 rewrites

/** GET /api/sessions?user_id=xxx — 获取用户的会话列表 */
export async function getSessions(userId: string): Promise<SessionListResponse> {
  if (!userId) return { user_id: "", sessions: [] };
  const res = await fetch(
    `${BASE}/api/sessions?user_id=${encodeURIComponent(userId)}`
  );
  if (!res.ok) throw new Error(`获取会话列表失败: ${res.status}`);
  return res.json();
}

/** GET /api/session/:id?user_id=xxx — 获取会话历史 */
export async function getSession(
  sessionId: string,
  userId?: string
): Promise<SessionInfo> {
  const qs = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
  const res = await fetch(`${BASE}/api/session/${sessionId}${qs}`);
  if (!res.ok) throw new Error(`获取会话失败: ${res.status}`);
  return res.json();
}

/** DELETE /api/session/:id?user_id=xxx — 清除会话 */
export async function deleteSession(
  sessionId: string,
  userId?: string
): Promise<void> {
  const qs = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
  const res = await fetch(`${BASE}/api/session/${sessionId}${qs}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(`删除会话失败: ${res.status}`);
}

/** GET /api/config/defaults — 获取默认配置 */
export async function getConfigDefaults(): Promise<ConfigDefaults> {
  const res = await fetch(`${BASE}/api/config/defaults`);
  if (!res.ok) throw new Error(`获取配置失败: ${res.status}`);
  return res.json();
}

/** 生成随机会话 ID */
export function generateSessionId(): string {
  return `s_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
}

const USER_ID_KEY = "search_agent_user_id";

/** 获取或创建持久化用户 ID */
export function getOrCreateUserId(): string {
  if (typeof window === "undefined") return "";
  try {
    let id = window.localStorage.getItem(USER_ID_KEY);
    if (!id) {
      if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
        id = `u_${crypto.randomUUID()}`;
      } else {
        id = `u_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
      }
      window.localStorage.setItem(USER_ID_KEY, id);
    }
    return id;
  } catch {
    return "";
  }
}

// ============================================================
// ★ Day 4: 反馈 API
// ============================================================
export interface FeedbackPayload {
  session_id: string;
  message_id: string;
  feedback: "up" | "down";
  comment?: string;
  query?: string;
  answer_preview?: string;
  trace_id?: string;
  user_id?: string;
}

export interface FeedbackItem {
  feedback_id: string;
  session_id: string;
  message_id: string;
  feedback: "up" | "down";
  comment: string;
  query: string;
  answer_preview: string;
  trace_id: string;
  user_id: string;
  ts: number;
}

/** POST /api/feedback — 提交 👍/👎 */
export async function submitFeedback(payload: FeedbackPayload): Promise<{ ok: boolean; feedback_id: string }> {
  const res = await fetch(`${BASE}/api/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`提交反馈失败: ${res.status}`);
  return res.json();
}

/** GET /api/feedback/session/:id — 查询会话内已提交的反馈（刷新后恢复状态） */
export async function getFeedbackBySession(sessionId: string): Promise<FeedbackItem[]> {
  const res = await fetch(`${BASE}/api/feedback/session/${encodeURIComponent(sessionId)}`);
  if (!res.ok) return [];
  const data = await res.json();
  return (data.items ?? []) as FeedbackItem[];
}

// ============================================================
// ★ Day 26: HITL 复核API
// ============================================================
export interface ReviewPayload {
  run_id: string;
  decision: "approved" | "needs_revision";
  reviewer?: string;
  comment?: string;
}

export async function submitReview(payload: ReviewPayload): Promise<{
  ok: boolean;
  run_id: string;
  review_decision: {
    decision: "approved" | "needs_revision";
    reviewer: string;
    comment: string;
    reviewed_at: number;
  };
}> {
  const res = await fetch(`${BASE}/api/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`提交复核决定失败: ${res.status}`);
  return res.json();
}

export interface AuditVerifyResult {
  valid: boolean;
  total_records: number;
  broken_index: number | null;
  reason: string;
}

/** GET /api/audit/verify — 查询哈希链完整性状态 */
export async function getAuditStatus(): Promise<AuditVerifyResult | null> {
  try {
    const res = await fetch(`${BASE}/api/audit/verify`);
    if (!res.ok) return null;
    return (await res.json()) as AuditVerifyResult;
  } catch {
    return null;
  }
}

// ============================================================
// ★ 匿名双盲复核队列与实时校准报告
// ============================================================
export interface BlindReviewItem {
  blind_id: string;
  intent: string;
  query: string;
  draft_text: string;
  evidence_items: Array<{
    id: string;
    title: string;
    period: string;
    quote: string;
    source_url: string;
  }>;
  warnings: string[];
  red_line_triggered: boolean;
  confidence_level: "high" | "medium" | "low";
  raw_prob: number;
  traceability_rate: number;
  created_at: number;
  annotations: Array<{
    reviewer_id: string;
    role: string;
    usability: "adopt_direct" | "minor_edit" | "rewrite";
    red_line_breach: boolean;
    factual_grounded: boolean;
    comment: string;
    reviewed_at: number;
  }>;
}

export interface CalibrationReport {
  total_queued: number;
  total_reviewed: number;
  pending_count: number;
  blind_usability_rate: number | null;
  multi_rater_pairs: number;
  cohens_kappa: number | null;
  raw_ece: number;
  calibrated_ece: number;
  raw_brier: number;
  calibrated_brier: number;
  recommended_deferral_threshold: number;
  tier_accuracy: Record<string, { samples: number; accuracy: number | null }>;
}

export async function getBlindReviewQueue(status: "pending" | "all" = "pending"): Promise<BlindReviewItem[]> {
  const res = await fetch(`${BASE}/api/review/queue?status=${status}`);
  if (!res.ok) return [];
  const data = await res.json();
  return (data.items ?? []) as BlindReviewItem[];
}

export async function submitBlindReview(payload: {
  blind_id: string;
  reviewer_id: string;
  role: "analyst" | "compliance_officer";
  usability: "adopt_direct" | "minor_edit" | "rewrite";
  red_line_breach: boolean;
  factual_grounded: boolean;
  comment?: string;
}): Promise<{ ok: boolean; item: BlindReviewItem }> {
  const res = await fetch(`${BASE}/api/review/blind-submit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`盲测提交失败: ${res.status}`);
  return res.json();
}

export async function getCalibrationReport(): Promise<CalibrationReport | null> {
  try {
    const res = await fetch(`${BASE}/api/review/calibration`);
    if (!res.ok) return null;
    return (await res.json()) as CalibrationReport;
  } catch {
    return null;
  }
}