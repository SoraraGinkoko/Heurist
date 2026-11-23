"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { Chapter, KnowledgePoint, Problem, QuestionType, SolutionIn, Subject, Technique } from "@/lib/types";
import { RichMath } from "@/components/Latex";

const REVIEW_STATUSES = [
  { value: "draft", label: "草稿" },
  { value: "pending", label: "待审核" },
  { value: "confirmed", label: "已确认" },
];

interface ProblemFormProps {
  initial?: Problem;
}

export function ProblemForm({ initial }: ProblemFormProps) {
  const router = useRouter();
  const isEdit = !!initial;

  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [knowledgePoints, setKnowledgePoints] = useState<KnowledgePoint[]>([]);
  const [questionTypes, setQuestionTypes] = useState<QuestionType[]>([]);
  const [techniques, setTechniques] = useState<Technique[]>([]);

  const [content, setContent] = useState(initial?.content ?? "");
  const [subjectId, setSubjectId] = useState<number | "">(initial?.subject_id ?? "");
  const [chapterId, setChapterId] = useState<number | "">(initial?.chapter_id ?? "");
  const [difficulty, setDifficulty] = useState(initial?.difficulty ?? 3);
  const [sourceName, setSourceName] = useState(initial?.source_name ?? "");
  const [pdfFile, setPdfFile] = useState(initial?.pdf_file ?? "");
  const [pageNumber, setPageNumber] = useState(initial?.page_number ?? "");
  const [answer, setAnswer] = useState(initial?.answer ?? "");
  const [analysis, setAnalysis] = useState(initial?.analysis ?? "");
  const [reviewStatus, setReviewStatus] = useState(initial?.review_status ?? "draft");
  const [isFavorite, setIsFavorite] = useState(initial?.is_favorite ?? false);
  const [note, setNote] = useState(initial?.note ?? "");

  const [kpIds, setKpIds] = useState<number[]>(initial?.knowledge_points.map((k) => k.id) ?? []);
  const [qtIds, setQtIds] = useState<number[]>(initial?.question_types.map((t) => t.id) ?? []);
  const [techIds, setTechIds] = useState<number[]>(initial?.techniques.map((t) => t.id) ?? []);
  const [solutions, setSolutions] = useState<SolutionIn[]>(
    initial?.solutions.map((s) => ({
      kind: s.kind,
      title: s.title ?? "",
      content: s.content,
      is_verified: s.is_verified,
      sort_order: s.sort_order,
    })) ?? [{ kind: "recommended", title: "", content: "", is_verified: false, sort_order: 0 }],
  );

  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.taxonomy
      .subjects()
      .then(setSubjects)
      .catch(() => {});
    api.taxonomy
      .chapters()
      .then(setChapters)
      .catch(() => {});
    api.taxonomy
      .knowledgePoints()
      .then(setKnowledgePoints)
      .catch(() => {});
    api.taxonomy
      .questionTypes()
      .then(setQuestionTypes)
      .catch(() => {});
    api.techniques
      .list()
      .then(setTechniques)
      .catch(() => {});
  }, []);

  const visibleChapters = useMemo(
    () => (subjectId === "" ? chapters : chapters.filter((c) => c.subject_id === subjectId)),
    [chapters, subjectId],
  );

  const visibleKps = useMemo(
    () => (chapterId === "" ? knowledgePoints : knowledgePoints.filter((k) => k.chapter_id === chapterId)),
    [knowledgePoints, chapterId],
  );

  const flatQuestionTypes = useMemo(() => {
    const flat: { id: number; name: string; depth: number }[] = [];
    const walk = (nodes: QuestionType[], depth: number) => {
      for (const n of nodes) {
        flat.push({ id: n.id, name: n.name, depth });
        if (n.children) walk(n.children, depth + 1);
      }
    };
    walk(questionTypes, 0);
    return flat;
  }, [questionTypes]);

  const toggle = (arr: number[], setArr: (v: number[]) => void, id: number) => {
    setArr(arr.includes(id) ? arr.filter((x) => x !== id) : [...arr, id]);
  };

  const updateSolution = (i: number, patch: Partial<SolutionIn>) => {
    setSolutions((prev) => prev.map((s, idx) => (idx === i ? { ...s, ...patch } : s)));
  };

  const handleSubmit = useCallback(async () => {
    setSaving(true);
    setError(null);
    const payload = {
      content,
      subject_id: subjectId === "" ? null : subjectId,
      chapter_id: chapterId === "" ? null : chapterId,
      difficulty: Number(difficulty),
      source_name: sourceName || null,
      pdf_file: pdfFile || null,
      page_number: pageNumber === "" ? null : Number(pageNumber),
      answer: answer || null,
      analysis: analysis || null,
      review_status: reviewStatus,
      is_favorite: isFavorite,
      note: note || null,
      knowledge_point_ids: kpIds,
      question_type_ids: qtIds,
      technique_ids: techIds,
      solutions: solutions
        .filter((s) => s.content.trim() !== "")
        .map((s, i) => ({ ...s, title: s.title || null, sort_order: i })),
    };
    try {
      const saved = isEdit
        ? await api.problems.update(initial!.id, payload)
        : await api.problems.create(payload);
      router.push(`/problems/${saved.id}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setSaving(false);
    }
  }, [
    content, subjectId, chapterId, difficulty, sourceName, pdfFile, pageNumber, answer, analysis,
    reviewStatus, isFavorite, note, kpIds, qtIds, techIds, solutions, isEdit, initial, router,
  ]);

  const inputCls =
    "w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-blue-500 focus:outline-none";
  const labelCls = "mb-1 block text-sm font-medium text-gray-700";

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        {/* 题干 */}
        <div>
          <label className={labelCls}>题目正文（支持 LaTeX：$...$ 行内、$$...$$ 独立行）</label>
          <textarea
            className={`${inputCls} min-h-[120px] font-mono`}
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="例：求极限 $\lim_{x\to 0}\frac{\sin x}{x}$"
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className={labelCls}>科目</label>
            <select className={inputCls} value={subjectId} onChange={(e) => setSubjectId(e.target.value === "" ? "" : Number(e.target.value))}>
              <option value="">未选择</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={labelCls}>章节</label>
            <select className={inputCls} value={chapterId} onChange={(e) => setChapterId(e.target.value === "" ? "" : Number(e.target.value))}>
              <option value="">未选择</option>
              {visibleChapters.map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className={labelCls}>难度（1-5）</label>
            <select className={inputCls} value={difficulty} onChange={(e) => setDifficulty(Number(e.target.value))}>
              {[1, 2, 3, 4, 5].map((d) => (
                <option key={d} value={d}>{d}</option>
              ))}
            </select>
          </div>
          <div>
            <label className={labelCls}>审核状态</label>
            <select className={inputCls} value={reviewStatus} onChange={(e) => setReviewStatus(e.target.value)}>
              {REVIEW_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end pb-2">
            <label className="flex items-center gap-2 text-sm text-gray-700">
              <input type="checkbox" checked={isFavorite} onChange={(e) => setIsFavorite(e.target.checked)} />
              收藏
            </label>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className={labelCls}>来源</label>
            <input className={inputCls} value={sourceName} onChange={(e) => setSourceName(e.target.value)} placeholder="如：660题" />
          </div>
          <div>
            <label className={labelCls}>PDF 文件名</label>
            <input className={inputCls} value={pdfFile} onChange={(e) => setPdfFile(e.target.value)} placeholder="xxx.pdf" />
          </div>
          <div>
            <label className={labelCls}>页码</label>
            <input className={inputCls} type="number" value={pageNumber} onChange={(e) => setPageNumber(e.target.value)} placeholder="12" />
          </div>
        </div>

        <div>
          <label className={labelCls}>标准答案（LaTeX）</label>
          <textarea className={`${inputCls} min-h-[60px] font-mono`} value={answer} onChange={(e) => setAnswer(e.target.value)} />
        </div>
        <div>
          <label className={labelCls}>参考解析（LaTeX）</label>
          <textarea className={`${inputCls} min-h-[80px] font-mono`} value={analysis} onChange={(e) => setAnalysis(e.target.value)} />
        </div>
        <div>
          <label className={labelCls}>个人备注</label>
          <textarea className={`${inputCls} min-h-[60px]`} value={note} onChange={(e) => setNote(e.target.value)} />
        </div>

        {/* 解法 */}
        <div>
          <div className="mb-2 flex items-center justify-between">
            <label className="text-sm font-medium text-gray-700">解法（推荐解法 + 备选解法）</label>
            <button
              type="button"
              className="rounded bg-gray-100 px-2 py-1 text-xs text-gray-700 hover:bg-gray-200"
              onClick={() =>
                setSolutions((prev) => [...prev, { kind: "alternative", title: "", content: "", is_verified: false, sort_order: prev.length }])
              }
            >
              + 添加解法
            </button>
          </div>
          <div className="space-y-3">
            {solutions.map((s, i) => (
              <div key={i} className="rounded-md border border-gray-200 p-3">
                <div className="mb-2 flex items-center gap-3">
                  <select
                    className="rounded border border-gray-300 px-2 py-1 text-sm"
                    value={s.kind}
                    onChange={(e) => updateSolution(i, { kind: e.target.value })}
                  >
                    <option value="recommended">推荐解法</option>
                    <option value="alternative">备选解法</option>
                  </select>
                  <input
                    className="flex-1 rounded border border-gray-300 px-2 py-1 text-sm"
                    value={s.title ?? ""}
                    placeholder="解法标题（可选）"
                    onChange={(e) => updateSolution(i, { title: e.target.value })}
                  />
                  <button
                    type="button"
                    className="text-xs text-red-500 hover:underline"
                    onClick={() => setSolutions((prev) => prev.filter((_, idx) => idx !== i))}
                  >
                    删除
                  </button>
                </div>
                <textarea
                  className={`${inputCls} min-h-[60px] font-mono`}
                  value={s.content}
                  placeholder="解法过程（LaTeX）"
                  onChange={(e) => updateSolution(i, { content: e.target.value })}
                />
              </div>
            ))}
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="button"
            disabled={saving}
            className="rounded-md bg-blue-600 px-5 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            onClick={handleSubmit}
          >
            {saving ? "保存中…" : isEdit ? "保存修改" : "创建题目"}
          </button>
          {error && <span className="text-sm text-red-600">{error}</span>}
        </div>
      </div>

      {/* 右侧：标签多选 + 实时预览 */}
      <div className="space-y-4">
        <div>
          <label className={labelCls}>关联知识点（按章节分组）</label>
          <div className="max-h-56 overflow-y-auto rounded-md border border-gray-200 p-2">
            {subjects.map((subj) => (
              <div key={subj.id}>
                <div className="px-1 py-1 text-xs font-bold text-gray-500">{subj.name}</div>
                {chapters.filter((c) => c.subject_id === subj.id).map((ch) => (
                  <div key={ch.id} className="pl-3">
                    <div className="px-1 py-0.5 text-xs text-gray-400">{ch.name}</div>
                    {knowledgePoints.filter((k) => k.chapter_id === ch.id).map((k) => (
                      <label key={k.id} className="flex items-center gap-2 px-2 py-1 text-sm hover:bg-gray-50">
                        <input type="checkbox" checked={kpIds.includes(k.id)} onChange={() => toggle(kpIds, setKpIds, k.id)} />
                        {k.name}
                      </label>
                    ))}
                  </div>
                ))}
              </div>
            ))}
          </div>
        </div>

        <div>
          <label className={labelCls}>题型</label>
          <div className="max-h-40 overflow-y-auto rounded-md border border-gray-200 p-2">
            {flatQuestionTypes.map((t) => (
              <label key={t.id} className="flex items-center gap-2 px-2 py-1 text-sm hover:bg-gray-50" style={{ paddingLeft: `${8 + t.depth * 16}px` }}>
                <input type="checkbox" checked={qtIds.includes(t.id)} onChange={() => toggle(qtIds, setQtIds, t.id)} />
                {t.name}
              </label>
            ))}
          </div>
        </div>

        <div>
          <label className={labelCls}>解题技巧</label>
          <div className="max-h-40 overflow-y-auto rounded-md border border-gray-200 p-2">
            {techniques.map((t) => (
              <label key={t.id} className="flex items-center gap-2 px-2 py-1 text-sm hover:bg-gray-50">
                <input type="checkbox" checked={techIds.includes(t.id)} onChange={() => toggle(techIds, setTechIds, t.id)} />
                {t.name}
              </label>
            ))}
          </div>
        </div>

        <div className="rounded-md border border-gray-200 bg-white p-3">
          <div className="mb-2 text-sm font-medium text-gray-700">预览</div>
          <div className="space-y-3 text-sm">
            <div>
              <div className="text-xs text-gray-400">题干</div>
              <RichMath text={content} />
            </div>
            {answer && (
              <div>
                <div className="text-xs text-gray-400">答案</div>
                <RichMath text={answer} />
              </div>
            )}
            {analysis && (
              <div>
                <div className="text-xs text-gray-400">解析</div>
                <RichMath text={analysis} />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
