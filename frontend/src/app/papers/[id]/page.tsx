"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import { RichMath } from "@/components/Latex";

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

  const load = useCallback(() => {
    api.papers
      .get(id)
      .then((p) => {
        setPaper(p);
        setTitleDraft(p.title);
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
      for (;;) {
        await new Promise((r) => setTimeout(r, 1200));
        const d = await api.papers.taskProgress(id, start.task_id);
        if (d.status === "done" && d.pdf_url) {
          setBlankPdf(d.pdf_url);
          setMsg(`空白卷已生成（${d.count} 题）`);
          return;
        }
        if (d.status === "error") throw new Error(d.error ?? "生成失败");
      }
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
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const d = await api.papers.taskProgress(id, start.task_id);
        if (d.status === "done" && d.pdf_url) {
          setAnswerPdf(d.pdf_url);
          setBookId(d.book_id ?? null);
          setMsg(`答案册已生成（${d.count} 题）`);
          load();
          return;
        }
        if (d.status === "error") throw new Error(d.error ?? "生成失败");
      }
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
              <RichMath text={it.content ?? ""} />
            </div>
          </div>
        ))}
        {paper.items.length === 0 && <p className="text-sm text-muted">试卷为空</p>}
      </div>
    </div>
  );
}
