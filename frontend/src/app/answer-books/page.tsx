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
  const [selected, setSelected] = useState<Set<number>>(new Set());

  const load = useCallback(() => {
    api.answerBooks
      .list()
      .then((r) => {
        setBooks(r);
        setSelected(new Set());
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(() => load(), [load]);

  const toggle = (id: number) => {
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  };

  const allSelected = books.length > 0 && selected.size === books.length;
  const toggleAll = () => setSelected(allSelected ? new Set() : new Set(books.map((b) => b.id)));

  const removeSelected = async () => {
    if (selected.size === 0) return;
    if (!confirm(`删除选中的 ${selected.size} 个答案册？`)) return;
    try {
      await api.answerBooks.bulkDelete(Array.from(selected));
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const removeOne = async (id: number) => {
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

      <div className="mt-4 flex items-center gap-3 text-sm">
        <label className="flex cursor-pointer items-center gap-1 text-muted">
          <input type="checkbox" checked={allSelected} onChange={toggleAll} />
          全选
        </label>
        <button
          className="rounded-md border border-line px-3 py-1 text-danger hover:bg-canvas disabled:opacity-40"
          disabled={selected.size === 0}
          onClick={removeSelected}
        >
          删除选中（{selected.size}）
        </button>
      </div>

      <div className="mt-2 space-y-2">
        {books.map((b) => (
          <div key={b.id} className="flex items-center gap-2">
            <input
              type="checkbox"
              className="shrink-0"
              checked={selected.has(b.id)}
              onChange={() => toggle(b.id)}
            />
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
              onClick={() => removeOne(b.id)}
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
