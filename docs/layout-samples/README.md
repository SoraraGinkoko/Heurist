# 空白卷排版样例

本目录是 `backend/app/services/pdf_layout` 的排版输出样例，用于验收动态答题空间分配。

## 文件与覆盖场景

| 文件 | 覆盖点 |
|---|---|
| `sample_1solve.pdf` | 一页只有 1 道解答题 → 分到最高 14 行，其余留白 |
| `sample_2solve.pdf` | 一页 2 道解答题 → 等权分配 |
| `sample_3solve.pdf` | 一页 3 道解答题 → 等权分配（每页上限） |
| `sample_4solve.pdf` | 4 道解答题 → 分 2 页，**尾页平衡后 2+2**（不是 3+1） |
| `sample_mixed.pdf` | 客观题 + 3 道解答题混合页，顺序不变 |
| `paper3_layout.pdf` | 真实 11 题整卷 |

## 固定排版参数（`pdf_layout/template.py`）

| 项 | 值 |
|---|---|
| 纸张 | A4 纵向，边距 左右 22mm / 上 20mm / 下 18mm |
| 字体 | 正文 SimSun 11pt，数学 Times New Roman，题号 SimHei 黑色 |
| 行距 | `leading: 0.62em` → 模板行高 **17.82pt** |
| 题间距 | 16pt；题干↔选项 6pt；选项行间 6pt |
| 答题行数 | min **4** / preferred **8** / max **14** |
| 每页解答题上限 | **3** |

## 算法

**分页**（`pagination.py`，严格保持原顺序）

```
need = 题高 + 题间距 + (解答题 ? 4×行高 : 0)
换页条件：本页已用高度 + need > 可用高度(734.17pt)
         或 本页已满 3 道解答题而本题是解答题
```

**答题空间分配**（`answer_space.py`，等权重水位法）

```
可用行数 = floor((页面可用高度 − 固定内容高度) / 行高)
所有解答题先拿 4 行 → 一起抬到 8 行 → 继续平均抬到 14 行，到顶的退出
剩余 → 留白；以 1 行为单位轮转，保证整数且余数均衡
```

**尾页平衡**（`pagination.py::_rebalance`）

某页只剩 1 道解答题、且前一页末尾也是解答题、前一页至少 3 题时，
从前一页挪一道过来重新分配，避免出现「一页只有一题、大半张纸空着」。

**题目高度测量**（`measure.py`）

用 Typst 排版引擎的 `measure()` 实测，不做字符数估算；结果可加（实测误差 0）。
注意：`measure()` 内的 `width: 100%` 取的是「当前行剩余宽度」，测量块必须用**绝对宽度**。

## 重新生成

```powershell
backend\.venv\Scripts\python.exe backend\scripts\test_pdf_layout.py       # 13 项自动化测试
backend\.venv\Scripts\python.exe backend\scripts\make_layout_samples.py   # 输出到 backend/data/papers/
```
