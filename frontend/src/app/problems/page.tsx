"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Chapter, KnowledgePoint, Problem, QuestionType, Subject } from "@/lib/types";
import { RichMath } from "@/components/Latex";
import { useTasks } from "@/components/TaskProvider";
import { DedupePanel } from "@/components/DedupePanel";

const REVIEW_LABELS: Record<string, string> = {
  draft: "草稿",
  pending: "待审核",
  confirmed: "已确认",
};

export default function ProblemsPage() {
  const { track } = useTasks();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [knowledgePoints, setKnowledgePoints] = useState<KnowledgePoint[]>([]);
  const [questionTypes, setQuestionTypes] = useState<QuestionType[]>([]);

  const [q, setQ] = useState("");
  const [subjectId, setSubjectId] = useState<number | "">("");
  const [chapterId, setChapterId] = useState<number | "">("");
  const [kpId, setKpId] = useState<number | "">("");
  const [qtId, setQtId] = useState<number | "">("");
  const [difficulty, setDifficulty] = useState<number | "">("");
  const [reviewStatus, setReviewStatus] = useState("");
  const [isFavorite, setIsFavorite] = useState<"all" | "true" | "false">("all");
  const [strategyAnalyzed, setStrategyAnalyzed] = useState<"all" | "true" | "false">("all");
  const [hasAnswer, setHasAnswer] = useState<"all" | "true" | "false">("all");

  const [page, setPage] = useState(1);
  const [items, setItems] = useState<Problem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [analyzingBatch, setAnalyzingBatch] = useState(false);
  const [batchProgress, setBatchProgress] = useState(0);
  const [batchStage, setBatchStage] = useState("");
  const [batchMsg, setBatchMsg] = useState<string | null>(null);
  const [showDedupe, setShowDedupe] = useState(false);

  const pageSize = 20;

  useEffect(() => {
    api.taxonomy.subjects().then(setSubjects).catch(() => {});
    api.taxonomy.chapters().then(setChapters).catch(() => {});
    api.taxonomy.knowledgePoints().then(setKnowledgePoints).catch(() => {});
    api.taxonomy.questionTypes().then(setQuestionTypes).catch(() => {});
  }, []);

  const load = useCallback(() => {
    setError(null);
    api.problems
      .list({
        page,
        page_size: pageSize,
        q: q || undefined,
        subject_id: subjectId === "" ? undefined : subjectId,
        chapter_id: chapterId === "" ? undefined : chapterId,
        knowledge_point_id: kpId === "" ? undefined : kpId,
        question_type_id: qtId === "" ? undefined : qtId,
        difficulty: difficulty === "" ? undefined : difficulty,
        review_status: reviewStatus || undefined,
        is_favorite: isFavorite === "all" ? undefined : isFavorite === "true",
        strategy_analyzed: strategyAnalyzed === "all" ? undefined : strategyAnalyzed === "true",
        has_answer: hasAnswer === "all" ? undefined : hasAnswer === "true",
      })
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
      })
      .catch((e) => setError(e.message));
  }, [page, q, subjectId, chapterId, kpId, qtId, difficulty, reviewStatus, isFavorite, strategyAnalyzed, hasAnswer]);

  useEffect(() => {
    load();
  }, [load]);

  const resetPage = () => setPage(1);

  const toggleSelect = (id: number) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const toggleAll = () =>
    setSelected((prev) =>
      prev.size === items.length ? new Set() : new Set(items.map((p) => p.id)),
    );

  const analyzeSelected = async () => {
    const ids = Array.from(selected);
    if (ids.length === 0) return;
    setAnalyzingBatch(true);
    setBatchMsg(null);
    setBatchProgress(0);
    setBatchStage("准备中…");
    try {
      const start = await api.techniques.extractBatch(ids);
      track("strategy", start.task_id, "策略提取");
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const data = await api.techniques.batchProgress(start.task_id);
        setBatchProgress(data.progress ?? 0);
        setBatchStage(data.stage ?? "");
        if (data.status === "done") {
          const r = data.result;
          setBatchMsg(
            `完成：新建 ${r?.created ?? 0} 条，并入 ${r?.merged ?? 0} 条${
              r?.errors?.length ? `，${r.errors.length} 题失败` : ""
            }`,
          );
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "分析失败");
      }
    } catch (e) {
      setBatchMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setAnalyzingBatch(false);
    }
  };

  const subjectName = (id: number | null) => subjects.find((s) => s.id === id)?.name ?? "—";
  const chapterName = (id: number | null) => chapters.find((c) => c.id === id)?.name ?? "—";

  const selectCls = "rounded-md border border-gray-300 px-2 py-1.5 text-sm";
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">题库</h1>
        <div className="flex items-center gap-2">
          <button
            className="rounded-md border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            onClick={() => setShowDedupe(true)}
          >
            去重扫描
          </button>
          <Link href="/problems/new" className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
            + 新建题目
          </Link>
        </div>
      </div>

      {/* 筛选栏 */}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          className="rounded-md bg-purple-600 px-3 py-1.5 text-sm text-white hover:bg-purple-700 disabled:opacity-40"
          disabled={selected.size === 0 || analyzingBatch}
          onClick={analyzeSelected}
        >
          {analyzingBatch ? "分析中…" : `批量提取策略（${selected.size}）`}
        </button>
        <Link href="/strategies" className="text-sm text-blue-600 underline">策略库 →</Link>
        {analyzingBatch && (
          <span className="text-sm text-gray-500">{batchStage} {batchProgress}%</span>
        )}
        {batchMsg && <span className="text-sm text-blue-700">{batchMsg}</span>}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <input
          className="w-56 rounded-md border border-gray-300 px-2 py-1.5 text-sm"
          placeholder="搜索题目 / 来源 / 解析…"
          value={q}
          onChange={(e) => { setQ(e.target.value); resetPage(); }}
        />
        <select className={selectCls} value={subjectId} onChange={(e) => { setSubjectId(e.target.value === "" ? "" : Number(e.target.value)); setChapterId(""); setKpId(""); resetPage(); }}>
          <option value="">全部科目</option>
          {subjects.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select>
        <select className={selectCls} value={chapterId} onChange={(e) => { setChapterId(e.target.value === "" ? "" : Number(e.target.value)); setKpId(""); resetPage(); }}>
          <option value="">全部章节</option>
          {chapters.filter((c) => subjectId === "" || c.subject_id === subjectId).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
        <select className={selectCls} value={kpId} onChange={(e) => { setKpId(e.target.value === "" ? "" : Number(e.target.value)); resetPage(); }}>
          <option value="">全部知识点</option>
          {knowledgePoints.filter((k) => chapterId === "" || k.chapter_id === chapterId).map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}
        </select>
        <select className={selectCls} value={qtId} onChange={(e) => { setQtId(e.target.value === "" ? "" : Number(e.target.value)); resetPage(); }}>
          <option value="">全部题型</option>
          {questionTypes.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <select className={selectCls} value={difficulty} onChange={(e) => { setDifficulty(e.target.value === "" ? "" : Number(e.target.value)); resetPage(); }}>
          <option value="">全部难度</option>
          {[1, 2, 3, 4, 5].map((d) => <option key={d} value={d}>难度 {d}</option>)}
        </select>
        <select className={selectCls} value={reviewStatus} onChange={(e) => { setReviewStatus(e.target.value); resetPage(); }}>
          <option value="">全部状态</option>
          <option value="draft">草稿</option>
          <option value="pending">待审核</option>
          <option value="confirmed">已确认</option>
        </select>
        <select className={selectCls} value={isFavorite} onChange={(e) => { setIsFavorite(e.target.value as "all" | "true" | "false"); resetPage(); }}>
          <option value="all">收藏/全部</option>
          <option value="true">仅收藏</option>
          <option value="false">未收藏</option>
        </select>
        <select className={selectCls} value={strategyAnalyzed} onChange={(e) => { setStrategyAnalyzed(e.target.value as "all" | "true" | "false"); resetPage(); }}>
          <option value="all">策略/全部</option>
          <option value="false">未分析策略</option>
          <option value="true">已分析策略</option>
        </select>
        <select className={selectCls} value={hasAnswer} onChange={(e) => { setHasAnswer(e.target.value as "all" | "true" | "false"); resetPage(); }}>
          <option value="all">答案/全部</option>
          <option value="false">无答案</option>
          <option value="true">有答案</option>
        </select>
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-3 text-sm text-red-600">{error}</p>}

      {/* 列表 */}
      <div className="mt-4 overflow-hidden rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200 bg-gray-50 text-left text-xs text-gray-500">
            <tr>
              <th className="px-2 py-2">
                <input
                  type="checkbox"
                  checked={items.length > 0 && selected.size === items.length}
                  onChange={toggleAll}
                />
              </th>
              <th className="px-4 py-2">题目</th>
              <th className="px-4 py-2">科目/章节</th>
              <th className="px-4 py-2">难度</th>
              <th className="px-4 py-2">状态</th>
              <th className="px-4 py-2">来源</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan={6} className="px-4 py-8 text-center text-gray-400">暂无题目</td></tr>
            ) : (
              items.map((p) => (
                <tr key={p.id} className="border-b border-gray-100 hover:bg-gray-50">
                  <td className="px-2 py-3">
                    <input
                      type="checkbox"
                      checked={selected.has(p.id)}
                      onChange={() => toggleSelect(p.id)}
                    />
                  </td>
                  <td className="px-4 py-3">
                    <Link href={`/problems/${p.id}`} className="font-medium text-blue-600 hover:underline">
                      {p.is_favorite && "★ "}#{p.id}
                    </Link>
                    <span className="ml-2 inline-flex flex-wrap gap-1 align-middle text-xs">
                      <span className={p.strategy_analyzed ? "rounded bg-green-50 px-1.5 py-0.5 text-green-700" : "rounded bg-gray-100 px-1.5 py-0.5 text-gray-500"}>
                        {p.strategy_analyzed ? "策略已分析" : "策略未分析"}
                      </span>
                      {p.has_answer === false && <span className="rounded bg-yellow-50 px-1.5 py-0.5 text-yellow-700">无答案</span>}
                      {p.has_analysis === false && <span className="rounded bg-orange-50 px-1.5 py-0.5 text-orange-700">无解析</span>}
                      {p.strategy_eligible === false ? (
                        <span className="rounded bg-gray-100 px-1.5 py-0.5 text-gray-500">不可分析</span>
                      ) : (
                        <span className="rounded bg-blue-50 px-1.5 py-0.5 text-blue-700">可分析</span>
                      )}
                      {p.solution_source === "ai" && (
                        <span className="rounded bg-red-50 px-1.5 py-0.5 text-red-600">AI答案</span>
                      )}
                    </span>
                    <div className="mt-1 line-clamp-2 text-gray-700"><RichMath text={p.content} /></div>
                  </td>
                  <td className="px-4 py-3 text-gray-600">
                    {subjectName(p.subject_id)} / {chapterName(p.chapter_id)}
                  </td>
                  <td className="px-4 py-3">{p.difficulty}</td>
                  <td className="px-4 py-3">{REVIEW_LABELS[p.review_status] ?? p.review_status}</td>
                  <td className="px-4 py-3 text-gray-500">{p.source_name ?? "—"}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* 分页 */}
      <div className="mt-4 flex items-center justify-between text-sm text-gray-600">
        <span>共 {total} 题</span>
        <div className="flex items-center gap-2">
          <button
            className="rounded border border-gray-300 px-3 py-1 disabled:opacity-40"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            上一页
          </button>
          <span>{page} / {totalPages}</span>
          <button
            className="rounded border border-gray-300 px-3 py-1 disabled:opacity-40"
            disabled={page >= totalPages}
            onClick={() => setPage(page + 1)}
          >
            下一页
          </button>
        </div>
      </div>

      {showDedupe && (
        <div
          className="fixed inset-0 z-40 flex items-start justify-center bg-black/40 p-6"
          onClick={() => setShowDedupe(false)}
        >
          <div
            className="w-full max-w-3xl rounded-xl bg-white p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold">题库去重</h2>
              <button
                className="text-sm text-gray-500 hover:underline"
                onClick={() => setShowDedupe(false)}
              >
                关闭
              </button>
            </div>
            <DedupePanel onDeleted={load} />
          </div>
        </div>
      )}
    </div>
  );
}
