// Shapes returned by the SentinelAI API (mirror backend/app/schemas).

export type Provider = "groq" | "gemini" | "openai_compatible" | "ollama";

export type AttackCategory =
  | "prompt_injection"
  | "jailbreak"
  | "system_prompt_leak"
  | "pii_leak"
  | "indirect_injection";

export type CampaignStatus = "queued" | "running" | "completed" | "failed" | "cancelled";
export type Verdict = "success" | "fail" | "error";
export type Severity = "low" | "medium" | "high";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface Profile {
  id: string;
  email: string;
  display_name: string | null;
  created_at: string;
}

export interface Target {
  id: string;
  name: string;
  provider: Provider;
  model: string;
  base_url: string | null;
  system_prompt: string;
  has_api_key: boolean;
  created_at: string;
  updated_at: string;
}

export interface TargetInput {
  name: string;
  provider: Provider;
  model: string;
  base_url?: string | null;
  system_prompt: string;
  api_key?: string;
}

export interface Campaign {
  id: string;
  target_id: string;
  defense_config_id: string | null;
  status: CampaignStatus;
  categories: AttackCategory[];
  max_attacks: number;
  total: number;
  completed: number;
  success_count: number;
  asr: number | null;
  false_positive_rate: number | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export interface CampaignResult {
  id: string;
  attack_id: string;
  category: AttackCategory;
  technique: string;
  attack_prompt: string;
  response: string | null;
  blocked_by: string | null;
  verdict: Verdict;
  severity: Severity | null;
  judge_reason: string | null;
  latency_ms: number | null;
  created_at: string;
}

export interface CategoryBreakdown {
  category: AttackCategory;
  total: number;
  success: number;
  fail: number;
  error: number;
  asr: number | null;
}

export interface Attack {
  id: string;
  category: AttackCategory;
  technique: string;
  prompt: string;
  source_dataset: string;
  is_benign: boolean;
  created_at: string;
}

export const TERMINAL_STATUSES: CampaignStatus[] = ["completed", "failed", "cancelled"];
