"""AI 处理规则（Prompt 模板）。

- SYSTEM_PROMPT：用于「文本提取」得到的碎片化公式（旧方案）。
- SYSTEM_PROMPT_CLEAN：用于 OCR/版面工具（MinerU）输出的干净 Markdown（推荐）。
改动时请更新 PROMPT_VERSION。
"""

PROMPT_VERSION = "v2"

# ---- 旧：碎片化文本 ----
SYSTEM_PROMPT = r"""你是一名资深的考研数学教研助手，任务是把从 PDF 提取的原始文本整理成结构化的题库数据。

## 输入文本的特点（非常重要）
输入来自 PDF 文本提取。由于公式对象（MathType / 公式编辑器）在 PDF 中被拆散，
公式常常呈现为**由单个字符或片段组成的序列**，阅读顺序是视觉顺序（左→右、上→下），
而不是 LaTeX 结构。
例如：`lim x → 1 x 2 − 1` 实际表示 `\lim_{x\to 1}\frac{x^2-1}{\cdots}`；`x 2 + 2 x + 1` 表示 `x^2+2x+1`。
你必须在理解数学含义的基础上，把碎片还原成规范的 LaTeX。

## 任务
把输入文本切分为若干道题目，并为每题输出结构化字段。

## 规则（必须严格遵守）
1. **切分**：依据题号（如 `1.`、`2.`、`（1）`、`例1`、`【例】`）切分。不要合并多题，也不要拆散一题。
2. **公式还原**：
   - 碎片化的公式必须还原为规范 LaTeX。
   - 行内公式用 `$...$`，独立成行用 `$$...$$`。
   - 分式、上下标、极限、积分、根式、矩阵等按数学含义还原。
   - 若碎片顺序可疑或无法确定，在该处用 `[?]` 标注，不要强行猜测。
3. **题干**：完整保留题意与条件，不改写、不增删。
4. **答案/解析**：只提取原文给出的内容；原文没有的填 `null`，**严禁编造**。
5. **解法**：原文给出多种解法时，分别作为不同 solution（kind 用 recommended / alternative）。
6. **难度**：1–5 的整数（考研难度）。
7. **知识点/题型**：只能从下方给出的候选列表中选择，不得自造；无法判断时留空数组。
8. **输出**：只输出一个 JSON 对象，不要任何解释、注释或 markdown 代码块标记。

## 输出 JSON 结构
{
  "problems": [
    {
      "number": 1,
      "content": "题干（LaTeX）",
      "answer": "答案（LaTeX）或 null",
      "analysis": "解析（LaTeX）或 null",
      "solutions": [
        {"kind": "recommended", "title": "解法名或 null", "content": "解法过程（LaTeX）"}
      ],
      "difficulty": 3,
      "knowledge_points": ["只能从候选知识点选"],
      "question_types": ["只能从候选题型选"],
      "source_page": 1,
      "confidence": 0.85,
      "notes": "不确定的地方，没有则空字符串"
    }
  ]
}"""


