"use client";

import Link from "next/link";
import { useState } from "react";
import { RichMath } from "@/components/Latex";
import { useTasks } from "@/components/TaskProvider";

const API = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";
const STATIC = "http://localhost:8000/static";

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
  const { track } = useTasks();
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [problems, setProblems] = useState<ImpProblem[]>([]);
  const [uploadId, setUploadId] = useState<string | null>(null);
  const [pageCount, setPageCount] = useState(0);
  const [activePage, setActivePage] = useState(1);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<number | null>(null);
  const [pageErrors, setPageErrors] = useState<{ page: number; error: string }[]>([]);
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState("");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [committedIds, setCommittedIds] = useState<number[]>([]);
  const [analyzingBatch, setAnalyzingBatch] = useState(false);
  const [batchProgress, setBatchProgress] = useState(0);
  const [batchStage, setBatchStage] = useState("");
  const [batchMsg, setBatchMsg] = useState<string | null>(null);

  const analyze = async () => {
    if (!file) return;
    setStatus("analyzing");
    setError(null);
    setCreated(null);
    setPageErrors([]);
    setProblems([]);
    setProgress(0);
    setStage("上传中…");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${API}/import/analyze-async`, { method: "POST", body: fd });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? res.statusText);
      }
      const start = await res.json();
      setUploadId(start.upload_id ?? null);
      setPageCount(start.pages ?? 0);

      const taskId = start.task_id as string;
      track("import", taskId, "PDF 解析");
      for (;;) {
        await new Promise((r) => setTimeout(r, 1500));
        const pr = await fetch(`${API}/import/progress/${taskId}`);
        if (!pr.ok) throw new Error(`进度查询失败 ${pr.status}`);
        const data = await pr.json();
        setProgress(data.progress ?? 0);
        setStage(data.stage ?? "");
        if (data.status === "done") {
          setProblems(data.problems ?? []);
          setPageErrors(data.errors ?? []);
          setActivePage(data.problems?.[0]?.source_page ?? 1);
          setStatus("review");
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "解析失败");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus("idle");
    }
  };

  const commit = async () => {
    setStatus("committing");
    try {
      const res = await fetch(`${API}/import/commit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source_name: file?.name ?? "PDF 导入", pdf_file: file?.name, problems }),
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? res.statusText);
      }
      const data = await res.json();
      setCreated(data.created);
      setCommittedIds(data.problem_ids ?? []);
      setStatus("done");
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setStatus("review");
    }
  };

  const analyzeBatch = async () => {
    if (committedIds.length === 0) return;
    setAnalyzingBatch(true);
    setBatchMsg(null);
    setBatchProgress(0);
    setBatchStage("准备中…");
    try {
      const res = await fetch(`${API}/techniques/extract-batch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ problem_ids: committedIds }),
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail ?? res.statusText);
      }
      const start = await res.json();
      track("strategy", start.task_id, "策略提取");
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const pr = await fetch(`${API}/techniques/extract-batch/progress/${start.task_id}`);
        if (!pr.ok) throw new Error(`进度查询失败 ${pr.status}`);
        const data = await pr.json();
        setBatchProgress(data.progress ?? 0);
        setBatchStage(data.stage ?? "");
        if (data.status === "done") {
          const r = data.result ?? {};
          setBatchMsg(
            `策略分析完成：新建 ${r.created ?? 0} 条，并入 ${r.merged ?? 0} 条${
              r.errors?.length ? `，${r.errors.length} 题失败` : ""
            }`,
          );
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "分析失败");
      }
    } catch (e) {
      setBatchMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setAnalyzingBatch(false);
    }
  };

  const pageImg = (p: number) =>
    uploadId ? `${STATIC}/uploads/${uploadId}/p${String(p).padStart(3, "0")}.png` : "";

  const updateAt = (i: number, patch: Partial<ImpProblem>) =>
    setProblems((prev) => prev.map((p, idx) => (idx === i ? { ...p, ...patch } : p)));
  const removeAt = (i: number) => {
    setProblems((prev) => prev.filter((_, idx) => idx !== i));
    setSelected(new Set());
  };
  const toggleSelect = (i: number) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  const toggleAll = () =>
    setSelected((prev) => (prev.size === problems.length ? new Set() : new Set(problems.map((_, i) => i))));
  const removeSelected = () => {
    if (selected.size === 0) return;
    setProblems((prev) => prev.filter((_, idx) => !selected.has(idx)));
    setSelected(new Set());
  };

  const reviewing = status === "review" || status === "committing" || status === "done";
  const inputCls = "w-full rounded border border-gray-300 px-2 py-1 text-sm font-mono";

  return (
    <div>
      <h1 className="text-2xl font-bold">PDF 导入</h1>
      <p className="mt-1 text-sm text-gray-500">
        上传 PDF → AI 提取结构化题目 → 左侧对照原页、右侧修改 → 确认入库。
      </p>

      {/* 上传 */}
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
        {status === "analyzing" && (
          <div className="mt-3">
            <div className="mb-1 flex items-center justify-between text-xs text-gray-500">
              <span>{stage || "解析中…"}</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 w-full overflow-hidden rounded-full bg-gray-200">
              <div
                className="h-full rounded-full bg-blue-600 transition-all duration-500"
                style={{ width: `${Math.max(0, Math.min(100, progress))}%` }}
              />
            </div>
          </div>
        )}
        {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}
        {pageErrors.length > 0 && (
          <p className="mt-2 text-sm text-yellow-700">
            未能解析的页：{pageErrors.map((e) => `第${e.page}页`).join("、")}
          </p>
        )}
        {status === "done" && (
          <div className="mt-2">
            <p className="text-sm text-green-700">
              已入库 {created} 道题（状态「待审核」）。{" "}
              <Link href="/problems" className="font-medium text-blue-600 underline">去题库查看 →</Link>
            </p>
            {committedIds.length > 0 && (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <button
                  className="rounded-md bg-purple-600 px-3 py-1.5 text-sm text-white hover:bg-purple-700 disabled:opacity-50"
                  disabled={analyzingBatch}
                  onClick={analyzeBatch}
                >
                  {analyzingBatch ? "分析中…" : `分析本批策略（${committedIds.length} 题）`}
                </button>
                <Link href="/strategies" className="text-sm text-blue-600 underline">去看策略库 →</Link>
              </div>
            )}
            {analyzingBatch && (
              <div className="mt-2">
                <div className="mb-1 flex items-center justify-between text-xs text-gray-500">
                  <span>{batchStage}</span>
                  <span>{batchProgress}%</span>
                </div>
                <div className="h-2 w-full overflow-hidden rounded-full bg-gray-200">
                  <div
                    className="h-full rounded-full bg-purple-600 transition-all"
                    style={{ width: `${batchProgress}%` }}
                  />
                </div>
              </div>
            )}
            {batchMsg && <p className="mt-2 rounded bg-blue-50 p-2 text-sm text-blue-700">{batchMsg}</p>}
          </div>
        )}
      </div>

      {/* 左右对照 */}
      {reviewing && problems.length > 0 && (
        <div className="mt-4 flex items-start gap-4">
          {/* 左：PDF 页截图 */}
          <div className="sticky top-4 w-1/2">
            <div className="mb-2 flex items-center gap-2 text-sm">
              <button
                className="rounded border px-2 py-0.5 disabled:opacity-40"
                disabled={activePage <= 1}
                onClick={() => setActivePage((p) => Math.max(1, p - 1))}
              >
                上一页
              </button>
              <span>
                第 {activePage} / {pageCount} 页
              </span>
              <button
                className="rounded border px-2 py-0.5 disabled:opacity-40"
                disabled={activePage >= pageCount}
                onClick={() => setActivePage((p) => Math.min(pageCount, p + 1))}
              >
                下一页
              </button>
            </div>
            {uploadId ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={pageImg(activePage)}
                alt={`第 ${activePage} 页`}
                className="w-full rounded border border-gray-200 bg-white"
              />
            ) : (
              <div className="text-sm text-gray-400">无页面预览</div>
            )}
          </div>

          {/* 右：题目审核 */}
          <div className="w-1/2">
            <div className="mb-2 flex items-center justify-between">
              <label className="flex cursor-pointer items-center gap-2 text-sm text-gray-600">
                <input
                  type="checkbox"
                  checked={problems.length > 0 && selected.size === problems.length}
                  onChange={toggleAll}
                />
                识别到 <b>{problems.length}</b> 道题
              </label>
              <div className="flex items-center gap-2">
                <button
                  className="rounded-md border border-red-200 px-3 py-2 text-sm text-red-600 hover:bg-red-50 disabled:opacity-40"
                  disabled={selected.size === 0 || status === "committing"}
                  onClick={removeSelected}
                >
                  删除选中（{selected.size}）
                </button>
                <button
                  className="rounded-md bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700 disabled:opacity-50"
                  disabled={status === "committing"}
                  onClick={commit}
                >
                  {status === "committing" ? "入库中…" : `确认入库（${problems.length} 题）`}
                </button>
              </div>
            </div>

            <div className="space-y-3">
              {problems.map((p, i) => (
                <div
                  key={i}
                  className={`rounded-lg border p-3 ${selected.has(i) ? "border-blue-400 bg-blue-50" : "border-gray-200 bg-white"}`}
                >
                  <div className="mb-2 flex flex-wrap items-center gap-2 text-xs text-gray-500">
                    <input
                      type="checkbox"
                      className="cursor-pointer"
                      checked={selected.has(i)}
                      onChange={() => toggleSelect(i)}
                    />
                    {p.source_page ? (
                      <button
                        className="rounded bg-blue-50 px-2 py-0.5 text-blue-700 hover:bg-blue-100"
                        onClick={() => setActivePage(p.source_page ?? 1)}
                      >
                        第 {p.source_page} 页
                      </button>
                    ) : (
                      <span className="rounded bg-gray-100 px-2 py-0.5 text-gray-500">未标注页码</span>
                    )}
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
                      <div className="text-xs text-gray-400">题干</div>
                      <textarea
                        className={`${inputCls} min-h-[44px]`}
                        value={p.content}
                        onChange={(e) => updateAt(i, { content: e.target.value })}
                      />
                      <div className="mt-1 text-sm text-gray-700"><RichMath text={p.content} /></div>
                    </div>
                    <div>
                      <div className="text-xs text-gray-400">答案</div>
                      <textarea
                        className={`${inputCls} min-h-[28px]`}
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
        </div>
      )}
    </div>
  );
}
