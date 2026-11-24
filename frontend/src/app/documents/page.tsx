"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { RichMath } from "@/components/Latex";

interface Doc {
  id: number;
  title: string;
  doc_type: string | null;
  source_name: string | null;
  created_at: string;
}
interface Chunk {
  id: number;
  parent_id: number | null;
  heading: string | null;
  content: string;
  primary_type: string | null;
  tags: string[] | null;
  order_index: number;
}

const TYPE_LABELS: Record<string, string> = {
  problem: "题目",
  solution: "解答",
  lecture_method: "方法",
  definition: "定义",
  theorem: "定理",
  formula: "公式",
  common_form: "常见形式",
  other: "其他",
};

export default function DocumentsPage() {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [docId, setDocId] = useState<number | null>(null);
  const [chunks, setChunks] = useState<Chunk[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [docType, setDocType] = useState("lecture");

  const loadDocs = useCallback(() => {
    api.documents.list().then(setDocs).catch((e) => setError(e.message));
  }, []);

  useEffect(() => loadDocs(), [loadDocs]);

  const loadChunks = useCallback((id: number) => {
    setDocId(id);
    api.documents.chunks(id).then(setChunks).catch((e) => setError(e.message));
  }, []);

  const upload = async (file: File) => {
    setBusy(true);
    setMsg(null);
    setError(null);
    try {
      if (file.name.toLowerCase().endsWith(".pdf")) {
        const r = await api.documents.importPdf(file, docType);
        setMsg(`已入库 ${r.chunks} 块（MinerU 解析）`);
        loadDocs();
        loadChunks(r.id);
      } else {
        const text = await file.text();
        const r = await api.documents.create({
          title: file.name,
          markdown: text,
          doc_type: docType,
          source_name: file.name,
        });
        setMsg(`已入库 ${r.chunks} 块`);
        loadDocs();
        loadChunks(r.id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const extractStrategy = async (chunkId: number) => {
    try {
      const r = await api.techniques.extractFromChunk(chunkId);
      setMsg(`策略：新建 ${r.created.length}，并入 ${r.merged.length}，跳过 ${r.skipped.length}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const extractKnowledge = async (chunkId: number) => {
    try {
      const r = await api.knowledge.extractFromChunk(chunkId);
      setMsg(`知识点：新增内容 ${r.contents} 条，新建知识点 ${r.new_kps.length} 个`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="max-w-5xl">
      <h1 className="text-2xl font-bold">资料</h1>
      <p className="mt-1 text-sm text-gray-500">
        上传 PDF / Markdown，自动分块 + 多标签分类；讲义块可提取策略与知识点。
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <select
          className="rounded-md border border-gray-300 px-2 py-1.5 text-sm"
          value={docType}
          onChange={(e) => setDocType(e.target.value)}
        >
          <option value="lecture">讲义</option>
          <option value="problems">题目集</option>
          <option value="with_solutions">带解析</option>
          <option value="notes">笔记</option>
        </select>
        <input
          type="file"
          accept=".pdf,.md,.txt"
          className="text-sm"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) upload(f);
          }}
        />
        {busy && <span className="text-sm text-gray-500">处理中…（PDF 约 1–3 分钟）</span>}
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}
      {msg && <p className="mt-3 rounded bg-blue-50 p-2 text-sm text-blue-700">{msg}</p>}

      <div className="mt-4 flex gap-4">
        <div className="w-56 shrink-0 space-y-1">
          <div className="text-xs font-medium text-gray-400">文档</div>
          {docs.map((d) => (
            <button
              key={d.id}
              className={`block w-full truncate rounded px-2 py-1 text-left text-sm ${
                docId === d.id ? "bg-blue-50 text-blue-700" : "text-gray-600 hover:bg-gray-100"
              }`}
              onClick={() => loadChunks(d.id)}
            >
              #{d.id} {d.title}
            </button>
          ))}
          {docs.length === 0 && <p className="text-sm text-gray-400">暂无文档</p>}
        </div>

        <div className="min-w-0 flex-1 space-y-2">
          {chunks.map((c) => (
            <div
              key={c.id}
              className={`rounded-lg border bg-white p-3 ${
                c.parent_id ? "ml-4 border-gray-100" : "border-gray-200"
              }`}
            >
              <div className="mb-1 flex flex-wrap items-center gap-1 text-xs">
                <span className="rounded bg-gray-100 px-1.5 py-0.5 text-gray-600">#{c.id}</span>
                <span className="rounded bg-blue-50 px-1.5 py-0.5 text-blue-700">
                  {TYPE_LABELS[c.primary_type ?? "other"] ?? c.primary_type}
                </span>
                {(c.tags ?? [])
                  .filter((t) => t !== c.primary_type)
                  .map((t) => (
                    <span key={t} className="rounded bg-purple-50 px-1.5 py-0.5 text-purple-700">
                      +{TYPE_LABELS[t] ?? t}
                    </span>
                  ))}
                {c.heading && <span className="text-gray-400">{c.heading}</span>}
                <span className="ml-auto flex gap-1">
                  <button
                    className="rounded bg-green-50 px-2 py-0.5 text-green-700 hover:bg-green-100"
                    onClick={() => extractStrategy(c.id)}
                  >
                    提策略
                  </button>
                  <button
                    className="rounded bg-indigo-50 px-2 py-0.5 text-indigo-700 hover:bg-indigo-100"
                    onClick={() => extractKnowledge(c.id)}
                  >
                    提知识点
                  </button>
                </span>
              </div>
              <div className="line-clamp-4 text-sm text-gray-700">
                <RichMath text={c.content} />
              </div>
            </div>
          ))}
          {docId && chunks.length === 0 && <p className="text-sm text-gray-400">该文档暂无块</p>}
        </div>
      </div>
    </div>
  );
}