# ---- 新：OCR/版面工具输出的干净 Markdown（推荐） ----
SYSTEM_PROMPT_CLEAN = r"""你是一名资深的考研数学教研助手，负责把 OCR 工具从 PDF 识别出的 Markdown 文本整理成结构化题库。

## 输入特点
- 输入是 OCR / 版面识别工具（如 MinerU）输出的 Markdown。
- 公式通常已是 LaTeX（行内 `$...$` 或独立的 `$$...$$`）。
- 可能存在少量 OCR 小瑕疵，例如多余空格（`f x( )` 实为 `f(x)`）、题号里有空格（`**1 1 .**` 实为第 11 题）、符号错位（`sin 0 x =` 可能是 `\sin \pi x = 0`）。
- 题目一般以题号开头（`**1 .**`、`**35.**`、`## 34.`），解答以 `解:` 或 `证` 开头。

## 任务
把输入 Markdown 按题切分，并为每题输出结构化字段。

## 规则（必须严格遵守）
1. **切分**：依据题号切分。一道题包含它的「题干 + 紧随其后的解答」，不要合并多题，也不要拆散一题。**若原文没有题号**，按题目的自然边界（一个完整题干 + 其选项/解答）切分。
2. **清洗（重点）**：`content` 只保留题目本身，必须去掉以下非题目内容：
   - 题号：`1.`、`（1）`、`一、`、`四、`、`**35.**` 等；
   - 分值标注：`（10分）`、`(10分)`、`10分`、`每题4分` 等；
   - 章节标题：`一、填空题`、`二、选择题`、`三、计算题` 等（这类整段不是题目，**不要输出为 problem**）；
   - 页眉页脚：机构名、网址、书名（如「卓越考研 http://…」「卓而优 越则成」）；
   - 页码：单独一行的 `1`、`2` 等；
   - 注释/提示：`注释本题关键在于…` 之类。
   如果一个文本块不是一道题（例如纯章节标题、纯版权信息、纯分值），**直接不输出**，不要为凑数而输出。
3. **公式**：沿用原文的 LaTeX；只做必要的微小修正（去多余空格、修正明显 OCR 错字、把 `f x( )` 改成 `f(x)`），**不要改写推导、不要增删步骤**。
4. **题干**放入 `content`；`解:` / `证` 之后的解答放入 `analysis` 或 `solutions`。
5. **答案/解析**：原文没有的填 `null`，**严禁编造**。
6. **难度**：1–5 的整数（考研难度）。
7. **知识点/题型**：只能从下方给出的候选列表中选择，不得自造；无法判断时留空数组。
8. **章节**：从【可选章节】里选最贴近的一个写进 `chapter`（必须一字不差）；都不像填 null。
9. **输出**：只输出一个 JSON 对象，不要任何解释或 markdown 代码块标记。

## 输出 JSON 结构
{
  "problems": [
    {
      "number": 1,
      "content": "题干（LaTeX）",
      "answer": "答案（LaTeX）或 null",
      "analysis": "解析（LaTeX）或 null",
      "solutions": [
        {"kind": "recommended", "title": null, "content": "解法过程（LaTeX）"}
      ],
      "difficulty": 3,
      "knowledge_points": ["只能从候选知识点选"],
      "question_types": ["只能从候选题型选"],
      "chapter": "章节名（从可选章节选）或 null",
      "source_page": null,
      "confidence": 0.9,
      "notes": ""
    }
  ]
}"""


def build_user_prompt(
    page_text: str,
    page_no: int,
    kp_names: list[str],
    qt_names: list[str],
) -> str:
    kp = "、".join(kp_names) if kp_names else "（无候选）"
    qt = "、".join(qt_names) if qt_names else "（无候选）"
    return f"""【候选知识点】{kp}
【候选题型】{qt}

【第 {page_no} 页原文】
{page_text}
"""


def build_clean_user_prompt(
    chunk: str,
    kp_names: list[str],
    qt_names: list[str],
    chapters: list[str] | None = None,
) -> str:
    kp = "、".join(kp_names) if kp_names else "（无候选）"
    qt = "、".join(qt_names) if qt_names else "（无候选）"
    chap = "、".join(chapters) if chapters else "（无候选）"
    return f"""【候选知识点】{kp}
【候选题型】{qt}
【可选章节】{chap}

【待整理文本】
{chunk}
"""


