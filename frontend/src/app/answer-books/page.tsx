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

  return (
    <div className="max-w-3xl">
      <h1 className="text-2xl font-bold">答案册</h1>
      <p className="mt-1 text-sm text-gray-500">
        在资料页生成答案册后，这里可以回看、勾选错题。
      </p>
      {error && <p className="mt-2 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}

      <div className="mt-4 space-y-2">
        {books.map((b) => (
          <Link
            key={b.id}
            href={`/answer-books/${b.id}`}
            className="flex items-center justify-between rounded-lg border border-gray-200 bg-white p-4 hover:border-blue-300"
          >
            <div>
              <div className="font-medium">{b.title}</div>
              <div className="text-sm text-gray-500">
                共 {b.count} 题 · {new Date(b.created_at).toLocaleString()}
              </div>
            </div>
            <span className="text-sm text-blue-600">查看 →</span>
          </Link>
        ))}
        {books.length === 0 && <p className="text-sm text-gray-400">还没有答案册</p>}
      </div>
    </div>
  );
}
