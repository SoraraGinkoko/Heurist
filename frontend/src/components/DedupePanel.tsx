"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ProblemContent } from "@/components/ProblemContent";

interface DupProblem {
  id: number;
  content: string;
  source_name: string | null;
  review_status: string;
  created_at: string;
}

interface DupGroup {
  similarity: number;
  problems: DupProblem[];
}

export function DedupePanel({ onDeleted }: { onDeleted?: () => void }) {
  const [groups, setGroups] = useState<DupGroup[]>([]);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [maxHamming, setMaxHamming] = useState(3);
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoading(true);
    setError(null);
    api.problems
      .duplicates(maxHamming)
      .then((r) => {
        setGroups(r.groups);
        setTotal(r.total);
        // 默认保留每组第一题（id 最小），其余勾选待删
        const next = new Set<number>();
        for (const g of r.groups) {
          g.problems.slice(1).forEach((p) => next.add(p.id));
        }
        setSelected(next);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [maxHamming]);

  useEffect(() => load(), [load]);

  const toggle = (id: number) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const removeSelected = async () => {
    if (selected.size === 0) return;
    if (!confirm(`删除选中的 ${selected.size} 道题？不可恢复。`)) return;
    try {
      const r = await api.problems.dedupeDelete(Array.from(selected));
      setMsg(`已删除 ${r.deleted} 道题`);
      load();
      onDeleted?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          className="rounded-md bg-primary px-3 py-1.5 text-sm text-white hover:bg-primary-hover disabled:opacity-50"
          disabled={loading}
          onClick={load}
        >
          {loading ? "扫描中…" : "重新扫描"}
        </button>
        <label className="flex items-center gap-1 text-sm text-muted">
          相似阈值
          <input
            type="number"
            min={0}
            max={16}
            className="w-16 rounded border border-line px-2 py-1 text-sm"
            value={maxHamming}
            onChange={(e) => setMaxHamming(Number(e.target.value))}
          />
          <span className="text-xs text-muted">（越小越严格，默认 3）</span>
        </label>
        <button
          className="rounded-md bg-danger px-3 py-1.5 text-sm text-white hover:bg-red-700 disabled:opacity-40"
          disabled={selected.size === 0}
          onClick={removeSelected}
        >
          删除选中（{selected.size}）
        </button>
        <span className="text-sm text-muted">
          共 {total} 题 / {groups.length} 组重复
        </span>
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}
      {msg && <p className="mt-3 rounded bg-green-50 p-2 text-sm text-green-700">{msg}</p>}

      <div className="mt-3 max-h-[55vh] space-y-3 overflow-y-auto pr-1">
        {groups.length === 0 && !loading && (
          <p className="text-sm text-muted">没有发现重复题目</p>
        )}
        {groups.map((g, gi) => (
          <div key={gi} className="rounded-lg border border-line bg-surface p-3">
            <div className="mb-2 flex items-center gap-2 text-xs text-muted">
              <span className="rounded bg-yellow-100 px-2 py-0.5 text-yellow-700">
                相似度 {(g.similarity * 100).toFixed(0)}%
              </span>
              <span>{g.problems.length} 道</span>
            </div>
            <div className="space-y-2">
              {g.problems.map((p) => (
                <label
                  key={p.id}
                  className={`flex cursor-pointer gap-2 rounded border p-2 ${
                    selected.has(p.id) ? "border-red-300 bg-red-50" : "border-line"
                  }`}
                >
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={selected.has(p.id)}
                    onChange={() => toggle(p.id)}
                  />
                  <div className="min-w-0">
                    <div className="text-xs text-muted">
                      #{p.id}
                      {p.source_name ? ` · ${p.source_name}` : ""}
                      {selected.has(p.id) ? " · 将删除" : " · 保留"}
                    </div>
                    <div className="mt-1 text-sm text-ink">
                      <ProblemContent text={p.content} />
                    </div>
                  </div>
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
