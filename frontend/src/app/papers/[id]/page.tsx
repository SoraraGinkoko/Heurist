"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import {
  ProblemFilterBar,
  emptyProblemFilters,
  toProblemFilters,
  type ProblemFilterValue,
} from "@/components/ProblemFilterBar";
import { useTasks } from "@/components/TaskProvider";
import { ProblemContent } from "@/components/ProblemContent";

interface Item {
  id: number;
  seq: number;
  problem_id: number;
  content: string | null;
  source_name: string | null;
  answer: string | null;
}
interface Paper {
  id: number;
  title: string;
  count: number;
  done_count: number;
  created_at: string;
  items: Item[];
}

const API_ORIGIN = (process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api").replace(
  /\/api$/,
  "",
);

export default function PaperDetailPage() {
  const { run } = useTasks();
  const params = useParams();
  const id = Number(params.id);
  const [paper, setPaper] = useState<Paper | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [blankPdf, setBlankPdf] = useState<string | null>(null);
  const [answerPdf, setAnswerPdf] = useState<string | null>(null);
  const [bookId, setBookId] = useState<number | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [adding, setAdding] = useState(false);
  const [filters, setFilters] = useState<ProblemFilterValue>({
    ...emptyProblemFilters,
    sort: "seq_asc",
  });
  const [candidates, setCandidates] = useState<{ id: number; content: string }[]>([]);
  const [picked, setPicked] = useState<Set<number>>(new Set());

  const load = useCallback(() => {
    api.papers
      .get(id)
      .then((p) => {
        setPaper(p);
        setTitleDraft(p.title);
        setBookId(p.answer_book_id ?? null);
        setBlankPdf(p.blank_pdf ?? null);
        setAnswerPdf(p.answer_pdf ?? null);
      })
      .catch((e: Error) => setError(e.message));
  }, [id]);

  useEffect(() => load(), [load]);

  const genBlank = async () => {
    setBusy("blank");
    setError(null);
    setMsg(null);
    try {
      const start = await api.papers.blankPdfAsync(id);
      const d = await run(() => api.papers.taskProgress(id, start.task_id), "空白卷");
      setBlankPdf(d.pdf_url ?? null);
      setMsg(`空白卷已生成（${d.count} 题）`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  const genAnswer = async () => {
    setBusy("answer");
    setError(null);
    setMsg(null);
    try {
      const start = await api.papers.answerBookAsync(id);
      const d = await run(() => api.papers.taskProgress(id, start.task_id), "答案册");
      setAnswerPdf(d.pdf_url ?? null);
      setBookId(d.book_id ?? null);
      setMsg(`答案册已生成（${d.count} 题）`);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(null);
    }
  };

  const saveTitle = async () => {
    try {
      await api.papers.rename(id, titleDraft.trim());
      setEditingTitle(false);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const searchCandidates = async () => {
    try {
      const r = await api.problems.list(toProblemFilters(filters, 1, 50));
      setCandidates(r.items.map((x) => ({ id: x.id, content: x.content })));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const addPicked = async () => {
    if (picked.size === 0) return;
    try {
      const r = await api.papers.addItems(id, Array.from(picked));
      setMsg(`已加 ${r.added} 题（现共 ${r.count} 题）`);
      setPicked(new Set());
      setAdding(false);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const removeItem = async (itemId: number) => {
    if (!confirm("从试卷移除这道题？")) return;
    try {
      await api.papers.removeItem(id, itemId);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (error && !paper) {
    return <p className="rounded bg-red-50 p-4 text-sm text-danger">{error}</p>;
  }
  if (!paper) return <p className="text-sm text-muted">加载中…</p>;

  return (
    <div className="max-w-3xl">
      <div className="flex items-center justify-between">
        <div className="min-w-0">
          {editingTitle ? (
            <div className="flex items-center gap-2">
              <input
                className="rounded border border-line px-2 py-1 text-sm"
                value={titleDraft}
                onChange={(e) => setTitleDraft(e.target.value)}
              />
              <button className="rounded bg-primary px-2 py-1 text-xs text-white" onClick={saveTitle}>
                保存
              </button>
              <button
                className="text-xs text-muted hover:underline"
                onClick={() => setEditingTitle(false)}
              >
                取消
              </button>
            </div>
          ) : (
            <h1
              className="truncate text-2xl font-bold"
              onDoubleClick={() => setEditingTitle(true)}
              title="双击改名"
            >
              {paper.title}
            </h1>
          )}
          <p className="mt-1 text-sm text-muted">
            {paper.count} 题 · 做过 {paper.done_count} 次
          </p>
        </div>
        <Link href="/papers" className="shrink-0 text-sm text-primary hover:underline">
          ← 返回
        </Link>
      </div>

      {error && <p className="mt-2 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}
      {adding && (
        <div className="mt-3 rounded-lg border border-line bg-surface p-3">
          <ProblemFilterBar
            compact
            value={filters}
            onChange={(patch) => setFilters((v) => ({ ...v, ...patch }))}
            onReset={() => setFilters({ ...emptyProblemFilters, sort: "seq_asc" })}
          />
          <div className="mt-2 flex items-center gap-2">
            <button
              className="rounded-md bg-primary px-3 py-1.5 text-sm text-white hover:bg-primary-hover"
              onClick={searchCandidates}
            >
              搜索
            </button>
            <button
              className="rounded-md bg-success px-3 py-1.5 text-sm text-white hover:bg-emerald-700 disabled:opacity-50"
              disabled={picked.size === 0}
              onClick={addPicked}
            >
              加入试卷（{picked.size}）
            </button>
          </div>
          <div className="mt-2 max-h-64 space-y-1 overflow-y-auto">
            {candidates.map((x) => (
              <label key={x.id} className="flex items-start gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={picked.has(x.id)}
                  onChange={() =>
                    setPicked((s) => {
                      const n = new Set(s);
                      if (n.has(x.id)) n.delete(x.id);
                      else n.add(x.id);
                      return n;
                    })
                  }
                />
                <span className="line-clamp-2">
                  #{x.id} {x.content.slice(0, 120)}
                </span>
              </label>
            ))}
          </div>
        </div>
      )}
      {msg && <p className="mt-2 rounded bg-primary-soft p-2 text-sm text-primary">{msg}</p>}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          className="rounded-md bg-primary px-3 py-1.5 text-sm text-white hover:bg-primary-hover disabled:opacity-50"
          disabled={busy !== null}
          onClick={genBlank}
        >
          {busy === "blank" ? "排版中…" : "生成空白卷"}
        </button>
        <button
          className="rounded-md bg-success px-3 py-1.5 text-sm text-white hover:bg-emerald-700 disabled:opacity-50"
          disabled={busy !== null}
          onClick={genAnswer}
        >
          {busy === "answer" ? "解析中…" : "生成答案册"}
        </button>
        <button
          className="rounded-md border border-line px-3 py-1.5 text-sm hover:bg-canvas"
          onClick={() => setAdding((v) => !v)}
        >
          {adding ? "收起加题" : "加题"}
        </button>
        {blankPdf && (
          <a
            className="rounded-md border border-line px-3 py-1.5 text-sm hover:bg-canvas"
            href={`${API_ORIGIN}${blankPdf}?v=${Date.now()}`}
            target="_blank"
            rel="noreferrer"
          >
            打开空白卷
          </a>
        )}
        {answerPdf && (
          <a
            className="rounded-md border border-emerald-300 px-3 py-1.5 text-sm text-success hover:bg-emerald-50"
            href={`${API_ORIGIN}${answerPdf}?v=${Date.now()}`}
            target="_blank"
            rel="noreferrer"
          >
            打开答案册 PDF
          </a>
        )}
        {bookId != null && (
          <Link
            className="rounded-md border border-blue-300 px-3 py-1.5 text-sm text-primary hover:bg-primary-soft"
            href={`/answer-books/${bookId}`}
          >
            核对答案 →
          </Link>
        )}
      </div>

      <div className="mt-4 space-y-2">
        {paper.items.map((it) => (
          <div key={it.id} className="rounded-lg border border-line bg-surface p-3">
            <div className="mb-1 flex items-center justify-between text-xs text-muted">
              <span>
                第 {it.seq} 题 · #{it.problem_id}
                {it.source_name ? ` · ${it.source_name}` : ""}
              </span>
              <button className="text-red-400 hover:underline" onClick={() => removeItem(it.id)}>
                从试卷移除
              </button>
            </div>
            <div className="text-sm text-ink">
              <ProblemContent text={it.content ?? ""} />
            </div>
          </div>
        ))}
        {paper.items.length === 0 && <p className="text-sm text-muted">试卷为空</p>}
      </div>
    </div>
  );
}
