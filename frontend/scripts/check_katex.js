// 用 KaTeX 检查题库内容里的公式是否能正常渲染。
// 用法：cd frontend && node scripts/check_katex.js
const katex = require("katex");

async function main() {
  const res = await fetch("http://127.0.0.1:8000/api/problems?page=1&page_size=100");
  const data = await res.json();
  const errors = [];
  const total = { count: 0 };

  for (const p of data.items) {
    const text = p.content || "";
    const blocks = text.split(/(\$\$[\s\S]*?\$\$)/g);
    for (const block of blocks) {
      const segs = [];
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
      for (const [tex, display] of segs) {
        total.count++;
        try {
          katex.renderToString(tex, { throwOnError: true, displayMode: display });
        } catch (e) {
          errors.push({ id: p.id, tex: tex.slice(0, 100), error: String(e.message).slice(0, 140) });
        }
      }
    }
  }

  console.log(`problems=${data.items.length} mathSegments=${total.count} errors=${errors.length}`);
  for (const e of errors.slice(0, 25)) {
    console.log(`#${e.id}: ${e.error}\n    tex: ${e.tex}`);
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
