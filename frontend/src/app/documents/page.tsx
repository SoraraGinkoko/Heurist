"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { ImpProblem } from "@/lib/types";
import { RichMath } from "@/components/Latex";
import { useTasks } from "@/components/TaskProvider";

interface Doc {
  id: number;
  title: string;
  doc_type: string | null;
  source_name: string | null;
  page_count: number | null;
  page_base: string | null;
  composition: Record<string, number>;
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

const inputCls = "w-full rounded border border-line px-2 py-1 text-sm font-mono";

export default function DocumentsPage() {
  const { track } = useTasks();
  const [docs, setDocs] = useState<Doc[]>([]);
  const [docId, setDocId] = useState<number | null>(null);
  const [docTitle, setDocTitle] = useState("");
  const [chunks, setChunks] = useState<Chunk[]>([]);
  const [problems, setProblems] = useState<ImpProblem[]>([]);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [loadingProblems, setLoadingProblems] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [solUploading, setSolUploading] = useState(false);
  const [solStage, setSolStage] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pageBase, setPageBase] = useState<string | null>(null);
  const [pageCount, setPageCount] = useState(0);
  const [page, setPage] = useState(1);
  const [answerPdf, setAnswerPdf] = useState<string | null>(null);
  const [bookId, setBookId] = useState<number | null>(null);

  const loadDocs = useCallback(() => {
    api.documents.list().then(setDocs).catch((e) => setError(e.message));
  }, []);

  useEffect(() => loadDocs(), [loadDocs]);

  useEffect(() => {
    const d = docs.find((x) => x.id === docId);
    if (d) {
      setPageBase(d.page_base ?? null);
      setPageCount(d.page_count ?? 0);
    }
  }, [docs, docId]);

