export type RagMode = "rag_llm" | "fallback_faq" | "no_context";

export type LlmProvider =
  | "auto"
  | "gemini"
  | "openai"
  | "groq"
  | "anthropic"
  | "openrouter"
  | "deepseek";

export interface ApiKeyConfig {
  apiKey: string;
  provider: LlmProvider;
}

export interface FaqSource {
  id?: number;
  question?: string;
  question_en?: string;
  category?: string;
  source: string;
  score: number;
  tfidf_score?: number;
  bm25_score?: number;
  excerpt?: string;
}

export interface ChatMessage {
  role: "user" | "bot";
  text: string;
  mode?: RagMode;
  model?: string | null;
  provider?: string | null;
  sources?: FaqSource[];
  cached?: boolean;
  is_crisis?: boolean;
  predicted_category?: string | null;
  category_confidence?: number;
}

export interface ChatStateResponse {
  status?: string;
  request_id?: string;
  history: ChatMessage[];
  faq_count: number;
  quick_prompts: string[];
  server_llm_configured?: boolean;
  server_provider?: string | null;
}

export interface ChatApiResponse {
  status?: string;
  request_id?: string;
  reply: string;
  mode: RagMode;
  model: string | null;
  provider?: string | null;
  sources: FaqSource[];
  cached?: boolean;
  is_crisis?: boolean;
  predicted_category?: string | null;
  category_confidence?: number;
}

export interface FaqListItem {
  id: number;
  category: string;
  question: string;
  keywords?: string;
  source: string;
}

export interface FaqListResponse {
  status?: string;
  request_id?: string;
  count: number;
  faqs: FaqListItem[];
}

export interface DatasetMetadata {
  name: string;
  author: string;
  source_url: string;
  file_name: string;
  license: string;
  preprocessing: string[];
  total_faqs: number;
  category_distribution: Record<string, number>;
}

export interface EvaluationMetrics {
  total_cases: number;
  in_domain_cases: number;
  ood_cases: number;
  top1_accuracy_pct: number;
  recall_at_3_pct: number;
  ood_rejection_pct: number;
  overall_pass_pct: number;
  avg_relevant_cosine_score: number;
  min_score_threshold: number;
}

export interface EvaluationCaseResult {
  id: string;
  type: string;
  query: string;
  expected: string;
  predicted: string;
  score: number;
  tfidf_score?: number;
  bm25_score?: number;
  match_rank: string;
  passed: boolean;
  status: string;
}

export interface MethodComparisonItem {
  key: string;
  label: string;
  top1_accuracy_pct: number;
  recall_at_3_pct: number;
  ood_rejection_pct: number;
  avg_score: number;
}

export interface MlClassMetric {
  category: string;
  precision_pct: number;
  recall_pct: number;
  f1_pct: number;
  support: number;
}

export interface MlClassifierEvaluation {
  algorithm: string;
  split_ratio: string;
  train_count: number;
  test_count: number;
  accuracy_pct: number;
  macro_f1_pct: number;
  per_class: MlClassMetric[];
}

export interface EvaluationReportResponse {
  status?: string;
  request_id?: string;
  dataset: DatasetMetadata;
  metrics: EvaluationMetrics;
  method_comparison: MethodComparisonItem[];
  ml_classifier: MlClassifierEvaluation;
  cases: EvaluationCaseResult[];
}
