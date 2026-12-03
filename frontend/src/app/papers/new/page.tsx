"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { RichMath } from "@/components/Latex";

interface P {
  id: number;
  content: string;
  source_name?: string | null;
}
interface Source {
  source_name: string;
  count: number;
}

const PAGE_SIZE = 30;

export default function NewPaperPage() {
  const router = useRouter();
  const [sources, setSources] = useState<Source[]>([]);
  const [source, setSource] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<P[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [cart, setCart] = useState<P[]>([]);
  const [title, setTitle] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.problems
      .sources()
      .then(setSources)
      .catch(() => {});
  }, []);

  const load = useCallback(() => {
    setLoading(true);
    api.problems
      .list({ page, page_size: PAGE_SIZE, q: q || undefined, source_name: source || undefined, sort: source ? "seq_asc" : undefined })
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
      })
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [page, q, source]);

  useEffect(() => load(), [load]);

  const inCart = (id: number) => cart.some((c) => c.id === id);

  const add = (p: P) => {
    if (inCart(p.id)) return;
    setCart((c) => [...c, p]);
  };
  const addMany = (list: P[]) => {
    setCart((c) => {
      const have = new Set(c.map((x) => x.id));
      return [...c, ...list.filter((p) => !have.has(p.id))];
    });
  };
  const removeFromCart = (id: number) => setCart((c) => c.filter((x) => x.id !== id));

  const addAllFiltered = async () => {
    setError(null);
    try {
      let pageNo = 1;
      const all: P[] = [];
      for (;;) {
        const r = await api.problems.list({
          page: pageNo,
          page_size: 100,
          q: q || undefined,
          source_name: source || undefined,
          sort: source ? "seq_asc" : undefined,
        });
        all.push(...r.items);
        if (all.length >= r.total || r.items.length === 0) break;
        pageNo += 1;
      }
      addMany(all);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const save = async () => {
    if (cart.length === 0) return;
    setSaving(true);
    setError(null);
    try {
      const r = await api.papers.create(title.trim(), cart.map((c) => c.id));
      router.push(`/papers/${r.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  };

  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div>
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">新建试卷</h1>
        <span className="text-sm text-muted">已选 {cart.length} 题</span>
      </div>

      {error && <p className="mt-2 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}

      <div className="mt-3 flex gap-4">
        {/* 左：题库 */}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <select
              className="rounded-md border border-line px-2 py-1.5 text-sm"
              value={source}
              onChange={(e) => {
                setSource(e.target.value);
                setPage(1);
              }}
            >
              <option value="">全部来源</option>
              {sources.map((s) => (
                <option key={s.source_name} value={s.source_name}>
                  {s.source_name}（{s.count}）
                </option>
              ))}
            </select>
            <input
              className="w-48 rounded-md border border-line px-2 py-1.5 text-sm"
              placeholder="搜索题干…"
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setPage(1);
              }}
            />
            <button
              className="rounded-md border border-line bg-surface px-3 py-1.5 text-sm hover:bg-canvas"
              onClick={addAllFiltered}
            >
              把当前结果全加入
            </button>
            <span className="text-sm text-muted">共 {total} 题</span>
          </div>

          <div className="mt-2 max-h-[65vh] space-y-2 overflow-y-auto pr-1">
            {items.map((p) => (
              <div
                key={p.id}
                className={`rounded-lg border p-3 ${
                  inCart(p.id) ? "border-green-300 bg-green-50" : "border-line bg-surface"
                }`}
              >
                <div className="mb-1 flex items-center justify-between text-xs text-muted">
                  <span>
                    #{p.id}
                    {p.source_name ? ` · ${p.source_name}` : ""}
                  </span>
                  <button
                    className="rounded bg-primary px-2 py-0.5 text-white hover:bg-primary-hover disabled:opacity-40"
                    disabled={inCart(p.id)}
                    onClick={() => add(p)}
                  >
                    {inCart(p.id) ? "已加入" : "加入"}
                  </button>
                </div>
                <div className="line-clamp-3 text-sm text-ink">
                  <RichMath text={p.content ?? ""} />
                </div>
              </div>
            ))}
            {items.length === 0 && !loading && (
              <p className="text-sm text-muted">没有匹配的题目</p>
            )}
          </div>

          <div className="mt-2 flex items-center gap-2 text-sm">
            <button
              className="rounded border px-2 py-0.5 disabled:opacity-40"
              disabled={page <= 1}
              onClick={() => setPage((x) => Math.max(1, x - 1))}
            >
              上一页
            </button>
            <span>
              {page} / {pageCount}
            </span>
            <button
              className="rounded border px-2 py-0.5 disabled:opacity-40"
              disabled={page >= pageCount}
              onClick={() => setPage((x) => Math.min(pageCount, x + 1))}
            >
              下一页
            </button>
          </div>
        </div>

        {/* 右：试卷篮 */}
        <div className="w-80 shrink-0">
          <div className="rounded-lg border border-line bg-surface p-3">
            <input
              className="w-full rounded border border-line px-2 py-1.5 text-sm"
              placeholder="试卷名称（留空自动生成）"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
            <div className="mt-2 text-sm text-muted">已选 {cart.length} 题</div>
            <div className="mt-2 max-h-[55vh] space-y-1 overflow-y-auto">
              {cart.map((c, i) => (
                <div
                  key={c.id}
                  className="flex items-center gap-2 rounded border border-line px-2 py-1 text-xs"
                >
                  <span className="text-muted">{i + 1}.</span>
                  <span className="min-w-0 flex-1 truncate">
                    {(c.content ?? "").replace(/\s+/g, " ").slice(0, 40)}
                  </span>
                  <button
                    className="shrink-0 text-red-400 hover:underline"
                    onClick={() => removeFromCart(c.id)}
                  >
                    移除
                  </button>
                </div>
              ))}
              {cart.length === 0 && (
                <p className="text-xs text-muted">左侧点「加入」把题目放进来</p>
              )}
            </div>
            <button
              className="mt-3 w-full rounded-md bg-success px-2 py-2 text-sm text-white hover:bg-emerald-700 disabled:opacity-40"
              disabled={cart.length === 0 || saving}
              onClick={save}
            >
              {saving ? "保存中…" : `保存试卷（${cart.length} 题）`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
