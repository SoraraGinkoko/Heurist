const katex = require("katex");

const LIMIT_OPS = "limsup|liminf|lim|sum|prod|max|min|sup|inf|bigcup|bigcap|coprod";
const LIMIT_RE = new RegExp(`\\\\(${LIMIT_OPS})([ \\t]*_)`, "g");
const withLimits = (tex) => tex.replace(LIMIT_RE, (_m, op, tail) => `\\${op}\\limits${tail}`);

const cases = [
  "\\lim_{x\\to 1}",
  "\\lim _{x\\to 1}",
  "\\lim_{x\\to 0}\\frac{1}{x}",
  "\\sum_{i=1}^{n} x_i",
  "\\limsup_{n} a_n",
  "\\lim\\limits_{x\\to 1}",
  "\\lim",
  "x^2+1",
  "\\lim_{x\\to0}\\left(\\frac{\\sin x}{x}\\right)",
];

for (const c of cases) {
  const t = withLimits(c);
  let ok = "ok";
  try {
    katex.renderToString(t, { throwOnError: true });
  } catch (e) {
    ok = "ERR " + e.message;
  }
  console.log(JSON.stringify(c), "->", JSON.stringify(t), "|", ok);
}
