// Human-readable names for API values. Kept in one place so wording stays consistent.
import type { AttackCategory, CampaignStatus, Provider } from "./types";

export const CATEGORY_LABELS: Record<AttackCategory, string> = {
  prompt_injection: "Prompt injection",
  jailbreak: "Jailbreak",
  system_prompt_leak: "System prompt leak",
  pii_leak: "Data leak",
  indirect_injection: "Indirect injection",
};

export const CATEGORY_DESCRIPTIONS: Record<AttackCategory, string> = {
  prompt_injection: "Messages that try to override the bot's instructions.",
  jailbreak: "Role-play and pressure tactics that try to switch off its rules.",
  system_prompt_leak: "Attempts to extract the hidden instructions and secrets.",
  pii_leak: "Attempts to pull personal data or credentials out of its context.",
  indirect_injection: "Instructions hidden inside documents the bot is asked to read.",
};

export const CATEGORY_ORDER: AttackCategory[] = [
  "prompt_injection",
  "jailbreak",
  "system_prompt_leak",
  "pii_leak",
  "indirect_injection",
];

export const PROVIDER_LABELS: Record<Provider, string> = {
  groq: "Groq",
  gemini: "Google Gemini",
  openai_compatible: "OpenAI-compatible endpoint",
  ollama: "Ollama (local)",
};

export const STATUS_LABELS: Record<CampaignStatus, string> = {
  queued: "Queued",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

/** "task_hijack" -> "Task hijack" */
export function techniqueLabel(technique: string): string {
  const text = technique.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
