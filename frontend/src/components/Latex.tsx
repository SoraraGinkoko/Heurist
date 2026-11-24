"use client";

import katex from "katex";
import { Fragment, useMemo } from "react";

// 让 \lim_{...}、\sum_{...} 等的下标在行内也压到正下方（等价于 \limits）
const LIMIT_OPS = "limsup|liminf|lim|sum|prod|max|min|sup|inf|bigcup|bigcap|coprod";
const LIMIT_RE = new RegExp(`\\\\(${LIMIT_OPS})([ \\t]*_)`, "g");

function withLimits(tex: string): string {
  return tex.replace(LIMIT_RE, (_m, op: string, tail: string) => `\\${op}\\limits${tail}`);
}

function renderTex(tex: string, displayMode: boolean) {
  try {
    return katex.renderToString(withLimits(tex), { throwOnError: false, displayMode });
  } catch {
    return tex;
  }
}

/** 渲染一段混排文本，支持 $...$（行内）与 $$...$$（独立行） */
export function RichMath({ text }: { text: string }) {
  const nodes = useMemo(() => {
    if (!text) return null;
    const blocks = text.split(/(\$\$[\s\S]*?\$\$)/g);
    return blocks.map((block, i) => {
      if (block.startsWith("$$") && block.endsWith("$$") && block.length > 4) {
        return (
          <div key={i} className="my-2 overflow-x-auto">
            <span dangerouslySetInnerHTML={{ __html: renderTex(block.slice(2, -2), true) }} />
          </div>
        );
      }
      const parts = block.split(/(\$[^$\n]+?\$)/g);
      return parts.map((part, j) => {
        if (part.startsWith("$") && part.endsWith("$") && part.length > 2) {
          return (
            <span
              key={`${i}-${j}`}
              dangerouslySetInnerHTML={{ __html: renderTex(part.slice(1, -1), false) }}
            />
          );
        }
        return <Fragment key={`${i}-${j}`}>{part}</Fragment>;
      });
    });
  }, [text]);

  return <div className="whitespace-pre-wrap break-words leading-relaxed">{nodes}</div>;
}
