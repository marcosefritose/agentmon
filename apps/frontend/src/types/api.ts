// API Types for AgentMon

export interface User {
  id: number
  email: string
  role: 'admin' | 'reviewer'
  created_at: string
}

export interface Agent {
  id: number
  name: string
  description: string | null
  created_at: string
}

export interface AgentRun {
  id: string
  agent_id: number
  agent_schema_id: number | null
  status: 'queued' | 'running' | 'succeeded' | 'failed'
  started_at: string | null
  finished_at: string | null
  input_preview: string | null
  output_preview: string | null
  trace_id: string | null
  error: string | null
  created_at: string
  steps_count: number
  feedback_count: number
  avg_score: number | null
}

export interface RunStep {
  id: string
  run_id: string
  parent_step_id: string | null
  index: number
  kind: 'llm_call' | 'tool_call' | 'state_update' | 'final'
  name: string
  input_preview: string | null
  output_preview: string | null
  state_snapshot: Record<string, unknown> | null
  artifacts: Record<string, unknown> | null
  meta: Record<string, unknown> | null
  raw: Record<string, unknown> | null
  started_at: string | null
  finished_at: string | null
  created_at: string
  feedback_count: number
  avg_score: number | null
  feedbacks?: Feedback[]
}

export interface AugmentedRun {
  ontology: {
    ontology_version: number
    groups: Array<{
      id: string
      label: string
      description: string
      step_ids: string[]
    }>
  }
  summaries: {
    step_summaries: Record<string, string>
    run_summary: string
  }
  created_at: string
}

export interface Feedback {
  id: number
  run_id: string
  step_id: string | null
  reviewer_user_id: number
  reviewer_email: string | null
  score: number
  labels: string[] | null
  comment: string | null
  created_at: string
}

export interface FeedbackCreate {
  score: number
  labels?: string[]
  comment?: string
}

export interface AgentRunDetail extends AgentRun {
  augmented: AugmentedRun | null
  steps: RunStep[]
  feedbacks: Feedback[]
}

export interface RunListResponse {
  items: AgentRun[]
  total: number
  limit: number
  offset: number
}

export interface AgentAnalytics {
  agent_id: number
  agent_name: string
  runs_count: number
  success_rate: number
  failure_rate: number
  avg_run_score: number | null
  avg_step_score: number | null
  score_distribution: Record<number, number>
  top_labels: [string, number][]
  average_steps_per_run: number
  common_failure_step_kinds: [string, number][]
  runs_over_time: Array<{ date: string; count: number; avg_score: number | null }>
}

export interface Token {
  access_token: string
  token_type: string
}
