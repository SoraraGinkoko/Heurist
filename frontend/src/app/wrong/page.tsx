"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { RichMath } from "@/components/Latex";
import { ProblemContent } from "@/components/ProblemContent";

interface WrongRow {
  problem_id: number;
  content: string | null;
  answer: string | null;
  created_at: string;
}

export default function WrongPage() {
  const [rows, setRows] = useState<WrongRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.wrong.list().then(setRows).catch((e) => setError(e.message));
  }, []);

  useEffect(() => load(), [load]);

  const remove = async (pid: number) => {
    try {
      await api.wrong.remove(pid);
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">错题集</h1>
      <p className="mt-1 text-sm text-muted">在答案册里勾选的错题会收在这里。</p>
      {error && <p className="mt-2 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}

      <div className="mt-4 space-y-3">
        {rows.map((r) => (
          <div key={r.problem_id} className="rounded-lg border border-line bg-surface p-4">
            <div className="flex items-start justify-between gap-3">
              <Link
                href={`/problems/${r.problem_id}`}
                className="text-sm font-medium text-primary hover:underline"
              >
                题目 #{r.problem_id}
              </Link>
              <button
                className="shrink-0 rounded-md border border-line px-2 py-1 text-xs text-muted hover:bg-canvas"
                onClick={() => remove(r.problem_id)}
              >
                移出
              </button>
            </div>
            <div className="mt-2 text-sm text-ink">
              <ProblemContent text={r.content ?? ""} />
            </div>
            <div className="mt-1 text-sm text-muted">
              答案：<RichMath text={r.answer ?? "（无）"} />
            </div>
          </div>
        ))}
        {rows.length === 0 && (
          <p className="text-sm text-muted">
            还没有错题。去 <Link href="/answer-books" className="text-primary">答案册</Link> 勾选吧。
          </p>
        )}
      </div>
    </div>
  );
}