  const removeDoc = async (id: number) => {
    if (!confirm(`删除资料 #${id}？它的所有块会一起删除（已入库的题目、策略、知识点不受影响）。`)) return;
    try {
      await api.documents.remove(id);
      if (docId === id) {
        setDocId(null);
        setChunks([]);
        setProblems([]);
        setMsg(null);
      }
      loadDocs();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const loadChunks = useCallback((id: number, title?: string) => {
    setDocId(id);
    if (title) setDocTitle(title);
    api.documents.chunks(id).then(setChunks).catch((e) => setError(e.message));
  }, []);

  const loadProblems = useCallback(
    async (id: number) => {
      setLoadingProblems(true);
      setError(null);
      try {
        const start = await api.documents.extractProblemsAsync(id);
        track("doc-problems", start.task_id, "题目结构化");
        for (;;) {
          await new Promise((r) => setTimeout(r, 2000));
          const data = await api.documents.problemsProgress(start.task_id);
          if (data.status === "done") {
            const list = data.problems ?? [];
            setProblems(list);
            setMsg(`识别到 ${list.length} 道题`);
            return;
          }
          if (data.status === "error") throw new Error(data.error ?? "结构化失败");
        }
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
      } finally {
        setLoadingProblems(false);
      }
    },
    [track],
  );

  const extractLectureAll = async (id: number) => {
    setError(null);
    setMsg(null);
    try {
      const start = await api.documents.extractLectureAsync(id);
      track("doc-lecture", start.task_id, "讲义提取");
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const data = await api.documents.extractLectureProgress(start.task_id);
        if (data.status === "done") {
          const r = data.result;
          setMsg(
            `策略 新建 ${r?.strategies_created ?? 0} / 并入 ${r?.strategies_merged ?? 0}；` +
              `知识点 内容 ${r?.knowledge_contents ?? 0} 条 / 新建 ${r?.new_kps ?? 0} 个`,
          );
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "提取失败");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const buildAnswerBook = async (id: number) => {
    setError(null);
    setMsg(null);
    setAnswerPdf(null);
    try {
      const start = await api.documents.answerBookAsync(id);
      track("doc-answer", start.task_id, "答案册");
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const data = await api.documents.answerBookProgress(start.task_id);
        if (data.status === "done" && data.pdf_url) {
          setAnswerPdf(data.pdf_url);
          setBookId(data.book_id ?? null);
          setMsg(`答案册已生成（${data.count} 题）`);
          return;
        }
        if (data.status === "error") throw new Error(data.error ?? "生成失败");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const upload = async (file: File) => {
    setBusy(true);
    setMsg(null);
    setError(null);
    setProblems([]);
    try {
      if (file.name.toLowerCase().endsWith(".pdf")) {
        const start = await api.documents.importPdfAsync(file);
        track("doc-pdf", start.task_id, "PDF 解析");
        for (;;) {
          await new Promise((r) => setTimeout(r, 2000));
          const data = await api.documents.importPdfProgress(start.task_id);
          if (data.status === "done" && data.document_id != null) {
            setMsg(`已入库 ${data.chunks} 块（MinerU 解析）`);
            loadDocs();
            loadChunks(data.document_id, file.name);
            await loadProblems(data.document_id);
            return;
          }
          if (data.status === "error") throw new Error(data.error ?? "解析失败");
        }
      } else {
        const text = await file.text();
        const r = await api.documents.create({
          title: file.name,
          markdown: text,
          source_name: file.name,
        });
        setMsg(`已入库 ${r.chunks} 块`);
        loadDocs();
        loadChunks(r.id, file.name);
        await loadProblems(r.id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const mergeSolutions = (
    rows: { number: number; answer: string | null; analysis: string | null }[],
  ) => {
    const byNum = new Map<number, { answer: string | null; analysis: string | null }>();
    for (const r of rows) if (r.number) byNum.set(r.number, r);
    let matched = 0;
    let filled = 0;
    const next = problems.map((p, i) => {
      const n = p.number ?? i + 1;
      const s = byNum.get(n);
      if (!s) return p;
      matched += 1;
      const answer = p.answer || s.answer || null;
      const analysis = p.analysis || s.analysis || null;
      if (answer !== p.answer || analysis !== p.analysis) filled += 1;
      return { ...p, answer, analysis };
    });
    setProblems(next);
    setMsg(`解析册：匹配 ${matched} 题，补全答案/解析 ${filled} 题（共解析 ${rows.length} 条）`);
  };

  const uploadSolutions = async (file: File) => {
    setSolUploading(true);
    setError(null);
    try {
      const { task_id } = await api.documents.solutionsImport(file);
      for (;;) {
        await new Promise((r) => setTimeout(r, 2000));
        const d = await api.documents.solutionsProgress(task_id);
        setSolStage(d.stage ?? "");
        if (d.status === "done") {
          mergeSolutions(d.solutions ?? []);
          return;
        }
        if (d.status === "error") throw new Error(d.error ?? "解析册提取失败");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSolUploading(false);
      setSolStage("");
    }
  };

  const commitProblems = async () => {
    if (problems.length === 0) return;
    if (
      !confirm(
        `确认入库这 ${problems.length} 题？\n\n注意：该来源（${docTitle || "资料导入"}）中不属于本次提交的题，会从题库删除。`,
      )
    )
      return;
    setCommitting(true);
    setError(null);
    try {
      const r = await api.import.commit({
        document_id: docId,
        source_name: docTitle || "资料导入",
        pdf_file: docTitle,
        page_images: [],
        problems,
      });
      setMsg(
        `新入库 ${r.created} 题，关联题库已有 ${r.linked} 题（其中补全答案/解析 ${r.filled} 题），清理旧题 ${r.deleted} 题`,
      );
      setProblems([]);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setCommitting(false);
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

  const updateProblem = (i: number, patch: Partial<ImpProblem>) =>
    setProblems((prev) => prev.map((p, idx) => (idx === i ? { ...p, ...patch } : p)));
  const removeProblem = (i: number) =>
    setProblems((prev) => prev.filter((_, idx) => idx !== i));

  return (
    <div className="max-w-6xl">
      <h1 className="text-2xl font-bold">资料导入</h1>
      <p className="mt-1 text-sm text-muted">
        上传一次 → 自动分块 → 题目块结构化进题库、讲义块提策略 / 提知识点。
      </p>

      <div
        className={`mt-4 cursor-pointer rounded-xl border-2 border-dashed p-8 text-center transition ${
          dragging ? "border-primary bg-primary-soft" : "border-line bg-surface"
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const f = e.dataTransfer.files?.[0];
          if (f) upload(f);
        }}
      >
        <div className="text-3xl">📄</div>
        <div className="mt-2 text-sm text-ink">把 PDF / Markdown / 文本拖到这里</div>
        <div className="mt-1 text-xs text-muted">或</div>
        <label className="mt-2 inline-block cursor-pointer rounded-md bg-primary px-4 py-2 text-sm text-white hover:bg-primary-hover">
          {busy ? "处理中…" : "选择文件"}
          <input
            type="file"
            accept=".pdf,.md,.txt"
            className="hidden"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) upload(f);
            }}
          />
        </label>
        <div className="mt-2 text-xs text-muted">支持 .pdf / .md / .txt（PDF 约 1–3 分钟）</div>
      </div>

      {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-danger">{error}</p>}
      {msg && <p className="mt-3 rounded bg-primary-soft p-2 text-sm text-primary">{msg}</p>}

      {problems.length > 0 && (
        <section className="mt-4 rounded-lg border border-line bg-surface p-4">
          <div className="mb-2 flex items-center justify-between gap-2">
            <span className="text-sm text-muted">
              识别到 <b>{problems.length}</b> 道题 · 命中题库{" "}
              <b>{problems.filter((p) => p.linked_problem_id != null).length}</b> · 新题{" "}
              <b>{problems.filter((p) => p.linked_problem_id == null).length}</b>
            </span>
            <label className="cursor-pointer rounded-md border border-line bg-surface px-3 py-2 text-sm hover:bg-canvas">
              {solUploading ? solStage || "提取解析中…" : "上传解析册（可选）"}
              <input
                type="file"
                accept=".pdf,.md,.txt"
                className="hidden"
                disabled={solUploading}
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) await uploadSolutions(f);
                }}
              />
            </label>
            <button
              className="rounded-md border border-green-300 bg-green-50 px-4 py-2 text-sm text-green-700 hover:bg-green-100 disabled:opacity-50"
              disabled={committing || problems.every((p) => p.linked_problem_id != null)}
              onClick={commitProblems}
            >
              {committing
                ? "入库中…"
                : `把新题加入题库（${problems.filter((p) => p.linked_problem_id == null).length} 题，可选）`}
            </button>
          </div>
          <div className="max-h-[50vh] space-y-2 overflow-y-auto pr-1">
            {problems.map((p, i) => (
              <div key={i} className="rounded border border-line p-2">
                <div className="mb-1 flex items-center justify-between text-xs text-muted">
                  <span>
                    #{p.number ?? i + 1} · 难度 {p.difficulty}
                    {p.number != null && p.number !== i + 1 && (
                      <span className="ml-1 text-muted">（第 {i + 1} 个）</span>
                    )}
                    {p.linked_problem_id != null && (
                      <span className="ml-1 rounded bg-blue-50 px-1 text-blue-600">
                        已关联题库 #{p.linked_problem_id}
                      </span>
                    )}
                  </span>
                  <button className="text-red-400 hover:underline" onClick={() => removeProblem(i)}>
                    删除
                  </button>
                </div>
                <textarea
                  className={`${inputCls} min-h-[40px]`}
                  value={p.content}
                  onChange={(e) => updateProblem(i, { content: e.target.value })}
                />
                <div className="mt-1 text-sm text-ink">
                  <RichMath text={p.content} />
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {docId && (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            className="rounded-md bg-primary px-3 py-1.5 text-sm text-white hover:bg-primary-hover disabled:opacity-50"
            disabled={loadingProblems}
            onClick={() => loadProblems(docId)}
          >
            {loadingProblems ? "结构化中…" : "提取题目（结构化）"}
          </button>
          <button
            className="rounded-md bg-primary px-3 py-1.5 text-sm text-white hover:bg-indigo-700"
            onClick={() => extractLectureAll(docId)}
          >
            自动提取（策略+知识点）
          </button>
          <button
            className="rounded-md bg-success px-3 py-1.5 text-sm text-white hover:bg-emerald-700"
            onClick={() => buildAnswerBook(docId)}
          >
            生成答案册 PDF
          </button>
          {answerPdf && (
            <a
              className="rounded-md border border-emerald-300 px-3 py-1.5 text-sm text-success hover:bg-emerald-50"
              href={`${(process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api").replace(/\/api$/, "")}${answerPdf}`}
              target="_blank"
              rel="noreferrer"
            >
              打开答案册 PDF
            </a>
          )}
          {bookId && (
            <a
              className="rounded-md border border-blue-300 px-3 py-1.5 text-sm text-primary hover:bg-primary-soft"
              href={`/answer-books/${bookId}`}
            >
              逐题勾错题
            </a>
          )}
          <span className="text-xs text-muted">把该文档的题目块结构化到上方审核区</span>
        </div>
      )}

      <div className="mt-4 flex gap-4">
        <div className="w-56 shrink-0 space-y-1">
          <div className="text-xs font-medium text-muted">文档</div>
          {docs.map((d) => (
            <div key={d.id} className="flex items-center gap-1">
              <button
                className={`min-w-0 flex-1 truncate rounded px-2 py-1 text-left text-sm ${
                  docId === d.id ? "bg-primary-soft text-primary" : "text-muted hover:bg-canvas"
                }`}
                onClick={() => loadChunks(d.id, d.title)}
                title={Object.entries(d.composition ?? {})
                  .map(([k, v]) => `${TYPE_LABELS[k] ?? k} ${v}`)
                  .join(" · ")}
              >
                #{d.id} {d.title}
                <span className="ml-1 text-[10px] text-muted">
                  {Object.entries(d.composition ?? {})
                    .slice(0, 3)
                    .map(([k, v]) => `${TYPE_LABELS[k] ?? k}${v}`)
                    .join(" ")}
                </span>
              </button>
              <button
                className="shrink-0 rounded px-1 text-xs text-red-400 hover:bg-red-50 hover:text-danger"
                title="删除资料"
                onClick={() => removeDoc(d.id)}
              >
                ✕
              </button>
            </div>
          ))}
          {docs.length === 0 && <p className="text-sm text-muted">暂无文档</p>}
        </div>

        {pageBase && pageCount > 0 && (
          <div className="sticky top-4 w-1/3 shrink-0">
            <div className="mb-2 flex items-center gap-2 text-sm">
              <button
                className="rounded border px-2 py-0.5 disabled:opacity-40"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                上一页
              </button>
              <span>
                第 {page} / {pageCount} 页
              </span>
              <button
                className="rounded border px-2 py-0.5 disabled:opacity-40"
                disabled={page >= pageCount}
                onClick={() => setPage((p) => Math.min(pageCount, p + 1))}
              >
                下一页
              </button>
            </div>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={`${(process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api").replace(/\/api$/, "")}${pageBase}/p${String(page).padStart(3, "0")}.png`}
              alt={`第 ${page} 页`}
              className="max-h-[75vh] w-full rounded border border-line bg-surface object-contain"
            />
          </div>
        )}

        <div className="min-w-0 flex-1 space-y-2">
          {chunks.map((c) => (
            <div
              key={c.id}
              className={`rounded-lg border bg-surface p-3 ${
                c.parent_id ? "ml-4 border-line" : "border-line"
              }`}
            >
              <div className="mb-1 flex flex-wrap items-center gap-1 text-xs">
                <span className="rounded bg-canvas px-1.5 py-0.5 text-muted">#{c.id}</span>
                <span className="rounded bg-primary-soft px-1.5 py-0.5 text-primary">
                  {TYPE_LABELS[c.primary_type ?? "other"] ?? c.primary_type}
                </span>
                {(c.tags ?? [])
                  .filter((t) => t !== c.primary_type)
                  .map((t) => (
                    <span key={t} className="rounded bg-purple-50 px-1.5 py-0.5 text-purple-700">
                      +{TYPE_LABELS[t] ?? t}
                    </span>
                  ))}
                {c.heading && <span className="text-muted">{c.heading}</span>}
                <span className="ml-auto flex gap-1">
                  <button
                    className="rounded bg-green-50 px-2 py-0.5 text-green-700 hover:bg-green-100"
                    onClick={() => extractStrategy(c.id)}
                  >
                    提策略
                  </button>
                  <button
                    className="rounded bg-indigo-50 px-2 py-0.5 text-primary hover:bg-indigo-100"
                    onClick={() => extractKnowledge(c.id)}
                  >
                    提知识点
                  </button>
                </span>
              </div>
              <div className="line-clamp-4 text-sm text-ink">
                <RichMath text={c.content} />
              </div>
            </div>
          ))}
          {docId && chunks.length === 0 && <p className="text-sm text-muted">该文档暂无块</p>}
        </div>
      </div>
    </div>
  );
}