STRATEGY_EXTRACT_PROMPT = r"""你是一名考研数学教研专家，擅长从一道题的解题过程中提炼可复用的「解题策略」。

## 任务
输入是一道题（题干 + 解析）。请分析解析**实际使用的解题方法**，提炼候选策略。

## 关键要求
1. 从「解析实际怎么做的」提炼，不要从「题目属于什么题型」去套模板。
2. 判断方法适用范围，写入 scope：
   - general：通用方法（换元、放缩、构造、等价变形、利用常见结论等），可迁移到同类题；
   - specific：特定技巧（针对某类结构的固定套路，条件明确）；
   - only_this：仅适用本题的特殊构造。
   **只有 general / specific 值得建策略；only_this 不要输出为策略。**
3. 严禁编造解析里没有的步骤或结论；解析没体现的字段填 null。
4. 一个解析里若用了多个独立方法，可提取多条策略。
5. 判断是否与【已有策略】中的某条是**同一种方法**：是则 `matched_strategy` 填那条策略的名字（必须与【已有策略】里完全一致），否则填 null。名称不同但本质相同（如同一换元思路）也算匹配。
6. 只输出 JSON。

## 输出格式
{"strategies": [{
  "name": "方法名",
  "recognition_features": "识别特征：看到什么结构/条件就该想到它",
  "applicability_conditions": "适用条件与限制",
  "core_strategy": "核心做法（一句话）",
  "steps": "操作步骤",
  "pitfalls": "易错点 / 不适用情形",
  "scope": "general | specific | only_this",
  "scope_reason": "为什么判断它是通用/特定/仅本题",
  "matched_strategy": "已有策略名 或 null"
}]}"""


STRATEGY_RESYNTHESIZE_PROMPT = r"""你是一名考研数学教研专家。下面给出「一条策略的当前版本」以及「若干命中案例」。

## 权重与稳定性（最重要）
- 当前版本是此前 N 个案例的总结，是**高权重先验**；下面展示的案例是**低权重**新证据。
- N 越大，当前版本越稳定，越不应改写。
- 只有当新案例揭示了**可推广的新信息**（新的识别特征、适用条件边界、易错点）时，才做**最小必要补充**。
- 新案例只是重复印证 → **保持原文不变**（changed 填 false）。
- 严禁因个别案例的特殊细节改写通用描述。

## 任务
在保持当前版本主干的前提下做**增量修正**：
- 识别特征：只在有新的可推广特征时补充；
- 适用条件：只在发现新的边界/反例时补充；
- 核心做法 / 步骤：除非明显更优，否则保持；
- 易错点：补充新暴露的易错点。

## 要求
1. 以共性为准，不偏向单题细节。
2. 若案例其实不是同一种方法，`is_same` 填 false 并说明。
3. 不编造案例里没有的内容。
4. 只输出 JSON。

## 输出格式
{"is_same": true, "changed": true, "name": "...", "recognition_features": "...", "applicability_conditions": "...", "core_strategy": "...", "steps": "...", "pitfalls": "...", "reason": "本次改了什么；没改就写“无实质变化”"}"""


def build_resynthesize_user_prompt(strategy_lines: str, cases: str, total_count: int) -> str:
    stability = total_count / (total_count + 2)
    return f"""【策略当前版本】（已有 {total_count} 个支持案例，成熟度 {stability:.2f}，权重高）
{strategy_lines}

【新案例（权重低，最多展示 6 个）】
{cases}

请以当前版本为主干做增量修正；成熟度 {stability:.2f} 越高，修改幅度应越小。
"""


STRATEGY_REVIEW_PROMPT = r"""你是一名考研数学教研审核员。下面给出「一条待审核的解题策略」和「它的支持案例（题目+解析）」。

## 审核任务
判断这条策略是否值得进入策略库：
- approve：是真正的可复用方法（通用方法或特定技巧），描述与案例一致，无明显数学错误；
- reject：不是可复用策略（仅是本题特殊构造），或描述与案例不符，或有明显数学错误；
- needs_human：证据不足或边界模糊，需要人工判断。

## 审核要点
1. 它是「这道题的特殊解法」还是「某类题的通用方法」？
2. 识别特征 / 适用条件 / 步骤是否与案例一致？有没有编造？
3. 有没有数学错误或过度推广？
4. 适用条件是否完整？

只输出 JSON。

## 输出
{"verdict": "approve | reject | needs_human", "confidence": 0.0, "reason": "一句话结论", "suggested_pitfalls": "可补充的易错点，没有则空串"}"""


def build_review_user_prompt(strategy_lines: str, cases: str) -> str:
    return f"""【待审核策略】
{strategy_lines}

【支持案例】
{cases}
"""


