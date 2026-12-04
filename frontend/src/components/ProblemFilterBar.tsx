"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { Chapter, KnowledgePoint, QuestionType, Subject } from "@/lib/types";

/** 题库与组卷共用的筛选条件（统一检索） */
export interface ProblemFilterValue {
  q: string;
  source: string;
  subjectId: number | "";
  chapterId: number | "";
  kpId: number | "";
  qtId: number | "";
  difficulty: number | "";
  hasAnswer: "" | "yes" | "no";
  wrongOnly: boolean;
  reviewStatus: "" | "draft" | "pending" | "confirmed";
  favorite: "all" | "true" | "false";
  strategyStatus: "" | "not_analyzed" | "analyzed" | "ineligible";
  sort: string;
}

export const emptyProblemFilters: ProblemFilterValue = {
  q: "",
  source: "",
  subjectId: "",
  chapterId: "",
  kpId: "",
  qtId: "",
  difficulty: "",
  hasAnswer: "",
  wrongOnly: false,
  reviewStatus: "",
  favorite: "all",
  strategyStatus: "",
  sort: "",
};

/** 转成后端 /problems 的查询参数 */
export function toProblemFilters(v: ProblemFilterValue, page: number, pageSize: number) {
  return {
    page,
    page_size: pageSize,
    q: v.q || undefined,
    source_name: v.source || undefined,
    subject_id: v.subjectId === "" ? undefined : v.subjectId,
    chapter_id: v.chapterId === "" ? undefined : v.chapterId,
    knowledge_point_id: v.kpId === "" ? undefined : v.kpId,
    question_type_id: v.qtId === "" ? undefined : v.qtId,
    difficulty: v.difficulty === "" ? undefined : v.difficulty,
    has_answer: v.hasAnswer === "" ? undefined : v.hasAnswer === "yes",
    wrong: v.wrongOnly ? true : undefined,
    review_status: v.reviewStatus || undefined,
    is_favorite: v.favorite === "all" ? undefined : v.favorite === "true",
    strategy_status: v.strategyStatus || undefined,
    sort: v.sort || undefined,
  };
}

const selectCls = "rounded-md border border-line bg-surface px-2 py-1.5 text-sm";
const inputCls = "w-56 rounded-md border border-line px-2 py-1.5 text-sm";

