import type {
  Chapter,
  ImpProblem,
  KnowledgePoint,
  LlmSettings,
  Problem,
  ProblemList,
  QuestionType,
  Subject,
  Technique,
  UsageStats,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore parse errors
    }
    throw new Error(detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export interface ProblemFilters {
  page?: number;
  page_size?: number;
  q?: string;
  source_name?: string | null;
  subject_id?: number | null;
  chapter_id?: number | null;
  knowledge_point_id?: number | null;
  question_type_id?: number | null;
  difficulty?: number | null;
  review_status?: string | null;
  is_favorite?: boolean | null;
  strategy_analyzed?: boolean | null;
  has_answer?: boolean | null;
  wrong?: boolean | null;
  strategy_status?: string | null;
  sort?: string | null;
}

export const api = {
  problems: {
    list: (filters: ProblemFilters) => {
      const qs = new URLSearchParams();
      Object.entries(filters).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
      });
      return request<ProblemList>(`/problems?${qs.toString()}`);
    },
    sources: () => request<{ source_name: string; count: number }[]>("/problems/sources"),
    get: (id: number) => request<Problem>(`/problems/${id}`),
    create: (data: Record<string, unknown>) =>
      request<Problem>("/problems", { method: "POST", body: JSON.stringify(data) }),
    update: (id: number, data: Record<string, unknown>) =>
      request<Problem>(`/problems/${id}`, { method: "PUT", body: JSON.stringify(data) }),
    remove: (id: number) => request<void>(`/problems/${id}`, { method: "DELETE" }),
    bulkDelete: (ids: number[]) =>
      request<{ deleted: number }>("/problems/bulk-delete", {
        method: "POST",
        body: JSON.stringify({ problem_ids: ids }),
      }),
    duplicates: (maxHamming?: number) =>
      request<{
        total: number;
        groups: {
          similarity: number;
          problems: {
            id: number;
            content: string;
            source_name: string | null;
            review_status: string;
            created_at: string;
          }[];
        }[];
      }>(
        `/problems/duplicates${
          maxHamming != null ? `?max_hamming=${encodeURIComponent(String(maxHamming))}` : ""
        }`,
      ),
    dedupeDelete: (problemIds: number[]) =>
      request<{ deleted: number }>("/problems/dedupe/delete", {
        method: "POST",
        body: JSON.stringify({ problem_ids: problemIds }),
      }),
  },
  taxonomy: {
    subjects: () => request<Subject[]>("/taxonomy/subjects"),
    chapters: () => request<Chapter[]>("/taxonomy/chapters"),
    knowledgePoints: () => request<KnowledgePoint[]>("/taxonomy/knowledge-points"),
    questionTypes: () => request<QuestionType[]>("/taxonomy/question-types"),
    createKnowledgePoint: (data: Record<string, unknown>) =>
      request<KnowledgePoint>("/taxonomy/knowledge-points", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    deleteKnowledgePoint: (id: number) =>
      request<void>(`/taxonomy/knowledge-points/${id}`, { method: "DELETE" }),
    createQuestionType: (data: Record<string, unknown>) =>
      request<QuestionType>("/taxonomy/question-types", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    deleteQuestionType: (id: number) =>
      request<void>(`/taxonomy/question-types/${id}`, { method: "DELETE" }),
  },
  techniques: {
    list: (reviewStatus?: string) =>
      request<Technique[]>(
        reviewStatus ? `/techniques?review_status=${encodeURIComponent(reviewStatus)}` : "/techniques",
      ),
    create: (data: Record<string, unknown>) =>
      request<Technique>("/techniques", { method: "POST", body: JSON.stringify(data) }),
    update: (id: number, data: Record<string, unknown>) =>
      request<Technique>(`/techniques/${id}`, { method: "PUT", body: JSON.stringify(data) }),
    review: (id: number, status: string) =>
      request<Technique>(`/techniques/${id}/review?status=${encodeURIComponent(status)}`, {
        method: "POST",
      }),
    remove: (id: number) => request<void>(`/techniques/${id}`, { method: "DELETE" }),
    resynthesize: (id: number) =>
      request<Technique>(`/techniques/${id}/resynthesize`, { method: "POST" }),
    extractBatch: (problemIds: number[]) =>
      request<{ task_id: string; total: number }>("/techniques/extract-batch", {
        method: "POST",
        body: JSON.stringify({ problem_ids: problemIds }),
      }),
    batchProgress: (taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        total: number;
        result: {
          created: number;
          merged: number;
          skipped?: number;
          errors: { problem_id: number; error: string }[];
        } | null;
        error: string | null;
      }>(`/techniques/extract-batch/progress/${taskId}`),
    aiReview: (id: number) =>
      request<Technique>(`/techniques/${id}/ai-review`, { method: "POST" }),
    aiReviewBatch: (ids?: number[]) =>
      request<{ task_id: string }>("/techniques/ai-review", {
        method: "POST",
        body: JSON.stringify({ ids: ids ?? null }),
      }),
    aiReviewProgress: (taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        total: number;
        result: { approved: number; rejected: number; pending: number; total: number } | null;
        error: string | null;
      }>(`/techniques/ai-review/progress/${taskId}`),
    extractFromProblem: (problemId: number) =>
      request<{
        created: { id: number; name: string; category: string }[];
        merged: { id: number; name: string }[];
        skipped: { name: string; scope: string; reason: string }[];
      }>(`/techniques/extract-from-problem/${problemId}`, { method: "POST" }),
    extractFromChunk: (chunkId: number) =>
      request<{
        created: { id: number; name: string; level: string }[];
        merged: { id: number; name: string; reason: string | null }[];
        skipped: { name: string; level: string }[];
      }>(`/techniques/extract-from-chunk/${chunkId}`, { method: "POST" }),
  },
  settings: {
    getLlm: () => request<LlmSettings>("/settings/llm"),
    updateLlm: (data: Record<string, unknown>) =>
      request<LlmSettings>("/settings/llm", { method: "PUT", body: JSON.stringify(data) }),
    testLlm: () =>
      request<{ ok: boolean; message: string }>("/settings/llm/test", { method: "POST" }),
    usage: () => request<UsageStats>("/settings/usage"),
    clearUsage: () => request<{ ok: boolean }>("/settings/usage", { method: "DELETE" }),
    getApp: () =>
      request<{ ai_review_auto: boolean; ai_review_threshold: number }>("/settings/app"),
    updateApp: (data: Record<string, unknown>) =>
      request<{ ai_review_auto: boolean; ai_review_threshold: number }>("/settings/app", {
        method: "PUT",
        body: JSON.stringify(data),
      }),
  },
  documents: {
    list: () =>
      request<
        {
          id: number;
          title: string;
          doc_type: string | null;
          source_name: string | null;
          page_count: number | null;
          page_base: string | null;
          composition: Record<string, number>;
          created_at: string;
        }[]
      >("/documents"),
    create: (data: Record<string, unknown>) =>
      request<{ id: number; chunks: number }>("/documents", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    chunks: (id: number) =>
      request<
        {
          id: number;
          parent_id: number | null;
          heading: string | null;
          content: string;
          primary_type: string | null;
          tags: string[] | null;
          order_index: number;
        }[]
      >(`/documents/${id}/chunks`),
    extractProblems: (id: number) =>
      request<{ problems: ImpProblem[]; count: number }>(`/documents/${id}/extract-problems`, {
        method: "POST",
      }),
    extractProblemsAsync: (id: number) =>
      request<{ task_id: string }>(`/documents/${id}/extract-problems-async`, { method: "POST" }),
    problemsProgress: (taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        problems: ImpProblem[] | null;
        error: string | null;
      }>(`/documents/extract-problems/progress/${taskId}`),
    remove: (id: number) => request<void>(`/documents/${id}`, { method: "DELETE" }),
    importPdf: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${BASE}/documents/import-pdf`, {
        method: "POST",
        body: fd,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return (await res.json()) as { id: number; chunks: number };
    },
    solutionsImport: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${BASE}/documents/solutions-import-async`, {
        method: "POST",
        body: fd,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return (await res.json()) as { task_id: string };
    },
    solutionsProgress: (taskId: string) =>
      request<{
        status: string;
        progress?: number;
        stage?: string;
        solutions?: { number: number; answer: string | null; analysis: string | null }[] | null;
        error?: string | null;
      }>(`/documents/solutions-import/progress/${taskId}`),
    importPdfAsync: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`${BASE}/documents/import-pdf-async`, {
        method: "POST",
        body: fd,
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return (await res.json()) as { task_id: string };
    },
    importPdfProgress: (taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        document_id: number | null;
        chunks: number | null;
        error: string | null;
      }>(`/documents/import-pdf/progress/${taskId}`),
    extractLectureAsync: (id: number) =>
      request<{ task_id: string }>(`/documents/${id}/extract-lecture-async`, { method: "POST" }),
    extractLectureProgress: (taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        total: number;
        result: {
          strategies_created: number;
          strategies_merged: number;
          knowledge_contents: number;
          new_kps: number;
          chunks: number;
        } | null;
        error: string | null;
      }>(`/documents/extract-lecture/progress/${taskId}`),
    answerBookAsync: (id: number) =>
      request<{ task_id: string }>(`/documents/${id}/answer-book-async`, { method: "POST" }),
    answerBookProgress: (taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        total: number;
        pdf_url: string | null;
        count: number;
        book_id: number | null;
        error: string | null;
      }>(`/documents/answer-book/progress/${taskId}`),
  },
  import: {
    commit: (data: Record<string, unknown>) =>
      request<{ created: number; skipped: number; linked: number; deleted: number; filled: number; problem_ids: number[] }>("/import/commit", {
        method: "POST",
        body: JSON.stringify(data),
      }),
  },
  knowledge: {
    tree: () =>
      request<
        {
          id: number;
          name: string;
          chapters: {
            id: number;
            name: string;
            knowledge_points: { id: number; name: string; contents: number }[];
          }[];
        }[]
      >("/knowledge/tree"),
    contents: (kpId: number) =>
      request<
        { id: number; content_type: string; content: string; review_status: string; chunk_id: number | null }[]
      >(`/knowledge/${kpId}/contents`),
    extractFromChunk: (chunkId: number) =>
      request<{ contents: number; new_kps: { id: number; name: string }[]; skipped: number }>(
        `/knowledge/extract-from-chunk/${chunkId}`,
        { method: "POST" },
      ),
  },
  solve: {
    problem: (problemId: number) =>
      request<{
        record_id: number;
        parsed: string | null;
        identified: string | null;
        used_techniques: number[] | null;
        no_strategy: boolean;
        steps: string | null;
        answer: string | null;
        self_check: string | null;
        confidence: number;
        candidates: { id: number; name: string; level: string }[];
        standard_answer: string | null;
        standard_analysis: string | null;
        has_standard_answer: boolean;
        solution_source: string | null;
      }>("/solve", { method: "POST", body: JSON.stringify({ problem_id: problemId }) }),
    latest: (problemId: number) =>
      request<{
        record_id: number;
        parsed: string | null;
        identified: string | null;
        used_techniques: number[] | null;
        no_strategy: boolean;
        steps: string | null;
        answer: string | null;
        self_check: string | null;
        confidence: number;
        candidates: { id: number; name: string; level: string }[];
        standard_answer: string | null;
        standard_analysis: string | null;
        has_standard_answer: boolean;
        solution_source: string | null;
      } | null>(`/solve/${problemId}/latest`),
  },
  answerBooks: {
    list: () =>
      request<
        {
          id: number;
          title: string;
          document_id: number | null;
          count: number;
          created_at: string;
        }[]
      >("/answer-books"),
    get: (id: number) =>
      request<{
        id: number;
        title: string;
        document_id: number | null;
        created_at: string;
        items: {
          id: number;
          seq: number;
          problem_id: number | null;
          content: string | null;
          answer: string | null;
          analysis: string | null;
          source: string | null;
          is_wrong: boolean;
          is_wrong_recent: boolean;
        }[];
      }>(`/answer-books/${id}`),
    check: (id: number, wrongProblemIds: number[]) =>
      request<{ checked: number; wrong: number; paper_id: number | null }>(
        `/answer-books/${id}/check`,
        { method: "POST", body: JSON.stringify({ wrong_problem_ids: wrongProblemIds }) },
      ),
    remove: (id: number) => request<void>(`/answer-books/${id}`, { method: "DELETE" }),
    bulkDelete: (ids: number[]) =>
      request<{ deleted: number }>("/answer-books/bulk-delete", {
        method: "POST",
        body: JSON.stringify({ ids }),
      }),
  },
  papers: {
    list: () =>
      request<
        { id: number; title: string; count: number; done_count: number; created_at: string }[]
      >("/papers"),
    get: (id: number) =>
      request<{
        id: number;
        title: string;
        count: number;
        done_count: number;
        created_at: string;
        items: {
          id: number;
          seq: number;
          problem_id: number;
          content: string | null;
          source_name: string | null;
          answer: string | null;
        }[];
      }>(`/papers/${id}`),
    create: (title: string, problemIds: number[]) =>
      request<{ id: number }>("/papers", {
        method: "POST",
        body: JSON.stringify({ title, problem_ids: problemIds }),
      }),
    rename: (id: number, title: string) =>
      request<{ ok: boolean }>(`/papers/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title }),
      }),
    remove: (id: number) => request<{ ok: boolean }>(`/papers/${id}`, { method: "DELETE" }),
    addItems: (id: number, problemIds: number[]) =>
      request<{ added: number; count: number }>(`/papers/${id}/items`, {
        method: "POST",
        body: JSON.stringify({ problem_ids: problemIds }),
      }),
    removeItem: (id: number, itemId: number) =>
      request<{ ok: boolean }>(`/papers/${id}/items/${itemId}`, { method: "DELETE" }),
    blankPdfAsync: (id: number) =>
      request<{ task_id: string }>(`/papers/${id}/blank-pdf-async`, { method: "POST" }),
    answerBookAsync: (id: number) =>
      request<{ task_id: string }>(`/papers/${id}/answer-book-async`, { method: "POST" }),
    taskProgress: (id: number, taskId: string) =>
      request<{
        status: string;
        progress: number;
        stage: string;
        pdf_url: string | null;
        book_id?: number | null;
        count: number;
        error: string | null;
      }>(`/papers/${id}/task/${taskId}`),
  },
  wrong: {
    list: () =>
      request<
        { problem_id: number; content: string | null; answer: string | null; created_at: string }[]
      >("/wrong-problems"),
    add: (problemId: number) =>
      request<{ ok: boolean }>(`/wrong-problems/${problemId}`, { method: "POST" }),
    remove: (problemId: number) =>
      request<void>(`/wrong-problems/${problemId}`, { method: "DELETE" }),
  },
};
