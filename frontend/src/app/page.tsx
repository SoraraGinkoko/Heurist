"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

interface Stats {
  problems: number | null;
  strategies: number | null;
  wrong: number | null;
  books: number | null;
}

export default function DashboardPage() {
  const [stats, setStats] = useState<Stats>({ problems: null, strategies: null, wrong: null, books: null });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api.problems.list({ page: 1, page_size: 1 }),
      api.techniques.list(),
      api.wrong.list(),
      api.answerBooks.list(),
    ])
      .then(([p, t, w, b]) =>
        setStats({ problems: p.total, strategies: t.length, wrong: w.length, books: b.length }),
      )
      .catch((e) => setError(e.message));
  }, []);

  const cards = [
    { label: "题库题目", value: stats.problems, href: "/problems" },
    { label: "解题策略", value: stats.strategies, href: "/strategies" },
    { label: "错题", value: stats.wrong, href: "/wrong" },
    { label: "答案册", value: stats.books, href: "/answer-books" },
  ];

  const quick = [
    { label: "新建题目", desc: "手动录入一道题", href: "/problems/new" },
    { label: "资料导入", desc: "PDF / Markdown 自动分块", href: "/documents" },
    { label: "知识体系", desc: "数学二知识点树", href: "/knowledge" },
    { label: "设置", desc: "模型与 API Key", href: "/settings" },
  ];

  return (
    <div>
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <p className="mt-1 text-sm text-muted">个人考研数学 AI 学习系统</p>

      {error && (
        <p className="mt-4 rounded-lg border border-line bg-surface p-3 text-sm text-danger">{error}</p>
      )}

      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map((c) => (
          <Link
            key={c.label}
            href={c.href}
            className="rounded-xl border border-line bg-surface p-5 shadow-sm transition hover:border-primary"
          >
            <div className="text-sm text-muted">{c.label}</div>
            <div className="mt-1 text-3xl font-bold text-ink">{c.value ?? "—"}</div>
          </Link>
        ))}
      </div>

      <h2 className="mt-8 text-lg font-semibold text-ink">快速开始</h2>
      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {quick.map((q) => (
          <Link
            key={q.label}
            href={q.href}
            className="group rounded-xl border border-line bg-surface p-4 transition hover:border-primary"
          >
            <div className="font-medium text-ink group-hover:text-primary">{q.label}</div>
            <div className="mt-1 text-xs text-muted">{q.desc}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