export function ProblemFilterBar({
  value,
  onChange,
  onReset,
  compact = false,
}: {
  value: ProblemFilterValue;
  onChange: (patch: Partial<ProblemFilterValue>) => void;
  onReset?: () => void;
  /** 紧凑模式：隐藏审核状态/收藏/策略状态，用于组卷页 */
  compact?: boolean;
}) {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [kps, setKps] = useState<KnowledgePoint[]>([]);
  const [qts, setQts] = useState<QuestionType[]>([]);
  const [sources, setSources] = useState<{ source_name: string; count: number }[]>([]);

  useEffect(() => {
    api.taxonomy.subjects().then(setSubjects).catch(() => {});
    api.taxonomy.chapters().then(setChapters).catch(() => {});
    api.taxonomy.knowledgePoints().then(setKps).catch(() => {});
    api.taxonomy.questionTypes().then(setQts).catch(() => {});
    api.problems.sources().then(setSources).catch(() => {});
  }, []);

  return (
    <div className="mt-3 flex flex-wrap items-center gap-2">
      <input
        className={inputCls}
        placeholder="搜索题目 / 来源 / 解析…"
        value={value.q}
        onChange={(e) => onChange({ q: e.target.value })}
      />
      <select
        className={selectCls}
        value={value.source}
        onChange={(e) => onChange({ source: e.target.value })}
      >
        <option value="">全部来源</option>
        {sources.map((s) => (
          <option key={s.source_name} value={s.source_name}>
            {s.source_name}（{s.count}）
          </option>
        ))}
      </select>
      <select
        className={selectCls}
        value={value.subjectId}
        onChange={(e) =>
          onChange({
            subjectId: e.target.value === "" ? "" : Number(e.target.value),
            chapterId: "",
            kpId: "",
          })
        }
      >
        <option value="">全部科目</option>
        {subjects.map((s) => (
          <option key={s.id} value={s.id}>
            {s.name}
          </option>
        ))}
      </select>
      <select
        className={selectCls}
        value={value.chapterId}
        onChange={(e) =>
          onChange({
            chapterId: e.target.value === "" ? "" : Number(e.target.value),
            kpId: "",
          })
        }
      >
        <option value="">全部章节</option>
        {chapters
          .filter((c) => value.subjectId === "" || c.subject_id === value.subjectId)
          .map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
      </select>
      <select
        className={selectCls}
        value={value.kpId}
        onChange={(e) => onChange({ kpId: e.target.value === "" ? "" : Number(e.target.value) })}
      >
        <option value="">全部知识点</option>
        {kps
          .filter((k) => value.chapterId === "" || k.chapter_id === value.chapterId)
          .map((k) => (
            <option key={k.id} value={k.id}>
              {k.name}
            </option>
          ))}
      </select>
      <select
        className={selectCls}
        value={value.qtId}
        onChange={(e) => onChange({ qtId: e.target.value === "" ? "" : Number(e.target.value) })}
      >
        <option value="">全部题型</option>
        {qts.map((t) => (
          <option key={t.id} value={t.id}>
            {t.name}
          </option>
        ))}
      </select>
      <select
        className={selectCls}
        value={value.difficulty}
        onChange={(e) =>
          onChange({ difficulty: e.target.value === "" ? "" : Number(e.target.value) })
        }
      >
        <option value="">全部难度</option>
        {[1, 2, 3, 4, 5].map((d) => (
          <option key={d} value={d}>
            难度 {d}
          </option>
        ))}
      </select>
      <select
        className={selectCls}
        value={value.hasAnswer}
        onChange={(e) => onChange({ hasAnswer: e.target.value as "" | "yes" | "no" })}
      >
        <option value="">答案（全部）</option>
        <option value="yes">有答案</option>
        <option value="no">无答案</option>
      </select>
      <label className="flex items-center gap-1 rounded-md border border-line bg-surface px-2 py-1.5 text-sm">
        <input
          type="checkbox"
          checked={value.wrongOnly}
          onChange={(e) => onChange({ wrongOnly: e.target.checked })}
        />
        只看错题
      </label>
      {!compact && (
        <>
          <select
            className={selectCls}
            value={value.reviewStatus}
            onChange={(e) =>
              onChange({ reviewStatus: e.target.value as "" | "draft" | "pending" | "confirmed" })
            }
          >
            <option value="">全部状态</option>
            <option value="draft">草稿</option>
            <option value="pending">待审核</option>
            <option value="confirmed">已确认</option>
          </select>
          <select
            className={selectCls}
            value={value.favorite}
            onChange={(e) => onChange({ favorite: e.target.value as "all" | "true" | "false" })}
          >
            <option value="all">收藏/全部</option>
            <option value="true">仅收藏</option>
            <option value="false">未收藏</option>
          </select>
          <select
            className={selectCls}
            value={value.strategyStatus}
            onChange={(e) =>
              onChange({
                strategyStatus: e.target.value as "" | "not_analyzed" | "analyzed" | "ineligible",
              })
            }
          >
            <option value="">策略状态（全部）</option>
            <option value="not_analyzed">未分析</option>
            <option value="analyzed">已分析</option>
            <option value="ineligible">不可分析</option>
          </select>
        </>
      )}
      <select
        className={selectCls}
        value={value.sort}
        onChange={(e) => onChange({ sort: e.target.value })}
      >
        <option value="">默认排序</option>
        <option value="seq_asc">按卷内题号</option>
        <option value="wrong_desc">错得最多</option>
        <option value="done_desc">做得最多</option>
      </select>
      {onReset && (
        <button
          className="rounded border border-line bg-surface px-3 py-1.5 text-sm text-muted hover:bg-canvas"
          onClick={onReset}
        >
          重置
        </button>
      )}
    </div>
  );
}
