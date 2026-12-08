"""固定页面模板参数（A4 纵向，照参考 PDF）。"""
from __future__ import annotations

from dataclasses import dataclass

PT_PER_MM = 72.0 / 25.4


@dataclass(frozen=True)
class PageSpec:
    """页面与字体参数。全部单位 pt。"""

    width_mm: float = 210.0
    height_mm: float = 297.0
    margin_x_mm: float = 22.0
    margin_top_mm: float = 20.0
    margin_bottom_mm: float = 18.0

    font_size: float = 11.0
    leading: float = 0.62  # par leading，行距 = font_size * (1 + leading)
    body_fonts: tuple[str, str] = ("SimSun", "Times New Roman")
    number_font: str = "SimHei"

    question_gap: float = 16.0  # 题目之间的间距
    option_gap: float = 6.0  # 题干与选项之间
    option_row_gap: float = 6.0  # 选项行之间

    # 答题空间（行）
    min_lines: int = 4
    preferred_lines: int = 8
    max_lines: int = 14

    max_solve_per_page: int = 3

    @property
    def width(self) -> float:
        return self.width_mm * PT_PER_MM

    @property
    def height(self) -> float:
        return self.height_mm * PT_PER_MM

    @property
    def margin_x(self) -> float:
        return self.margin_x_mm * PT_PER_MM

    @property
    def margin_top(self) -> float:
        return self.margin_top_mm * PT_PER_MM

    @property
    def margin_bottom(self) -> float:
        return self.margin_bottom_mm * PT_PER_MM

    @property
    def content_width(self) -> float:
        return self.width - 2 * self.margin_x

    @property
    def content_height(self) -> float:
        return self.height - self.margin_top - self.margin_bottom

    @property
    def line_height(self) -> float:
        """模板行高 = 字号 × (1 + leading)。"""
        return self.font_size * (1.0 + self.leading)

    def page_setup(self) -> str:
        """生成 Typst 的页面/字体设置。"""
        return (
            f'#set page(width: {self.width}pt, height: {self.height}pt, '
            f"margin: (x: {self.margin_x}pt, top: {self.margin_top}pt, "
            f'bottom: {self.margin_bottom}pt), numbering: "1")\n'
            f'#set text(font: ("{self.body_fonts[0]}", "{self.body_fonts[1]}"), '
            f'size: {self.font_size}pt, lang: "zh")\n'
            f"#set par(justify: false, leading: {self.leading}em)\n"
            "#set block(spacing: 0pt)\n"
        )
