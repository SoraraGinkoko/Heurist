"use client";

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { RichMath } from "@/components/Latex";

interface Kp {
  id: number;
  name: string;
  contents: number;
}
interface Chapter {
  id: number;
  name: string;
  knowledge_points: Kp[];
}
interface Subject {
  id: number;
  name: string;
  chapters: Chapter[];
}
interface Content {
  id: number;
  content_type: string;
  content: string;
  review_status: string;
  chunk_id: number | null;
}

const TYPE_LABELS: Record<string, string> = {
  definition: "定义",
  theorem: "定理",
  property: "性质",
  formula: "公式",
  equivalent_form: "等价形式",
  common_form: "常见形式",
  note: "备注",
};

export default function KnowledgePage() {
  const [tree, setTree] = useState<Subject[]>([]);
  const [kpId, setKpId] = useState<number | null>(null);
  const [kpName, setKpName] = useState("");
  const [contents, setContents] = useState<Content[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.knowledge
      .tree()
      .then(setTree)
      .catch((e) => setError(e.message));
  }, []);

  const openKp = useCallback((id: number, name: string) => {
    setKpId(id);
    setKpName(name);
    api.knowledge
      .contents(id)
      .then(setContents)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="max-w-5xl">
      <h1 className="text-2xl font-bold">知识体系</h1>
      <p className="mt-1 text-sm text-gray-500">
        动态扩展：每个知识点可拥有任意多条定义 / 定理 / 公式 / 常见形式。
      </p>
      {error && <p className="mt-3 rounded bg-red-50 p-2 text-sm text-red-600">{error}</p>}

      <div className="mt-4 flex gap-4">
        <div className="w-72 shrink-0 space-y-3">
          {tree.map((s) => (
            <div key={s.id}>
              <div className="text-sm font-medium text-gray-700">{s.name}</div>
              {s.chapters.map((c) => (
                <details key={c.id} className="mt-1" open>
                  <summary className="cursor-pointer text-xs text-gray-500">{c.name}</summary>
                  <div className="ml-2 mt-1 space-y-0.5">
                    {c.knowledge_points.map((k) => (
                      <button
                        key={k.id}
                        className={`block w-full truncate rounded px-2 py-0.5 text-left text-sm ${
                          kpId === k.id
                            ? "bg-blue-50 text-blue-700"
                            : "text-gray-600 hover:bg-gray-100"
                        }`}
                        onClick={() => openKp(k.id, k.name)}
                      >
                        {k.name}
                        {k.contents > 0 && (
                          <span className="ml-1 text-xs text-gray-400">{k.contents}</span>
                        )}
                      </button>
                    ))}
                    {c.knowledge_points.length === 0 && (
                      <span className="text-xs text-gray-300">（空）</span>
                    )}
                  </div>
                </details>
              ))}
            </div>
          ))}
        </div>

        <div className="min-w-0 flex-1">
          {kpId ? (
            <div>
              <h2 className="text-lg font-bold">{kpName}</h2>
              <div className="mt-2 space-y-2">
                {contents.map((c) => (
                  <div key={c.id} className="rounded-lg border border-gray-200 bg-white p-3">
                    <span className="rounded bg-gray-100 px-1.5 py-0.5 text-xs text-gray-600">
                      {TYPE_LABELS[c.content_type] ?? c.content_type}
                    </span>
                    <div className="mt-1 text-sm text-gray-700">
                      <RichMath text={c.content} />
                    </div>
                  </div>
                ))}
                {contents.length === 0 && <p className="text-sm text-gray-400">暂无内容条目</p>}
              </div>
            </div>
          ) : (
            <p className="text-sm text-gray-400">选择左侧知识点查看内容</p>
          )}
        </div>
      </div>
    </div>
  );
}
