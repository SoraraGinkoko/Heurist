"""数学试卷 PDF 排版：模板、测量、分页、答题空间分配。

模块划分：
- template      固定页面参数（纸张/边距/字体/行高/间距）
- text          LaTeX 题面 → Typst 标记
- measure       用 Typst 排版引擎测量真实高度
- pagination    按原始顺序分页，每页最多 3 道解答题
- answer_space  等权重水位法分配答题行数
- constraints   约束校验（4 ≤ 行数 ≤ maxLines，每页解答题 ≤ 3）
- renderer      输出最终 PDF
"""

from app.services.pdf_layout.answer_space import allocate_lines
from app.services.pdf_layout.constraints import LayoutError, validate_pages
from app.services.pdf_layout.pagination import Item, Page, paginate
from app.services.pdf_layout.renderer import render_blank_paper
from app.services.pdf_layout.template import PageSpec

__all__ = [
    "Item",
    "Page",
    "PageSpec",
    "LayoutError",
    "allocate_lines",
    "paginate",
    "render_blank_paper",
    "validate_pages",
]
