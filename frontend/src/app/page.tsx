"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function DashboardPage() {
  const [total, setTotal] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.problems
      .list({ page: 1, page_size: 1 })
      .then((r) => setTotal(r.total))
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-bold">Dashboard</h1>
      <p className="mt-1 text-sm text-gray-500">个人考研数学 AI 学习系统 · 第一阶段</p>

      {error && <p className="mt-4 rounded bg-red-50 p-3 text-sm text-red-600">{error}</p>}

      <div className="mt-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <div className="rounded-lg border border-gray-200 bg-white p-5">
          <div className="text-sm text-gray-500">题库总量</div>
          <div className="mt-1 text-3xl font-bold">{total ?? "—"}</div>
        </div>
        <div className="rounded-lg border border-gray-200 bg-white p-5">
          <div className="text-sm text-gray-500">错题 / 训练 / 相似题</div>
          <div className="mt-1 text-sm text-gray-400">后续阶段启用</div>
        </div>
        <div className="rounded-lg border border-gray-200 bg-white p-5">
          <div className="text-sm text-gray-500">快速开始</div>
          <Link href="/problems/new" className="mt-2 inline-block text-sm font-medium text-blue-600 hover:underline">
            新建一道题 →
          </Link>
        </div>
      </div>
    </div>
  );
}
