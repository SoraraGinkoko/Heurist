"use client";

import Link from "next/link";
import { useState } from "react";
import { RichMath } from "@/components/Latex";

const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";

interface ImpSolution {
  kind: string;
  title: string | null;
  content: string;
}

interface ImpProblem {
  content: string;
  answer: string | null;
  analysis: string | null;
  solutions: ImpSolution[];
  difficulty: number;
  knowledge_points: string[];
  question_types: string[];
  source_page: number | null;
  confidence: number | null;
  notes: string | null;
}

type Status = "idle" | "analyzing" | "review" | "committing" | "done";

export default function ImportPage() {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [problems, setProblems] = useState<ImpProblem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<number | null>(null);
  const [errors, setErrors] = useState<{ page: number; error: string }[]>([]);

  const analyze = async () => {
    if (!file) return;
    setStatus("analyzing");
    setError(null);
    setCreated(null);
    setErrors([]);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${BASE}/import/analyze`, { method: "POST", body: fd });
      if (!res.ok) throw new Error(((await res.json().catch(() => ({}))) as { detail?: string }).detail ?? res.statusText);
      const data = await res.json();
      setProblems(data.problems ?? []);
      setErrors(data.errors ?? []);
      setStatus("review");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus("idle");
    }
  };

  const commit = async () => {
    setStatus("committing");
    try {
      const res = await fetch(`${BASE}/import/commit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          source_name: file?.name ?? "PDF 导入",
          pdf_file: file?.name,
          problems,
        }),
      });
      if (!res.ok) throw new Error(((await res.json().catch(() => ({}))) as { detail?: string }).detail ?? res.statusText);
      const data = await res.json();
      setCreated(data.created);
      setStatus("done");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus("review");
    }
  };

  const updateAt = (i: number, patch: Partial<ImpProblem>) =>
    setProblems((prev) => prev.map((p, idx) => (idx === i ? { ...p, ...patch } : p)));
  const removeAt = (i: number) => setProblems((prev) => prev.filter((_, idx) => idx !== i));

  const inputCls = "w-full rounded border border-gray-300 px-2 py-1 text-sm font-mono";

  return (
    <div className="max-w-4xl">
      <h1 className="text-2xl font-bold">PDF 导入</h1>
      <p className="mt-1 text-sm text-gray-500">
        上传 PDF → AI 按规则提取结构化题目 → 审核修改 → 确认入库（进入题库，状态为「待审核」）。
      </p>

      {/* 上传 + 解析 */}
      <div className="mt-4 rounded-lg border border-gray-200 bg-white p-4">
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="file"
            accept=".pdf"
            className="text-sm"
            onChange={(e) => {
              setFile(e.target.files?.[0] ?? null);
              setStatus("idle");
              setProblems([]);
              setCreated(null);
            }}
          />
          <button
            className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            disabled={!file || status === "analyzing" || status === "committing"}
            onClick={analyze}
          >
            {status === "analyzing" ? "解析中…（约 1～3 分钟）" : "解析 PDF"}
          </button>
          {file && <span className="text-sm text-gray-500">{file.name}</span>}
        </div>
        {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}
      </div>

      {status === "done" && (
        <div className="mt-4 rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-700">
          已入库 {created} 道题（状态「待审核」）。{" "}
          <Link href="/problems" className="font-medium text-blue-600 underline">
            去题库查看 →
          </Link>
        </div>
      )}

      {errors.length > 0 && (
        <div className="mt-4 rounded-lg border border-yellow-200 bg-yellow-50 p-3 text-sm text-yellow-700">
          以下页面未能解析（如扫描页）：{errors.map((e) => `第${e.page}页`).join("、")}
        </div>
      )}

      {/* 审核列表 */}
      {problems.length > 0 && (
        <div className="mt-4">
          <div className="mb-2 flex items-center justify-between">
            <div className="text-sm text-gray-600">
              识别到 <b>{problems.length}</b> 道题（可删改后入库）
            </div>
            <button
              className="rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
              disabled={status === "committing"}
              onClick={commit}
            >
              {status === "committing" ? "入库中…" : `确认入库（${problems.length} 题）`}
            </button>
          </div>

          <div className="space-y-3">
            {problems.map((p, i) => (
              <div key={i} className="rounded-lg border border-gray-200 bg-white p-4">
                <div className="mb-2 flex items-center gap-2 text-xs text-gray-500">
                  <span className="rounded bg-gray-100 px-2 py-0.5">第 {p.source_page} 页</span>
                  <span>难度 {p.difficulty}</span>
                  {p.confidence != null && <span>置信度 {Math.round(p.confidence * 100)}%</span>}
                  {p.knowledge_points.length > 0 && <span>· {p.knowledge_points.join("、")}</span>}
                  {p.question_types.length > 0 && <span>· {p.question_types.join("、")}</span>}
                  <button className="ml-auto text-red-400 hover:underline" onClick={() => removeAt(i)}>
                    删除
                  </button>
                </div>

                <div className="space-y-2">
                  <div>
                    <div className="text-xs text-gray-400">题干（可编辑）</div>
                    <textarea
                      className={`${inputCls} min-h-[48px]`}
                      value={p.content}
                      onChange={(e) => updateAt(i, { content: e.target.value })}
                    />
                    <div className="mt-1 text-sm text-gray-700"><RichMath text={p.content} /></div>
                  </div>
                  <div>
                    <div className="text-xs text-gray-400">答案（可编辑）</div>
                    <textarea
                      className={`${inputCls} min-h-[32px]`}
                      value={p.answer ?? ""}
                      onChange={(e) => updateAt(i, { answer: e.target.value })}
                    />
                  </div>
                  {p.solutions.length > 0 && (
                    <details className="text-sm">
                      <summary className="cursor-pointer text-xs text-gray-400">解法（{p.solutions.length}）</summary>
                      {p.solutions.map((s, j) => (
                        <div key={j} className="mt-1 rounded bg-gray-50 p-2">
                          <RichMath text={s.content} />
                        </div>
                      ))}
                    </details>
                  )}
                  {p.notes && <div className="text-xs text-gray-400">备注：{p.notes}</div>}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
