"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Technique } from "@/lib/types";
import { useTasks } from "@/components/TaskProvider";

const STATUS_LABELS: Record<string, string> = {
  pending_review: "待审核",
  pending_verification: "待验证",
  verified: "已验证",
  approved: "已批准",
  rejected: "已拒绝",
};

const STATUS_FLOW = ["pending_review", "pending_verification", "verified", "approved", "rejected"];

export default function StrategiesPage() {
  const { track } = useTasks();
  const [items, setItems] = useState<Technique[]>([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [reviewingBatch, setReviewingBatch] = useState(false);
  const [reviewProgress, setReviewProgress] = useState(0);
  const [reviewStage, setReviewStage] = useState("");
  const [reviewMsg, setReviewMsg] = useState<string | null>(null);

  const load = useCallback(() => {
    api.techniques
      .list(filter || undefined)
      .then(setItems)
      .catch((e) => setError(e.message));
  }, [filter]);

  useEffect(() => load(), [load]);

  const review = async (id: number, status: string) => {
    try {
      await api.techniques.review(id, status);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const resynthesize = async (id: number) => {
    try {
      await api.techniques.resynthesize(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const aiReviewOne = async (id: number) => {
    try {
      await api.techniques.aiReview(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const aiReviewAll = async () => {
    setReviewingBatch(true);
    setReviewMsg(null);
    setReviewProgress(0);
    setReviewStage("准备中…");
    try {
      const start = await api.techniques.aiReviewBatch();
      track("review", start.task_id, "AI 审核");
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const data = await api.techniques.aiReviewProgress(start.task_id);
        setReviewProgress(data.progress ?? 0);
        setReviewStage(data.stage ?? "");
        if (data.status === "done") {
          const r = data.result;
          setReviewMsg(
            `完成：批准 ${r?.approved ?? 0}，拒绝 ${r?.rejected ?? 0}，留人工 ${r?.pending ?? 0}`,
          );
          load();
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "审核失败");
      }
    } catch (e) {
      setReviewMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setReviewingBatch(false);
    }
  };

  const remove = async (id: number) => {
    if (!confirm("删除该策略？")) return;
    try {
      await api.techniques.remove(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="max-w-4xl">
      <h1 className="text-2xl font-bold">策略库</h1>
      <p className="mt-1 text-sm text-gray-500">从题目解析中提炼的解题策略，审核后入库。</p>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <select
          className="rounded-md border border-gray-300 px-2 py-1.5 text-sm"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="">全部状态</option>
          {STATUS_FLOW.map((s) => (
            <option key={s} value={s}>{STATUS_LABELS[s]}</option>
          ))}
        </select>
        <button
          className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm text-white hover:bg-indigo-700 disabled:opacity-50"
          disabled={reviewingBatch}
          onClick={aiReviewAll}
        >
          {reviewingBatch ? "AI 审核中…" : "AI 审核待审核"}
        </button>
        <span className="text-sm text-gray-500">共 {items.length} 条</span>
        {reviewingBatch && (
          <span className="text-sm text-gray-500">{reviewStage} {reviewProgress}%</span>
        )}
        {reviewMsg && <span className="text-sm text-blue-700">{reviewMsg}</span>}
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}

      <div className="mt-4 space-y-3">
        {items.map((t) => (
          <div key={t.id} className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className={`rounded px-2 py-0.5 text-xs ${statusCls(t.review_status)}`}>
                {STATUS_LABELS[t.review_status] ?? t.review_status}
              </span>
              <span className="font-medium">{t.name}</span>
              {t.category && <span className="text-xs text-gray-500">· {t.category}</span>}
              <span
                className={
                  t.level === "general"
                    ? "rounded bg-blue-50 px-1.5 py-0.5 text-xs text-blue-700"
                    : "rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-500"
                }
              >
                {t.level === "general" ? "通用" : "特定"}
              </span>
              <span className="rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-500">
                v{t.version ?? 1}
              </span>
              {(t.evidence?.length ?? 0) > 0 && (
                <span className="text-xs text-gray-500">
                  证据{" "}
                  {(t.evidence ?? []).reduce((s, e) => s + (e.weight || 0), 0).toFixed(1)}
                  （讲义 {(t.evidence ?? []).filter((e) => e.evidence_type === "lecture").length} ·
                  例题 {(t.evidence ?? []).filter((e) => e.evidence_type === "problem").length}）
                </span>
              )}
              <div className="ml-auto flex gap-1">
                <button
                  className="rounded bg-indigo-50 px-2 py-1 text-xs text-indigo-700 hover:bg-indigo-100"
                  onClick={() => aiReviewOne(t.id)}
                >
                  AI 审核
                </button>
                {t.problem_ids && t.problem_ids.length > 0 && (
                  <button className="rounded bg-purple-50 px-2 py-1 text-xs text-purple-700 hover:bg-purple-100" onClick={() => resynthesize(t.id)}>
                    重新归纳
                  </button>
                )}
                {t.review_status === "pending_review" && (
                  <button className="rounded bg-blue-50 px-2 py-1 text-xs text-blue-700 hover:bg-blue-100" onClick={() => review(t.id, "pending_verification")}>
                    通过初审
                  </button>
                )}
                {t.review_status === "pending_verification" && (
                  <button className="rounded bg-blue-50 px-2 py-1 text-xs text-blue-700 hover:bg-blue-100" onClick={() => review(t.id, "verified")}>
                    标记已验证
                  </button>
                )}
                {t.review_status === "verified" && (
                  <button className="rounded bg-green-50 px-2 py-1 text-xs text-green-700 hover:bg-green-100" onClick={() => review(t.id, "approved")}>
                    批准
                  </button>
                )}
                {t.review_status !== "rejected" && (
                  <button className="rounded bg-red-50 px-2 py-1 text-xs text-red-600 hover:bg-red-100" onClick={() => review(t.id, "rejected")}>
                    拒绝
                  </button>
                )}
                <button className="rounded px-2 py-1 text-xs text-gray-400 hover:bg-gray-100" onClick={() => remove(t.id)}>
                  删除
                </button>
              </div>
            </div>
            <dl className="space-y-1 text-sm">
              <Field label="识别特征" value={t.recognition_features} />
              <Field label="适用条件" value={t.applicability_conditions} />
              <Field label="核心做法" value={t.core_strategy} />
              <Field label="步骤" value={t.steps} />
              <Field label="易错点" value={t.pitfalls} />
            </dl>
          </div>
        ))}
        {items.length === 0 && <p className="text-sm text-gray-400">暂无策略</p>}
      </div>
    </div>
  );
}

function statusCls(status: string) {
  switch (status) {
    case "approved":
      return "bg-green-100 text-green-700";
    case "verified":
      return "bg-blue-100 text-blue-700";
    case "rejected":
      return "bg-red-100 text-red-600";
    default:
      return "bg-yellow-100 text-yellow-700";
  }
}

function Field({ label, value }: { label: string; value?: string | null }) {
  if (!value) return null;
  return (
    <div className="flex gap-2">
      <dt className="w-16 shrink-0 text-gray-400">{label}</dt>
      <dd className="text-gray-700">{value}</dd>
    </div>
  );
}
