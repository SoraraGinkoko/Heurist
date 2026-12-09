"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Chapter, Problem, Subject } from "@/lib/types";
import {
  ProblemFilterBar,
  emptyProblemFilters,
  toProblemFilters,
  type ProblemFilterValue,
} from "@/components/ProblemFilterBar";
import { ProblemContent } from "@/components/ProblemContent";
import { useTasks } from "@/components/TaskProvider";
import { DedupePanel } from "@/components/DedupePanel";

const REVIEW_LABELS: Record<string, string> = {
  draft: "草稿",
  pending: "待审核",
  confirmed: "已确认",
};

export default function ProblemsPage() {
  const { run } = useTasks();
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [filters, setFilters] = useState<ProblemFilterValue>(emptyProblemFilters);

  const [page, setPage] = useState(1);
  const [items, setItems] = useState<Problem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [analyzingBatch, setAnalyzingBatch] = useState(false);
  const [batchMsg, setBatchMsg] = useState<string | null>(null);
  const [showDedupe, setShowDedupe] = useState(false);

  const pageSize = 20;

  useEffect(() => {
    api.taxonomy.subjects().then(setSubjects).catch(() => {});
    api.taxonomy.chapters().then(setChapters).catch(() => {});

  }, []);

  const load = useCallback(() => {
    setError(null);
    api.problems
      .list(toProblemFilters(filters, page, pageSize))
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
      })
      .catch((e) => setError(e.message));
  }, [page, filters]);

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

  /** 点击五角星切换收藏：先改本地（即时反馈），失败再回滚 */
  const toggleFavorite = async (p: Problem) => {
    const next = !p.is_favorite;
    setItems((prev) => prev.map((x) => (x.id === p.id ? { ...x, is_favorite: next } : x)));
    try {
      await api.problems.update(p.id, { is_favorite: next });
    } catch (e) {
      setItems((prev) => prev.map((x) => (x.id === p.id ? { ...x, is_favorite: !next } : x)));
      setError(e instanceof Error ? e.message : "收藏失败");
    }
  };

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
    try {
      const start = await api.techniques.extractBatch(ids);
      const data = await run(() => api.techniques.batchProgress(start.task_id), "策略提取");
      const r = data.result;
      setBatchMsg(
        `完成：新建 ${r?.created ?? 0} 条，并入 ${r?.merged ?? 0} 条` +
          (r?.skipped ? `，跳过 ${r.skipped} 题（已分析）` : "") +
          (r?.errors?.length ? `，${r.errors.length} 题失败` : ""),
      );
      load();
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
        {batchMsg && <span className="text-sm text-primary">{batchMsg}</span>}
      </div>

      <ProblemFilterBar
        value={filters}
        onChange={(patch) => {
          setFilters((v) => ({ ...v, ...patch }));
          resetPage();
        }}
        onReset={() => {
          setFilters(emptyProblemFilters);
          resetPage();
        }}
      />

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
              <th className="cursor-pointer px-4 py-2" onClick={() => { setFilters((v) => ({ ...v, sort: v.sort === "done_desc" ? "" : "done_desc" })); resetPage(); }}>做过{filters.sort === "done_desc" ? " ↓" : ""}</th>
              <th className="cursor-pointer px-4 py-2" onClick={() => { setFilters((v) => ({ ...v, sort: v.sort === "wrong_desc" ? "" : "wrong_desc" })); resetPage(); }}>错过{filters.sort === "wrong_desc" ? " ↓" : ""}</th>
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
                    <button
                      type="button"
                      title={p.is_favorite ? "取消收藏" : "收藏"}
                      aria-label={p.is_favorite ? "取消收藏" : "收藏"}
                      aria-pressed={p.is_favorite}
                      onClick={() => toggleFavorite(p)}
                      className={`mr-1.5 inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[15px] leading-none align-middle transition hover:scale-110 ${
                        p.is_favorite
                          ? "bg-amber-50 text-amber-500"
                          : "text-gray-300 hover:bg-canvas hover:text-amber-400"
                      }`}
                    >
                      {p.is_favorite ? "★" : "☆"}
                    </button>
                    <Link href={`/problems/${p.id}`} className="font-medium text-primary hover:underline">
                      #{p.id}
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
                    <div className="mt-1 line-clamp-2 text-ink"><ProblemContent text={p.content} /></div>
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
