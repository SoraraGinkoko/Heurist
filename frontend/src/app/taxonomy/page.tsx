"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import type { Chapter, KnowledgePoint, QuestionType, Subject, Technique } from "@/lib/types";

function buildTree<T extends { id: number; parent_id: number | null; children?: T[] }>(nodes: T[]): T[] {
  const byId = new Map<number, T>();
  nodes.forEach((n) => byId.set(n.id, { ...n, children: [] }));
  const roots: T[] = [];
  byId.forEach((n) => {
    if (n.parent_id != null && byId.has(n.parent_id)) {
      byId.get(n.parent_id)!.children!.push(n);
    } else {
      roots.push(n);
    }
  });
  return roots;
}

export default function TaxonomyPage() {
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [knowledgePoints, setKnowledgePoints] = useState<KnowledgePoint[]>([]);
  const [questionTypes, setQuestionTypes] = useState<QuestionType[]>([]);
  const [techniques, setTechniques] = useState<Technique[]>([]);
  const [error, setError] = useState<string | null>(null);

  // 新增知识点
  const [newKpChapter, setNewKpChapter] = useState<number | "">("");
  const [newKpName, setNewKpName] = useState("");
  // 新增题型
  const [newQtParent, setNewQtParent] = useState<number | "">("");
  const [newQtName, setNewQtName] = useState("");
  // 新增技巧
  const [newTechName, setNewTechName] = useState("");

  const load = useCallback(() => {
    api.taxonomy.subjects().then(setSubjects).catch(() => {});
    api.taxonomy.chapters().then(setChapters).catch(() => {});
    api.taxonomy.knowledgePoints().then(setKnowledgePoints).catch(() => {});
    api.taxonomy.questionTypes().then(setQuestionTypes).catch(() => {});
    api.techniques.list().then(setTechniques).catch(() => {});
  }, []);

  useEffect(() => load(), [load]);

  const qtTree = useMemo(() => buildTree(questionTypes), [questionTypes]);

  const addKnowledgePoint = async () => {
    if (!newKpName.trim() || newKpChapter === "") return;
    try {
      await api.taxonomy.createKnowledgePoint({ chapter_id: newKpChapter, name: newKpName.trim(), parent_id: null });
      setNewKpName("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const addQuestionType = async () => {
    if (!newQtName.trim()) return;
    try {
      await api.taxonomy.createQuestionType({ parent_id: newQtParent === "" ? null : newQtParent, name: newQtName.trim() });
      setNewQtName("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const addTechnique = async () => {
    if (!newTechName.trim()) return;
    try {
      await api.techniques.create({ name: newTechName.trim() });
      setNewTechName("");
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const delKnowledgePoint = async (id: number) => {
    if (!confirm("删除该知识点？")) return;
    try { await api.taxonomy.deleteKnowledgePoint(id); load(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  };
  const delQuestionType = async (id: number) => {
    if (!confirm("删除该题型？")) return;
    try { await api.taxonomy.deleteQuestionType(id); load(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  };
  const delTechnique = async (id: number) => {
    if (!confirm("删除该技巧？")) return;
    try { await api.techniques.remove(id); load(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  };

  const inputCls = "rounded-md border border-gray-300 px-2 py-1.5 text-sm";

  return (
    <div>
      <h1 className="text-2xl font-bold">知识体系</h1>
      <p className="mt-1 text-sm text-gray-500">知识点、题型、解题技巧三大体系（当前为第一阶段骨架，可增删）。</p>
      {error && <p className="mt-3 rounded bg-red-50 p-3 text-sm text-red-600">{error}</p>}

      <div className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* 知识点 */}
        <section className="rounded-lg border border-gray-200 bg-white p-5">
          <h2 className="text-base font-semibold">知识点体系</h2>
          <div className="mt-3 max-h-[420px] overflow-y-auto text-sm">
            {subjects.map((s) => (
              <div key={s.id} className="mb-2">
                <div className="font-semibold text-gray-800">{s.name}</div>
                {chapters.filter((c) => c.subject_id === s.id).map((ch) => (
                  <div key={ch.id} className="ml-3 mt-1">
                    <div className="text-gray-500">{ch.name}</div>
                    {knowledgePoints.filter((k) => k.chapter_id === ch.id).map((k) => (
                      <div key={k.id} className="ml-4 flex items-center justify-between py-0.5 text-gray-700">
                        <span>{k.name}</span>
                        <button className="text-xs text-red-400 hover:underline" onClick={() => delKnowledgePoint(k.id)}>删除</button>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            ))}
          </div>
          <div className="mt-3 flex gap-2 border-t border-gray-100 pt-3">
            <select className={inputCls} value={newKpChapter} onChange={(e) => setNewKpChapter(e.target.value === "" ? "" : Number(e.target.value))}>
              <option value="">选择章节</option>
              {chapters.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
            <input className={`${inputCls} flex-1`} placeholder="新知识点名称" value={newKpName} onChange={(e) => setNewKpName(e.target.value)} />
            <button className="rounded bg-blue-600 px-3 py-1.5 text-sm text-white" onClick={addKnowledgePoint}>添加</button>
          </div>
        </section>

        {/* 题型 */}
        <section className="rounded-lg border border-gray-200 bg-white p-5">
          <h2 className="text-base font-semibold">题型体系</h2>
          <div className="mt-3 max-h-[420px] overflow-y-auto text-sm">
            <QuestionTypeTree nodes={qtTree} onDelete={delQuestionType} />
          </div>
          <div className="mt-3 flex gap-2 border-t border-gray-100 pt-3">
            <select className={inputCls} value={newQtParent} onChange={(e) => setNewQtParent(e.target.value === "" ? "" : Number(e.target.value))}>
              <option value="">（顶级题型）</option>
              {questionTypes.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
            <input className={`${inputCls} flex-1`} placeholder="新题型名称" value={newQtName} onChange={(e) => setNewQtName(e.target.value)} />
            <button className="rounded bg-blue-600 px-3 py-1.5 text-sm text-white" onClick={addQuestionType}>添加</button>
          </div>
        </section>
      </div>

      {/* 技巧库 */}
      <section className="mt-6 rounded-lg border border-gray-200 bg-white p-5">
        <h2 className="text-base font-semibold">解题技巧库</h2>
        <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
          {techniques.map((t) => (
            <div key={t.id} className="rounded-md border border-gray-100 p-3">
              <div className="flex items-center justify-between">
                <div className="font-medium text-gray-800">{t.name}</div>
                <button className="text-xs text-red-400 hover:underline" onClick={() => delTechnique(t.id)}>删除</button>
              </div>
              {t.core_strategy && <div className="mt-1 text-xs text-gray-500">{t.core_strategy}</div>}
            </div>
          ))}
        </div>
        <div className="mt-3 flex gap-2 border-t border-gray-100 pt-3">
          <input className={`${inputCls} flex-1`} placeholder="新技巧名称" value={newTechName} onChange={(e) => setNewTechName(e.target.value)} />
          <button className="rounded bg-blue-600 px-3 py-1.5 text-sm text-white" onClick={addTechnique}>添加</button>
        </div>
      </section>
    </div>
  );
}

function QuestionTypeTree({ nodes, onDelete }: { nodes: QuestionType[]; onDelete: (id: number) => void }) {
  return (
    <>
      {nodes.map((n) => (
        <div key={n.id}>
          <div className="flex items-center justify-between py-0.5">
            <span className={n.parent_id == null ? "font-medium text-gray-700" : "text-gray-600"}>{n.name}</span>
            <button className="text-xs text-red-400 hover:underline" onClick={() => onDelete(n.id)}>删除</button>
          </div>
          {n.children && n.children.length > 0 && (
            <div className="ml-4">
              <QuestionTypeTree nodes={n.children} onDelete={onDelete} />
            </div>
          )}
        </div>
      ))}
    </>
  );
}
