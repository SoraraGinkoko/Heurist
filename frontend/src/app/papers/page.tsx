"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";

interface Row {
  id: number;
  title: string;
  count: number;
  done_count: number;
  created_at: string;
}

export default function PapersPage() {
  const [papers, setPapers] = useState<Row[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.papers
      .list()
      .then(setPapers)
      .catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => load(), [load]);

  const remove = async (id: number) => {
    if (!confirm(`删除试卷 #${id}？`)) return;
    try {
      await api.papers.remove(id);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">试卷</h1>
          <p className="mt-1 text-sm text-muted">
            组卷 → 生成空白卷打印 → 生成答案册核对。
          </p>
        </div>
        <Link
          href="/papers/new"
          className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover"
        >
          + 新建试卷
        </Link>
      </div>

      {error && <p className="mt-2 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}

      <div className="mt-4 space-y-2">
        {papers.map((p) => (
          <div key={p.id} className="flex items-center gap-2">
            <Link
              href={`/papers/${p.id}`}
              className="flex min-w-0 flex-1 items-center justify-between rounded-lg border border-line bg-surface p-4 hover:border-primary"
            >
              <div className="min-w-0">
                <div className="truncate font-medium">{p.title}</div>
                <div className="text-sm text-muted">
                  {p.count} 题 · 做过 {p.done_count} 次 ·{" "}
                  {new Date(p.created_at).toLocaleString()}
                </div>
              </div>
              <span className="shrink-0 text-sm text-primary">打开 →</span>
            </Link>
            <button
              className="shrink-0 rounded-md border border-line px-2 py-1 text-xs text-danger hover:bg-canvas"
              onClick={() => remove(p.id)}
            >
              删除
            </button>
          </div>
        ))}
        {papers.length === 0 && <p className="text-sm text-muted">还没有试卷</p>}
      </div>
    </div>
  );
}