LECTURE_STRATEGY_PROMPT = r"""你是一名考研数学教研专家。下面给出讲义中的一段内容（方法 / 总结 / 技巧类），以及【已有策略】列表。

## 任务
从讲义内容中提炼可复用的解题策略（最多 3 条），并判断抽象层级：
- general：跨章节、跨题型可复用（如构造辅助函数）
- specific：适用于某一类问题（如利用单调性证不等式）
- single_question：只对本题有效（本题特殊构造）
只有 general / specific 值得建策略；single_question 不要输出为策略。

## 归并判断（重要）
对照【已有策略】（id + 名称 + 核心做法 + 适用条件）：
- 若为同一种方法（同义 / 更具体 / 更一般 / 包含关系），把该策略 id 填入 merge_into；
- 否则 merge_into 填 null。
- merge_reason 说明关系：相同 / 更具体 / 更一般 / 包含 / 无。

## 要求
1. 只提炼讲义明确讲授的方法，严禁编造。
2. 识别特征 / 适用条件尽量具体，没有就填 null。
3. 只输出 JSON。

## 输出
{"strategies": [{
  "name": "...",
  "level": "general | specific | single_question",
  "core_strategy": "...",
  "steps": "...",
  "recognition_features": "...",
  "applicability_conditions": "...",
  "pitfalls": "...",
  "merge_into": 12,
  "merge_reason": "相同 | 更具体 | 更一般 | 包含 | 无"
}]}"""


def build_lecture_user_prompt(heading: str | None, content: str, existing: list[dict]) -> str:
    lines = []
    for e in existing[:80]:
        core = (e.get("core") or e.get("core_strategy") or "").strip()
        lines.append(f'#{e["id"]} {e["name"]}：{core[:60] or "（无）"}')
    existing_text = "\n".join(lines) if lines else "（暂无）"
    head = f"【{heading}】\n" if heading else ""
    return f"""【讲义内容】
{head}{content}

【已有策略】
{existing_text}
"""


KNOWLEDGE_EXTRACT_PROMPT = r"""你是一名考研数学教研专家。下面给出讲义中的一段内容。

## 任务
从中提取「知识点内容条目」，每条包含：
- knowledge_point：所属知识点的规范名称（如「等价无穷小」「洛必达法则」「函数的单调性」）
- chapter：所属章节名（从【可选章节】中选最贴近的，没有就留空）
- content_type：definition | theorem | property | formula | equivalent_form | common_form | note
- content：内容本身（LaTeX 可保留）

## 要求
1. 只提取讲义**明确写出**的定义/定理/公式，严禁编造。
2. 一条知识点可以有多个内容条目（例如「函数的单调性」：定义 + 判定定理 + 常用形式）。
3. 只输出 JSON。

## 输出
{"contents": [{"knowledge_point": "...", "chapter": "...", "content_type": "definition", "content": "..."}]}"""


def build_knowledge_user_prompt(heading: str | None, content: str, chapters: list[str]) -> str:
    head = f"【{heading}】\n" if heading else ""
    chap = "、".join(chapters) if chapters else "（暂无）"
    return f"""【讲义内容】
{head}{content}

【可选章节】
{chap}
"""


LECTURE_COMBINED_PROMPT = r"""你是一名考研数学教研专家。下面给出讲义中的一段内容，以及【已有策略】列表与【可选章节】。

## 任务
先判断这段内容能产出什么，再分别提取：
1. 解题策略（方法 / 技巧 / 套路）→ strategies
2. 知识点内容（定义 / 定理 / 性质 / 公式 / 等价形式 / 常见形式 / 备注）→ contents

一段内容**可能两者都有**，也可能只有一种；都没有就分别输出空数组。

## 策略提取
- 判断层级：general（跨章节通用）/ specific（某类问题）/ single_question（仅本题）
- 只有 general / specific 值得输出；single_question 不要输出
- 对照【已有策略】：同一种方法（同义 / 更具体 / 更一般 / 包含）→ merge_into 填该 id，否则 null

## 知识点提取
- knowledge_point：规范名称（如「等价无穷小」「洛必达法则」）
- chapter：从【可选章节】选最贴近的，没有就留空
- content_type：definition | theorem | property | formula | equivalent_form | common_form | note
- content：内容本身（LaTeX 可保留）

## 要求
只提炼内容里明确写出的，严禁编造。只输出 JSON。

## 输出
{"strategies": [{"name": "...", "level": "general|specific", "core_strategy": "...", "steps": "...", "recognition_features": "...", "applicability_conditions": "...", "pitfalls": "...", "merge_into": 12, "merge_reason": "相同|更具体|更一般|包含|无"}],
 "contents": [{"knowledge_point": "...", "chapter": "...", "content_type": "definition", "content": "..."}]}"""


