// API Types for AgentMon

export interface User {
  id: number;
  email: string;
  role: "admin" | "reviewer";
  created_at: string;
}

export interface Agent {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
}

export interface AgentRun {
  id: string;
  agent_id: number;
  agent_schema_id: number | null;
  status: "queued" | "running" | "succeeded" | "failed";
  started_at: string | null;
  finished_at: string | null;
  input_preview: string | null;
  output_preview: string | null;
  trace_id: string | null;
  error: string | null;
  created_at: string;
  steps_count: number;
  feedback_count: number;
  avg_score: number | null;
}

export interface RunStep {
  id: string;
  run_id: string;
  parent_step_id: string | null;
  index: number;
  kind: "llm_call" | "tool_call" | "state_update" | "final";
  name: string;
  status: "ok" | "error" | "skipped";
  error: StepError | null;
  input_preview: string | null;
  output_preview: string | null;
  state_snapshot: Record<string, unknown> | null;
  artifacts: Record<string, unknown> | null;
  meta: Record<string, unknown> | null;
  raw: Record<string, unknown> | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  phase: string | null;
  duration_ms: number | null;
  feedback_count: number;
  avg_score: number | null;
  feedbacks?: Feedback[];
}

export interface StepError {
  type: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface AugmentedRun {
  ontology: {
    ontology_version: number;
    groups: Array<{
      id: string;
      label: string;
      description: string;
      step_ids: string[];
    }>;
  };
  summaries: {
    step_summaries: Record<string, string>;
    run_summary: string;
    step_normalized?: Record<string, StepNormalized>;
  };
  created_at: string;
}

export interface StepNormalized {
  canonical_name: string;
  phase: string;
  is_error: boolean;
  tokens_total?: number;
  duration_ms?: number;
}

export interface Feedback {
  id: number;
  run_id: string;
  step_id: string | null;
  reviewer_user_id: number;
  reviewer_email: string | null;
  score: number;
  labels: string[] | null;
  comment: string | null;
  created_at: string;
}

export interface FeedbackCreate {
  score: number;
  labels?: string[];
  comment?: string;
}

export interface AgentRunDetail extends AgentRun {
  augmented: AugmentedRun | null;
  steps: RunStep[];
  feedbacks: Feedback[];
}

export interface RunListResponse {
  items: AgentRun[];
  total: number;
  limit: number;
  offset: number;
}

export interface AgentAnalytics {
  agent_id: number;
  agent_name: string;
  runs_count: number;
  success_rate: number;
  failure_rate: number;
  avg_run_score: number | null;
  avg_step_score: number | null;
  score_distribution: Record<number, number>;
  top_labels: [string, number][];
  average_steps_per_run: number;
  common_failure_step_kinds: [string, number][];
  runs_over_time: Array<{
    date: string;
    count: number;
    avg_score: number | null;
  }>;
}

export interface Token {
  access_token: string;
  token_type: string;
}

export const AVAILABLE_MODELS = [
  {
    id: "@preset/fast-gpt-oss",
    name: "Auto (Fast GPT OSS)",
    provider: "OpenRouter",
  },
  { id: "openai/gpt-4o-mini", name: "GPT-4o Mini", provider: "OpenAI" },
  {
    id: "anthropic/claude-3-haiku",
    name: "Claude 3 Haiku",
    provider: "Anthropic",
  },
  {
    id: "google/gemini-flash-1.5",
    name: "Gemini Flash 1.5",
    provider: "Google",
  },
] as const;

export const DEFAULT_MODEL = "@preset/fast-gpt-oss";

export interface ExecuteRunRequest {
  query: string;
  model?: string;
  config?: Record<string, unknown>;
}

export interface ExecuteRunResponse {
  run_id: string;
  status: AgentRun["status"];
  message: string;
}

export interface AgentCapabilities {
  agent_id: number;
  agent_name: string;
  can_execute: boolean;
  execution_endpoint: string | null;
  requires_openai_key: boolean;
}
