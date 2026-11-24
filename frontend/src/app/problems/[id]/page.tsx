"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Problem } from "@/lib/types";
import { RichMath } from "@/components/Latex";
import { ProblemForm } from "@/components/ProblemForm";

const REVIEW_LABELS: Record<string, string> = {
  draft: "草稿",
  pending: "待审核",
  confirmed: "已确认",
};

export default function ProblemDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = Number(params.id);

  const [problem, setProblem] = useState<Problem | null>(null);
  const [editing, setEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [extracting, setExtracting] = useState(false);
  const [strategyMsg, setStrategyMsg] = useState<string | null>(null);
  const [solving, setSolving] = useState(false);
  const [solveResult, setSolveResult] = useState<Awaited<
    ReturnType<typeof api.solve.problem>
  > | null>(null);

  useEffect(() => {
    api.problems
      .get(id)
      .then(setProblem)
      .catch((e) => setError(e.message));
  }, [id]);

  useEffect(() => {
    api.solve
      .latest(id)
      .then((r) => {
        if (r) setSolveResult(r);
      })
      .catch(() => {});
  }, [id]);

  const handleDelete = async () => {
    if (!confirm("确定删除这道题？此操作不可恢复。")) return;
    try {
      await api.problems.remove(id);
      router.push("/problems");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const handleExtract = async () => {
    setExtracting(true);
    setStrategyMsg(null);
    try {
      const r = await api.techniques.extractFromProblem(id);
      const parts: string[] = [];
      if (r.created.length > 0) {
        parts.push(`新建 ${r.created.length} 条候选策略：${r.created.map((c) => c.name).join("、")}`);
      }
      if (r.merged.length > 0) {
        parts.push(`并入已有策略：${r.merged.map((m) => m.name).join("、")}`);
      }
      setStrategyMsg(parts.length > 0 ? `${parts.join("；")}（策略库待审核）` : "未提取到可复用策略");
    } catch (e) {
      setStrategyMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setExtracting(false);
    }
  };

  const handleSolve = async () => {
    setSolving(true);
    setSolveResult(null);
    setError(null);
    try {
      const r = await api.solve.problem(id);
      setSolveResult(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSolving(false);
    }
  };

  if (error) return <p className="rounded bg-red-50 p-4 text-sm text-red-600">{error}</p>;
  if (!problem) return <p className="text-sm text-gray-400">加载中…</p>;

  if (editing) {
    return (
      <div>
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold">编辑题目 #{problem.id}</h1>
          <button className="text-sm text-gray-500 hover:underline" onClick={() => setEditing(false)}>
            取消编辑
          </button>
        </div>
        <div className="mt-6">
          <ProblemForm initial={problem} />
        </div>
      </div>
    );
  }

  const meta = [
    ["科目", problem.subject_id ? `#${problem.subject_id}` : "—"],
    ["章节", problem.chapter_id ? `#${problem.chapter_id}` : "—"],
    ["来源", problem.source_name || "—"],
    ["PDF", problem.pdf_file || "—"],
    ["页码", problem.page_number ? String(problem.page_number) : "—"],
  ];

  return (
    <div className="max-w-3xl">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold">题目 #{problem.id}</h1>
          <div className="mt-1 flex items-center gap-2 text-sm text-gray-500">
            <span className="rounded bg-gray-100 px-2 py-0.5">{REVIEW_LABELS[problem.review_status] ?? problem.review_status}</span>
            <span>难度 {problem.difficulty}</span>
            <span className={problem.strategy_analyzed ? "text-green-600" : "text-gray-400"}>
              {problem.strategy_analyzed ? "策略已分析" : "策略未分析"}
            </span>
            {problem.strategy_eligible === false && (
              <span className="text-gray-400">
                （不可分析：{problem.solution_source === "ai" ? "AI 答案" : "无解析"}）
              </span>
            )}
            {problem.is_favorite && <span className="text-yellow-500">★ 已收藏</span>}
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            className="rounded border border-indigo-300 px-3 py-1.5 text-sm text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
            disabled={solving}
            onClick={handleSolve}
          >
            {solving ? "解题中…" : solveResult ? "重新生成" : "AI 解题"}
          </button>
          <button
            className="rounded border border-gray-300 px-3 py-1.5 text-sm hover:bg-gray-50 disabled:opacity-50"
            disabled={extracting}
            onClick={handleExtract}
          >
            {extracting ? "提取中…" : "提取策略"}
          </button>
          <button className="rounded border border-gray-300 px-3 py-1.5 text-sm hover:bg-gray-50" onClick={() => setEditing(true)}>
            编辑
          </button>
          <button className="rounded border border-red-200 px-3 py-1.5 text-sm text-red-600 hover:bg-red-50" onClick={handleDelete}>
            删除
          </button>
        </div>
      </div>

      {strategyMsg && (
        <p className="mt-2 rounded bg-blue-50 p-2 text-sm text-blue-700">{strategyMsg}</p>
      )}

      {solveResult && (
        <section className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50/40 p-4">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-semibold">AI 解题</h2>
            <span className="text-xs text-gray-500">
              置信度 {Math.round((solveResult.confidence ?? 0) * 100)}%
              {solveResult.no_strategy && " · 无匹配策略（自由解答）"}
            </span>
          </div>
          {solveResult.parsed && (
            <div className="mb-2 rounded bg-white/70 p-2 text-sm">
              <span className="text-gray-500">题目复述：</span>
              <RichMath text={solveResult.parsed} />
            </div>
          )}
          {solveResult.identified && (
            <p className="mb-2 text-sm text-gray-700">识别：{solveResult.identified}</p>
          )}
          {solveResult.used_techniques && solveResult.used_techniques.length > 0 && (
            <p className="mb-2 text-sm text-gray-600">
              用到策略：
              {solveResult.used_techniques
                .map((tid) => {
                  const c = solveResult.candidates.find((x) => x.id === tid);
                  return c ? c.name : `#${tid}`;
                })
                .join("、")}
            </p>
          )}
          {solveResult.steps && (
            <div className="rounded bg-white p-3 text-sm">
              <RichMath text={solveResult.steps} />
            </div>
          )}
          {solveResult.answer && (
            <div className="mt-2 text-sm">
              <b>答案：</b>
              <RichMath text={solveResult.answer} />
            </div>
          )}
          {solveResult.self_check && (
            <div className="mt-1 text-sm text-gray-600">
              <b>自检：</b>
              <RichMath text={solveResult.self_check} />
            </div>
          )}
          {solveResult.has_standard_answer ? (
            <div className="mt-1 text-sm text-gray-500">
              标准答案（{solveResult.solution_source === "human" ? "人工录入" : "资料原文"}）：
              <RichMath text={solveResult.standard_answer ?? ""} />
            </div>
          ) : (
            <p className="mt-1 text-sm text-yellow-700">
              无标准答案（资料未提供），以上为 AI 自解 + 自检，建议人工确认。
            </p>
          )}
        </section>
      )}

      <section className="mt-5 rounded-lg border border-gray-200 bg-white p-5">
        <div className="mb-2 text-xs font-medium uppercase text-gray-400">题干</div>
        <RichMath text={problem.content} />
      </section>

      {problem.answer && (
        <section className="mt-3 rounded-lg border border-gray-200 bg-white p-5">
          <div className="mb-2 text-xs font-medium uppercase text-gray-400">答案</div>
          <RichMath text={problem.answer} />
        </section>
      )}

      {problem.analysis && (
        <section className="mt-3 rounded-lg border border-gray-200 bg-white p-5">
          <div className="mb-2 text-xs font-medium uppercase text-gray-400">解析</div>
          <RichMath text={problem.analysis} />
        </section>
      )}

      {problem.solutions.length > 0 && (
        <section className="mt-3 space-y-3">
          <div className="text-sm font-medium text-gray-700">解法（{problem.solutions.length}）</div>
          {problem.solutions.map((s) => (
            <div key={s.id} className="rounded-lg border border-gray-200 bg-white p-5">
              <div className="mb-2 flex items-center gap-2 text-sm">
                <span className={s.kind === "recommended" ? "rounded bg-blue-50 px-2 py-0.5 text-blue-700" : "rounded bg-gray-100 px-2 py-0.5 text-gray-600"}>
                  {s.kind === "recommended" ? "推荐解法" : "备选解法"}
                </span>
                {s.title && <span className="font-medium">{s.title}</span>}
                {s.is_verified && <span className="text-green-600">✓ 已确认</span>}
              </div>
              <RichMath text={s.content} />
            </div>
          ))}
        </section>
      )}

      <section className="mt-4 rounded-lg border border-gray-200 bg-white p-5">
        <div className="mb-2 text-sm font-medium text-gray-700">元信息</div>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
          {meta.map(([k, v]) => (
            <div key={k} className="flex gap-2">
              <dt className="w-16 text-gray-400">{k}</dt>
              <dd className="text-gray-700">{v}</dd>
            </div>
          ))}
        </dl>
        {problem.knowledge_points.length > 0 && (
          <div className="mt-3 text-sm">
            <span className="text-gray-400">知识点：</span>
            {problem.knowledge_points.map((k) => k.name).join("、")}
          </div>
        )}
        {problem.question_types.length > 0 && (
          <div className="mt-1 text-sm">
            <span className="text-gray-400">题型：</span>
            {problem.question_types.map((t) => t.name).join("、")}
          </div>
        )}
        {problem.techniques.length > 0 && (
          <div className="mt-1 text-sm">
            <span className="text-gray-400">技巧：</span>
            {problem.techniques.map((t) => t.name).join("、")}
          </div>
        )}
        {problem.note && (
          <div className="mt-3 text-sm">
            <span className="text-gray-400">备注：</span>
            {problem.note}
          </div>
        )}
      </section>

      <div className="mt-4">
        <Link href="/problems" className="text-sm text-blue-600 hover:underline">← 返回题库</Link>
      </div>
    </div>
  );
}
