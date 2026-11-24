import sys

sys.path.insert(0, ".")

from app.services.solve import normalize_exponent_scope  # noqa: E402

samples = [
    r"\ln\left[\frac{a}{b}\right]^n",
    r"\lim_{n\to\infty}\ln \left[\frac{n-2na+1}{n(1-2a)}\right]^n",
    r"\left(\ln x\right)^n",
    r"\sin\left[x\right]^{2}",
]
for s in samples:
    print(repr(s), "->", repr(normalize_exponent_scope(s)))
