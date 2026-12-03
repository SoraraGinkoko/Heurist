"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import { ProblemContent } from "@/components/ProblemContent";
import { RichMath } from "@/components/Latex";

interface Item {
  id: number;
  seq: number;
  problem_id: number | null;
  content: string | null;
  answer: string | null;
  analysis: string | null;
  source: string | null;
  is_wrong: boolean;
  is_wrong_recent: boolean;
}

interface Book {
  id: number;
  title: string;
  created_at: string;
  items: Item[];
}

export default function AnswerBookDetailPage() {
  const params = useParams();
  const id = Number(params.id);
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [wrongSet, setWrongSet] = useState<Set<number>>(new Set());

  const load = () => {
    api.answerBooks
      .get(id)
      .then(setBook)
      .catch((e: Error) => setError(e.message));
  };

  useEffect(load, [id]);

  const toggleWrong = async (it: Item) => {
    if (!it.problem_id) return;
    try {
      if (it.is_wrong) {
        await api.wrong.remove(it.problem_id);
        setMsg(`第 ${it.seq} 题已移出错题集`);
      } else {
        await api.wrong.add(it.problem_id);
        setMsg(`第 ${it.seq} 题已加入错题集`);
      }
      setBook((b) =>
        b
          ? {
              ...b,
              items: b.items.map((x) =>
                x.id === it.id
                  ? { ...x, is_wrong: !x.is_wrong, is_wrong_recent: !it.is_wrong }
                  : x,
              ),
            }
          : b,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const startCheck = () => {
    setChecking(true);
    setMsg(null);
    // 把「本次已加入错题集」的题预勾选上，避免重复勾
    const pre = new Set<number>();
    for (const it of book?.items ?? []) {
      if (it.problem_id && it.is_wrong_recent) pre.add(it.problem_id);
    }
    setWrongSet(pre);
  };

  const cancelCheck = () => {
    setChecking(false);
    setWrongSet(new Set());
  };

  const toggleCheck = (pid: number | null) => {
    if (pid == null) return;
    setWrongSet((s) => {
      const n = new Set(s);
      if (n.has(pid)) n.delete(pid);
      else n.add(pid);
      return n;
    });
  };

  const submitCheck = async () => {
    if (!confirm(`确认提交核对？\n整卷 ${book?.items.length ?? 0} 题计入「做过」，勾选的 ${wrongSet.size} 题计入「错过」并入错题集。`))
      return;
    try {
      const r = await api.answerBooks.check(id, Array.from(wrongSet));
      setMsg(`核对已提交：${r.checked} 题计入做过，${r.wrong} 题计入错过`);
      setChecking(false);
      setWrongSet(new Set());
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const removeBook = async () => {
    if (!book) return;
    if (!confirm(`删除答案册「${book.title}」？`)) return;
    try {
      await api.answerBooks.remove(id);
      window.location.href = "/answer-books";
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (error) return <p className="rounded bg-red-50 p-4 text-sm text-danger">{error}</p>;
  if (!book) return <p className="text-sm text-muted">加载中…</p>;

  const wrongCount = book.items.filter((x) => x.is_wrong).length;

  return (
    <div className="max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{book.title}</h1>
          <p className="mt-1 text-sm text-muted">
            共 {book.items.length} 题 · 错题 {wrongCount} 题
          </p>
        </div>
        <div className="flex items-center gap-3">
          {checking ? (
            <>
              <span className="text-sm text-muted">勾选做错的题（默认全对）</span>
              <button
                className="rounded-md bg-success px-3 py-1.5 text-sm text-white hover:bg-emerald-700"
                onClick={submitCheck}
              >
                提交核对（错 {wrongSet.size}）
              </button>
              <button className="text-sm text-muted hover:underline" onClick={cancelCheck}>
                取消
              </button>
            </>
          ) : (
            <>
              <button
                className="rounded-md bg-primary px-3 py-1.5 text-sm text-white hover:bg-primary-hover"
                onClick={startCheck}
              >
                开始核对
              </button>
              <Link href="/wrong" className="text-sm text-primary hover:underline">
                去错题集 →
              </Link>
              <button
                className="rounded-md border border-line px-2 py-1 text-xs text-danger hover:bg-canvas"
                onClick={removeBook}
              >
                删除答案册
              </button>
            </>
          )}
        </div>
      </div>

      {msg && <p className="mt-2 rounded bg-primary-soft p-2 text-sm text-primary">{msg}</p>}

      <div className="mt-4 space-y-3">
        {book.items.map((it) => {
          const marked = it.problem_id != null && wrongSet.has(it.problem_id);
          return (
            <div
              key={it.id}
              className={`rounded-lg border bg-surface p-4 ${
                checking && marked ? "border-red-300" : "border-line"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="text-sm font-medium text-ink">第 {it.seq} 题</div>
                {checking ? (
                  <label className="flex shrink-0 cursor-pointer items-center gap-1 rounded-md border border-line px-2 py-1 text-xs">
                    <input
                      type="checkbox"
                      checked={marked}
                      onChange={() => toggleCheck(it.problem_id)}
                    />
                    <span className={marked ? "text-danger" : "text-muted"}>这题错了</span>
                  </label>
                ) : (
                  <button
                    className={`shrink-0 rounded-md border px-2 py-1 text-xs ${
                      it.is_wrong
                        ? "border-red-300 bg-red-50 text-danger"
                        : "border-line text-muted hover:bg-canvas"
                    }`}
                    onClick={() => toggleWrong(it)}
                  >
                    {it.is_wrong ? "已在错题集 ✓" : "加入错题集"}
                  </button>
                )}
              </div>
              <div className="mt-2 rounded border-l-4 border-blue-400 bg-canvas p-2 text-sm text-ink">
                <ProblemContent text={it.content ?? ""} />
              </div>
              <div className="mt-2 text-sm">
                <span className="text-muted">答案：</span>
                <RichMath text={it.answer ?? "（无）"} />
              </div>
              {it.analysis && (
                <div className="mt-1 text-sm text-muted">
                  <span className="text-muted">解析：</span>
                  <RichMath text={it.analysis} />
                </div>
              )}
              <div className="mt-1 text-xs text-muted">
                来源：
                {it.source === "bank" ? "题库同题" : it.source === "ai" ? "AI 策略解" : "原题答案"}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
