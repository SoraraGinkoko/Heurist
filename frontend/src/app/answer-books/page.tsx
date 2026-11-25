"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

interface BookRow {
  id: number;
  title: string;
  document_id: number | null;
  count: number;
  created_at: string;
}

export default function AnswerBooksPage() {
  const [books, setBooks] = useState<BookRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.answerBooks.list().then(setBooks).catch((e) => setError(e.message));
  }, []);

  useEffect(() => load(), [load]);

  const remove = async (id: number) => {
    if (!confirm(`删除答案册 #${id}？`)) return;
    try {
      await api.answerBooks.remove(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">答案册</h1>
      <p className="mt-1 text-sm text-muted">
        在资料页生成答案册后，这里可以回看、勾选错题。
      </p>
      {error && <p className="mt-2 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}

      <div className="mt-4 space-y-2">
        {books.map((b) => (
          <div key={b.id} className="flex items-center gap-2">
            <Link
              href={`/answer-books/${b.id}`}
              className="flex min-w-0 flex-1 items-center justify-between rounded-lg border border-line bg-surface p-4 hover:border-primary"
            >
              <div className="min-w-0">
                <div className="truncate font-medium">{b.title}</div>
                <div className="text-sm text-muted">
                  共 {b.count} 题 · {new Date(b.created_at).toLocaleString()}
                </div>
              </div>
              <span className="shrink-0 text-sm text-primary">查看 →</span>
            </Link>
            <button
              className="shrink-0 rounded-md border border-line px-2 py-1 text-xs text-danger hover:bg-canvas"
              onClick={() => remove(b.id)}
            >
              删除
            </button>
          </div>
        ))}
        {books.length === 0 && <p className="text-sm text-muted">还没有答案册</p>}
      </div>
    </div>
  );
}
