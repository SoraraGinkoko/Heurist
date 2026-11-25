"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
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

  useEffect(() => {
    api.answerBooks
      .get(id)
      .then(setBook)
      .catch((e) => setError(e.message));
  }, [id]);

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
        b ? { ...b, items: b.items.map((x) => (x.id === it.id ? { ...x, is_wrong: !x.is_wrong } : x)) } : b,
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (error) return <p className="rounded bg-red-50 p-4 text-sm text-red-600">{error}</p>;
  if (!book) return <p className="text-sm text-gray-400">加载中…</p>;

  const wrongCount = book.items.filter((x) => x.is_wrong).length;

  return (
    <div className="max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{book.title}</h1>
          <p className="mt-1 text-sm text-gray-500">
            共 {book.items.length} 题 · 错题 {wrongCount} 题
          </p>
        </div>
        <Link href="/wrong" className="text-sm text-blue-600 hover:underline">
          去错题集 →
        </Link>
      </div>

      {msg && <p className="mt-2 rounded bg-blue-50 p-2 text-sm text-blue-700">{msg}</p>}

      <div className="mt-4 space-y-3">
        {book.items.map((it) => (
          <div key={it.id} className="rounded-lg border border-gray-200 bg-white p-4">
            <div className="flex items-start justify-between gap-3">
              <div className="text-sm font-medium text-gray-700">第 {it.seq} 题</div>
              <button
                className={`shrink-0 rounded-md border px-2 py-1 text-xs ${
                  it.is_wrong
                    ? "border-red-300 bg-red-50 text-red-600"
                    : "border-gray-300 text-gray-500 hover:bg-gray-50"
                }`}
                onClick={() => toggleWrong(it)}
              >
                {it.is_wrong ? "已在错题集 ✓" : "加入错题集"}
              </button>
            </div>
            <div className="mt-2 rounded border-l-4 border-blue-400 bg-gray-50 p-2 text-sm text-gray-800">
              <span className="mr-2 font-medium text-blue-600">第 {it.seq} 题</span>
              <RichMath text={it.content ?? ""} />
            </div>
            <div className="mt-2 text-sm">
              <span className="text-gray-500">答案：</span>
              <RichMath text={it.answer ?? "（无）"} />
            </div>
            {it.analysis && (
              <div className="mt-1 text-sm text-gray-600">
                <span className="text-gray-500">解析：</span>
                <RichMath text={it.analysis} />
              </div>
            )}
            <div className="mt-1 text-xs text-gray-400">
              来源：{it.source === "bank" ? "题库同题" : it.source === "ai" ? "AI 策略解" : "原题答案"}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
