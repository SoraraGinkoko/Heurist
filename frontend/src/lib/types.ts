export interface Subject {
  id: number;
  name: string;
  sort_order: number;
}

export interface Chapter {
  id: number;
  subject_id: number;
  name: string;
  sort_order: number;
}

export interface KnowledgePoint {
  id: number;
  chapter_id: number;
  parent_id: number | null;
  name: string;
  sort_order: number;
  children?: KnowledgePoint[];
}

export interface QuestionType {
  id: number;
  parent_id: number | null;
  name: string;
  sort_order: number;
  children?: QuestionType[];
}

export interface ImpSolution {
  kind: string;
  title: string | null;
  content: string;
}

export interface ImpProblem {
  number?: number | null;
  content: string;
  answer: string | null;
  analysis: string | null;
  solutions: ImpSolution[];
  difficulty: number;
  knowledge_points: string[];
  question_types: string[];
  source_page: number | null;
  confidence: number | null;
  notes: string | null;
  chapter?: string | null;
  linked_problem_id?: number | null;
}

export interface Evidence {
  id: number;
  evidence_type: string;
  question_id: number | null;
  chunk_id: number | null;
  weight: number;
  evidence_role: string;
  review_status: string;
}

export interface Technique {
  id: number;
  name: string;
  category?: string | null;
  level?: string;
  recognition_features?: string | null;
  applicability_conditions?: string | null;
  core_strategy?: string | null;
  steps?: string | null;
  pitfalls?: string | null;
  review_status: string;
  version?: number;
  knowledge_point_ids?: number[];
  question_type_ids?: number[];
  problem_ids?: number[];
  evidence?: Evidence[];
  created_at?: string;
  updated_at?: string;
}

export interface SolutionIn {
  kind: string;
  title?: string | null;
  content: string;
  is_verified?: boolean;
  sort_order?: number;
}

export interface SolutionOut {
  id: number;
  kind: string;
  title?: string | null;
  content: string;
  is_verified: boolean;
  feedback?: string | null;
  sort_order: number;
}

export interface Problem {
  id: number;
  subject_id: number | null;
  chapter_id: number | null;
  content: string;
  difficulty: number;
  source_name?: string | null;
  pdf_file?: string | null;
  page_number?: number | null;
  seq?: number | null;
  answer?: string | null;
  analysis?: string | null;
  review_status: string;
  is_favorite: boolean;
  done_count?: number;
  wrong_count?: number;
  note?: string | null;
  strategy_analyzed?: boolean;
  strategy_analyzed_at?: string | null;
  has_answer?: boolean;
  has_analysis?: boolean;
  solution_source?: string | null;
  strategy_eligible?: boolean;
  created_at: string;
  updated_at: string;
  solutions: SolutionOut[];
  knowledge_points: KnowledgePoint[];
  question_types: QuestionType[];
  techniques: Technique[];
}

export interface ProblemList {
  total: number;
  items: Problem[];
}

export interface LlmSettings {
  base_url: string;
  api_key_masked: string;
  has_key: boolean;
  model: string;
  temperature: number;
  price_input_per_1m: number;
  price_output_per_1m: number;
}

export interface UsageStats {
  total: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
    cost: number;
    calls: number;
  };
  by_purpose: {
    purpose: string;
    prompt_tokens: number;
    completion_tokens: number;
    cost: number;
    calls: number;
  }[];
  by_day: { date: string; total_tokens: number; cost: number }[];
}