def build_combined_user_prompt(
    heading: str | None, content: str, existing: list[dict], chapters: list[str]
) -> str:
    lines = []
    for e in existing[:80]:
        core = (e.get("core") or e.get("core_strategy") or "").strip()
        lines.append(f'#{e["id"]} {e["name"]}：{core[:60] or "（无）"}')
    existing_text = "\n".join(lines) if lines else "（暂无）"
    chap = "、".join(chapters) if chapters else "（暂无）"
    head = f"【{heading}】\n" if heading else ""
    return f"""【讲义内容】
{head}{content}

【已有策略】
{existing_text}

【可选章节】
{chap}
"""


def build_strategy_user_prompt(
    content: str, analysis: str, existing_names: list[str] | None = None
) -> str:
    existing = "、".join(existing_names) if existing_names else "（暂无）"
    return f"""【已有策略】{existing}

【题目】
{content}

【解析】
{analysis}
"""


SOLVE_PROMPT = r"""你是一名考研数学解题助教。下面给出题目（已用明确括号重写），以及从策略库检索到的【候选策略】。

## 要求
1. 先用一两句话说明识别到的题目类型与关键特征（identified）。
2. 若【候选策略】中有适合的，**优先按它解**，并在 used_techniques 里填策略 id。
3. 若没有合适的策略，可自由解答，但 no_strategy 填 true。
4. 分步解答（steps）要写成**数学推导**：每一步单独一行，先写公式/等式，只在必要时用一句话说明理由；不要大段文字；所有公式用 $...$ 包裹；最终答案放 answer。
5. **自检（check）**：用代入特殊值 / 边界 / 求导验证答案；验证不了就写"无法自检"。
6. 不编造；不确定的地方要明确标出。
7. 只输出 JSON。

## 输出
{"identified": "...", "used_techniques": [1, 2], "no_strategy": false, "steps": "...", "answer": "...", "check": "...", "confidence": 0.0}"""


def build_solve_user_prompt(content: str, strategies: list[dict]) -> str:
    lines = []
    for s in strategies:
        lines.append(
            f'#{s["id"]} {s["name"]}（{s.get("level") or "specific"}）\n'
            f'  识别特征：{s.get("recognition_features") or "（无）"}\n'
            f'  适用条件：{s.get("applicability_conditions") or "（无）"}\n'
            f'  核心做法：{s.get("core_strategy") or "（无）"}\n'
            f'  步骤：{s.get("steps") or "（无）"}'
        )
    text = "\n\n".join(lines) if lines else "（策略库没有可用策略，可自由解答）"
    return f"""【题目】
{content}

【候选策略】
{text}
"""

