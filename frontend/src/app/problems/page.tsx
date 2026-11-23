"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Chapter, KnowledgePoint, Problem, QuestionType, Subject } from "@/lib/types";
import { RichMath } from "@/components/Latex";

const REVIEW_LABELS: Record<string, string> = {
  draft: "草稿",
  pending: "待审核",
  confirmed: "已确认",
};

export default function ProblemsPage() {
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

  const [page, setPage] = useState(1);
  const [items, setItems] = useState<Problem[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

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
      })
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
      })
      .catch((e) => setError(e.message));
  }, [page, q, subjectId, chapterId, kpId, qtId, difficulty, reviewStatus, isFavorite]);

  useEffect(() => {
    load();
  }, [load]);

  const resetPage = () => setPage(1);

  const subjectName = (id: number | null) => subjects.find((s) => s.id === id)?.name ?? "—";
  const chapterName = (id: number | null) => chapters.find((c) => c.id === id)?.name ?? "—";

  const selectCls = "rounded-md border border-gray-300 px-2 py-1.5 text-sm";
  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">题库</h1>
        <Link href="/problems/new" className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
          + 新建题目
        </Link>
      </div>

      {/* 筛选栏 */}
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
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-3 text-sm text-red-600">{error}</p>}

      {/* 列表 */}
      <div className="mt-4 overflow-hidden rounded-lg border border-gray-200 bg-white">
        <table className="w-full text-sm">
          <thead className="border-b border-gray-200 bg-gray-50 text-left text-xs text-gray-500">
            <tr>
              <th className="px-4 py-2">题目</th>
              <th className="px-4 py-2">科目/章节</th>
              <th className="px-4 py-2">难度</th>
              <th className="px-4 py-2">状态</th>
              <th className="px-4 py-2">来源</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-8 text-center text-gray-400">暂无题目</td></tr>
            ) : (
              items.map((p) => (
                <tr key={p.id} className="border-b border-gray-100 hover:bg-gray-50">
                  <td className="px-4 py-3">
                    <Link href={`/problems/${p.id}`} className="font-medium text-blue-600 hover:underline">
                      {p.is_favorite && "★ "}#{p.id}
                    </Link>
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
    </div>
  );
}
