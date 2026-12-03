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
  const [sort, setSort] = useState("");
  const [isFavorite, setIsFavorite] = useState<"all" | "true" | "false">("all");
  const [strategyStatus, setStrategyStatus] = useState<
    "" | "not_analyzed" | "analyzed" | "ineligible"
  >("");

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
        strategy_status: strategyStatus || undefined,
        sort: sort || undefined,
      })
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
      })
      .catch((e) => setError(e.message));
  }, [page, q, subjectId, chapterId, kpId, qtId, difficulty, reviewStatus, isFavorite, strategyStatus, sort]);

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

  const pageAllSelected = items.length > 0 && items.every((p) => selected.has(p.id));

  const toggleAll = () => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (items.length > 0 && items.every((p) => next.has(p.id))) {
        // 取消当前页（保留其他页已选）
        items.forEach((p) => next.delete(p.id));
      } else {
        // 并入当前页（保留其他页已选）
        items.forEach((p) => next.add(p.id));
      }
      return next;
    });
  };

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
            `完成：新建 ${r?.created ?? 0} 条，并入 ${r?.merged ?? 0} 条` +
              (r?.skipped ? `，跳过 ${r.skipped} 题（已分析）` : "") +
              (r?.errors?.length ? `，${r.errors.length} 题失败` : ""),
          );
          load();
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "分析失败");
      }
    } catch (e) {
      setBatchMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setAnalyzingBatch(false);
      load();
    }
  };

  const removeSelected = async () => {
    if (selected.size === 0) return;
    if (!confirm(`删除选中的 ${selected.size} 道题？不可恢复。`)) return;
    try {
      const r = await api.problems.bulkDelete(Array.from(selected));
      setBatchMsg(`已删除 ${r.deleted} 道题`);
      setSelected(new Set());
      load();
    } catch (e) {
      setBatchMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const removeOne = async (id: number) => {
    if (!confirm(`删除题目 #${id}？不可恢复。`)) return;
    try {
      await api.problems.remove(id);
      setSelected((s) => {
        const n = new Set(s);
        n.delete(id);
        return n;
      });
      load();
    } catch (e) {
      setBatchMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const subjectName = (id: number | null) => subjects.find((s) => s.id === id)?.name ?? "—";
  const chapterName = (id: number | null) => chapters.find((c) => c.id === id)?.name ?? "—";

  const selectCls = "rounded-md border border-line px-2 py-1.5 text-sm";
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">题库</h1>
        <div className="flex items-center gap-2">
          <button
            className="rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium text-ink hover:bg-canvas"
            onClick={() => setShowDedupe(true)}
          >
            去重扫描
          </button>
          <Link href="/problems/new" className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover">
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
        <Link href="/strategies" className="text-sm text-primary underline">策略库 →</Link>
        {selected.size > 0 && (
          <>
            <button
              className="rounded border border-line bg-surface px-3 py-1.5 text-sm text-danger hover:bg-red-50"
              onClick={removeSelected}
            >
              删除选中（{selected.size}）
            </button>
            <button
              className="rounded border border-line bg-surface px-3 py-1.5 text-sm text-muted hover:bg-canvas"
              onClick={() => setSelected(new Set())}
            >
              清空选择（{selected.size}）
            </button>
          </>
        )}
        {analyzingBatch && (
          <span className="text-sm text-muted">{batchStage} {batchProgress}%</span>
        )}
        {batchMsg && <span className="text-sm text-primary">{batchMsg}</span>}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <input
          className="w-56 rounded-md border border-line px-2 py-1.5 text-sm"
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
        <select className={selectCls} value={strategyStatus} onChange={(e) => { setStrategyStatus(e.target.value as "" | "not_analyzed" | "analyzed" | "ineligible"); resetPage(); }}>
          <option value="">策略状态（全部）</option>
          <option value="not_analyzed">未分析</option>
          <option value="analyzed">已分析</option>
          <option value="ineligible">不可分析</option>
        </select>
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-3 text-sm text-danger">{error}</p>}

      {/* 列表 */}
      <div className="mt-4 overflow-hidden rounded-lg border border-line bg-surface">
        <table className="w-full text-sm">
          <thead className="border-b border-line bg-canvas text-left text-xs text-muted">
            <tr>
              <th className="px-2 py-2">
                <input
                  type="checkbox"
                  checked={pageAllSelected}
                  onChange={toggleAll}
                />
              </th>
              <th className="px-4 py-2">题目</th>
              <th className="px-4 py-2">科目/章节</th>
              <th className="px-4 py-2">难度</th>
              <th className="px-4 py-2">状态</th>
              <th className="cursor-pointer px-4 py-2" onClick={() => { setSort(sort === "done_desc" ? "" : "done_desc"); resetPage(); }}>做过{sort === "done_desc" ? " ↓" : ""}</th>
              <th className="cursor-pointer px-4 py-2" onClick={() => { setSort(sort === "wrong_desc" ? "" : "wrong_desc"); resetPage(); }}>错过{sort === "wrong_desc" ? " ↓" : ""}</th>
              <th className="px-4 py-2">来源</th>
              <th className="px-2 py-2"></th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan={9} className="px-4 py-8 text-center text-muted">暂无题目</td></tr>
            ) : (
              items.map((p) => (
                <tr key={p.id} className="border-b border-line hover:bg-canvas">
                  <td className="px-2 py-3">
                    <input
                      type="checkbox"
                      checked={selected.has(p.id)}
                      onChange={() => toggleSelect(p.id)}
                    />
                  </td>
                  <td className="px-4 py-3">
                    <Link href={`/problems/${p.id}`} className="font-medium text-primary hover:underline">
                      {p.is_favorite && "★ "}#{p.id}
                    </Link>
                    <span className="ml-2 inline-flex align-middle">
                      {p.strategy_analyzed ? (
                        <span className="rounded bg-green-50 px-1.5 py-0.5 text-xs text-green-700">已分析</span>
                      ) : p.strategy_eligible === false ? (
                        <span
                          className="rounded bg-canvas px-1.5 py-0.5 text-xs text-muted"
                          title={p.solution_source === "ai" ? "AI 生成的答案，不可分析" : "无解析，不可分析"}
                        >
                          不可分析
                        </span>
                      ) : (
                        <span className="rounded bg-canvas px-1.5 py-0.5 text-xs text-muted">未分析</span>
                      )}
                    </span>
                    <div className="mt-1 line-clamp-2 text-ink"><RichMath text={p.content} /></div>
                  </td>
                  <td className="px-4 py-3 text-muted">
                    {subjectName(p.subject_id)} / {chapterName(p.chapter_id)}
                  </td>
                  <td className="px-4 py-3">{p.difficulty}</td>
                  <td className="px-4 py-3">{REVIEW_LABELS[p.review_status] ?? p.review_status}</td>
                  <td className="px-4 py-3">{p.done_count ?? 0}</td>
                  <td className="px-4 py-3">{p.wrong_count ?? 0}</td>
                  <td className="px-4 py-3 text-muted">{p.source_name ?? "—"}</td>
                  <td className="px-2 py-3">
                    <button className="text-red-400 hover:underline" onClick={() => removeOne(p.id)}>✕</button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* 分页 */}
      <div className="mt-4 flex items-center justify-between text-sm text-muted">
        <span>共 {total} 题</span>
        <div className="flex items-center gap-2">
          <button
            className="rounded border border-line px-3 py-1 disabled:opacity-40"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            上一页
          </button>
          <span>{page} / {totalPages}</span>
          <button
            className="rounded border border-line px-3 py-1 disabled:opacity-40"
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
            className="w-full max-w-3xl rounded-xl bg-surface p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-lg font-bold">题库去重</h2>
              <button
                className="text-sm text-muted hover:underline"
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
