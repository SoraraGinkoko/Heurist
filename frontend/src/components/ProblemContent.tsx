"use client";

import { useMemo } from "react";
import { RichMath } from "@/components/Latex";

interface Parsed {
  stem: string;
  options: { label: string; content: string }[];
}

/** 把题干里的 (A)...(B)...(C)...(D)... 拆出来 */
function splitOptions(text: string): Parsed | null {
  const re = /[（(]\s*([A-D])\s*[)）]/g;
  const matches = [...text.matchAll(re)];
  if (matches.length < 2) return null;
  if (matches[0][1] !== "A") return null;

  const stem = text.slice(0, matches[0].index ?? 0).trim();
  if (!stem) return null;

  const options = matches.map((m, i) => {
    const start = (m.index ?? 0) + m[0].length;
    const end = i + 1 < matches.length ? (matches[i + 1].index ?? text.length) : text.length;
    return { label: m[1], content: text.slice(start, end).trim() };
  });
  return { stem, options };
}

/** 题目内容：选择题的选项单独成行，4 个一行排开；选项太长则 2 个一行 */
export function ProblemContent({ text }: { text: string }) {
  const parsed = useMemo(() => splitOptions(text || ""), [text]);
  if (!parsed) return <RichMath text={text || ""} />;

  const longOpts = parsed.options.some((o) => o.content.length > 24);
  const cols = longOpts ? "grid-cols-1 sm:grid-cols-2" : "grid-cols-2 sm:grid-cols-4";

  return (
    <div>
      <RichMath text={parsed.stem} />
      <div className={`mt-2 grid gap-x-6 gap-y-1.5 ${cols}`}>
        {parsed.options.map((o) => (
          <div key={o.label} className="min-w-0">
            <RichMath text={`(${o.label}) ${o.content}`} />
          </div>
        ))}
      </div>
    </div>
  );
}
