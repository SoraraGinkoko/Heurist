// 检查 content / answer / analysis / solutions 全部字段的 KaTeX 渲染。
// 用法：cd frontend && node scripts/check_katex_all.js
const katex = require("katex");

function extractSegs(text) {
  const segs = [];
  const blocks = (text || "").split(/(\$\$[\s\S]*?\$\$)/g);
  for (const block of blocks) {
    if (block.startsWith("$$") && block.endsWith("$$") && block.length > 4) {
      segs.push([block.slice(2, -2), true]);
    } else {
      const parts = block.split(/(\$[^$\n]+?\$)/g);
      for (const part of parts) {
        if (part.startsWith("$") && part.endsWith("$") && part.length > 2) {
          segs.push([part.slice(1, -1), false]);
        }
      }
    }
  }
  return segs;
}

async function main() {
  const res = await fetch("http://127.0.0.1:8000/api/problems?page=1&page_size=100");
  const data = await res.json();
  const errors = [];
  let total = 0;

  const fields = [];
  for (const p of data.items) {
    fields.push([`#${p.id} content`, p.content]);
    fields.push([`#${p.id} answer`, p.answer]);
    fields.push([`#${p.id} analysis`, p.analysis]);
    (p.solutions || []).forEach((s, i) => fields.push([`#${p.id} sol${i}`, s.content]));
  }

  for (const [label, text] of fields) {
    for (const [tex, display] of extractSegs(text)) {
      total++;
      try {
        katex.renderToString(tex, { throwOnError: true, displayMode: display });
      } catch (e) {
        errors.push({ label, tex: tex.slice(0, 90), error: String(e.message).slice(0, 120) });
      }
    }
  }

  console.log(`fields=${fields.length} mathSegments=${total} errors=${errors.length}`);
  for (const e of errors.slice(0, 30)) {
    console.log(`${e.label}: ${e.error}\n    tex: ${e.tex}`);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