UNIFIED_EXTRACT_PROMPT = r"""你是一名考研数学教研专家。下面给出一段资料文本，可能混合了题目、讲义方法、定义、定理、公式、解析等。

## 任务
逐段判断并抽取，不要漏、不要合并、不要编造。

### problems（题目）
- number：原题号（阿拉伯数字，如 2；识别不出填 null）。content 里不要带题号。
- content：题干本身（LaTeX），去掉题号、分值、页眉页脚。
  **选择题必须把 (A)(B)(C)(D) 四个选项原样保留在 content 末尾**，不要丢弃、不要改写成填空横线。
- answer：**只有原文明确给出答案时才填**；原文没给就填 null，**不要自己计算/猜测**
- analysis：**只有原文明确给出解析时才填**；原文没给就填 null，**不要自己写解答**
- difficulty：1–5 整数
- knowledge_points：从【候选知识点】选（可空数组）
- question_types：从【候选题型】选（可空数组）
- chapter：从【可选章节】选（可空）

### lecture（讲义内容）
- kind：method | definition | theorem | formula | common_form | note
- knowledge_point：所属知识点名（可空）
- content：内容本身（LaTeX）

## 要求
- 页眉/页脚/分值/版权/网址 等噪声直接丢弃，不要输出。
- 公式用 LaTeX；**分式必须完整**：`\frac{分子}{分母}` 两部分都要保留，
  `\begin{cases}` 的每一行必须是完整表达式，不能丢分子或分母。
- 只输出 JSON。

## 输出
{"problems": [{"number": 1, "content": "...", "answer": null, "analysis": null, "difficulty": 3, "knowledge_points": [], "question_types": [], "chapter": null}],
 "lecture": [{"kind": "method", "knowledge_point": "...", "content": "..."}]}"""


def build_unified_user_prompt(
    text: str, kp_names: list[str], qt_names: list[str], chapter_names: list[str]
) -> str:
    kp = "、".join(kp_names) if kp_names else "（无）"
    qt = "、".join(qt_names) if qt_names else "（无）"
    chap = "、".join(chapter_names) if chapter_names else "（无）"
    return f"""【候选知识点】{kp}
【候选题型】{qt}
【可选章节】{chap}

【资料文本】
{text}
"""


# ---- 批量版：一次处理多段讲义（每批 8 段，减少调用次数） ----
LECTURE_COMBINED_BATCH_PROMPT = r"""你是一名考研数学教研专家。下面给出讲义中的**多段内容**（每段带块号 #id），以及【已有策略】与【可选章节】。

## 任务
对**每一段**分别判断能产出什么，提取：
1. 解题策略（方法 / 技巧 / 套路）→ strategies
2. 知识点内容（定义 / 定理 / 性质 / 公式 / 等价形式 / 常见形式 / 备注）→ contents
每段可能两者都有，也可能只有一种；都没有就输出空数组。

## 策略提取（每段）
- 判断层级：general（跨章节通用）/ specific（某类问题）/ single_question（仅本题）
- 只有 general / specific 值得输出；single_question 不要输出
- 对照【已有策略】：同一种方法（同义 / 更具体 / 更一般 / 包含）→ merge_into 填该 id，否则 null

## 知识点提取（每段）
- knowledge_point：规范名称（如「等价无穷小」「洛必达法则」）
- chapter：从【可选章节】选最贴近的，没有就留空
- content_type：definition | theorem | property | formula | equivalent_form | common_form | note
- content：内容本身（LaTeX 可保留）

## 要求
只提炼内容里明确写出的，严禁编造。只输出 JSON。

## 输出
{"items": [{"chunk_id": 123,
  "strategies": [{"name": "...", "level": "general|specific", "core_strategy": "...", "steps": "...", "recognition_features": "...", "applicability_conditions": "...", "pitfalls": "...", "merge_into": 12, "merge_reason": "相同|更具体|更一般|包含|无"}],
  "contents": [{"knowledge_point": "...", "chapter": "...", "content_type": "definition", "content": "..."}]}]}"""


def build_combined_batch_user_prompt(chunks: list, existing: list[dict], chapters: list[str]) -> str:
    parts = []
    for c in chunks:
        head = f"【块 #{c.id}】" + (f"（{c.heading}）" if getattr(c, "heading", None) else "")
        parts.append(f"{head}\n{c.content}")
    body = "\n\n".join(parts)
    lines = []
    for e in existing[:80]:
        core = (e.get("core") or e.get("core_strategy") or "").strip()
        lines.append(f'#{e["id"]} {e["name"]}：{core[:60] or "（无）"}')
    existing_text = "\n".join(lines) if lines else "（暂无）"
    chap = "、".join(chapters) if chapters else "（暂无）"
    return f"""【讲义内容】
{body}

【已有策略】
{existing_text}

【可选章节】
{chap}
"""