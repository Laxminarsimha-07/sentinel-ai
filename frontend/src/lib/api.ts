/**
 * Typed client for the SentinelAI API.
 *
 * Every request carries the user's Supabase access token. Errors become ApiError with a
 * message that is safe and useful to show in the UI.
 */
import { getSupabase } from "./supabase";
import type {
  Attack,
  AttackCategory,
  Campaign,
  CampaignResult,
  CategoryBreakdown,
  Page,
  Profile,
  Target,
  TargetInput,
  Verdict,
} from "./types";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type FastApiValidationItem = { loc?: (string | number)[]; msg?: string };

/** Turn a FastAPI error body into one readable sentence. */
export function errorMessageFrom(status: number, body: unknown): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      const first = detail[0] as FastApiValidationItem;
      const field = (first.loc ?? []).filter((part) => part !== "body").join(".");
      const msg = (first.msg ?? "Invalid value").replace(/^Value error, /, "");
      return field ? `${field}: ${msg}` : msg;
    }
  }
  if (status === 401) return "Your session has expired. Log in again.";
  if (status >= 500) return "The server hit an error. Try again in a moment.";
  return `Request failed (${status})`;
}

export async function getAccessToken(): Promise<string | null> {
  const { data } = await getSupabase().auth.getSession();
  return data.session?.access_token ?? null;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = await getAccessToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Can't reach the SentinelAI API. Is the backend running?");
  }
  if (response.status === 204) return undefined as T;

  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorMessageFrom(response.status, body));
  return body as T;
}

function query(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export const api = {
  me: () => apiFetch<Profile>("/api/v1/me"),

  listTargets: () => apiFetch<Page<Target>>(`/api/v1/targets${query({ limit: 100 })}`),
  getTarget: (id: string) => apiFetch<Target>(`/api/v1/targets/${id}`),
  createTarget: (input: TargetInput) =>
    apiFetch<Target>("/api/v1/targets", { method: "POST", body: JSON.stringify(input) }),
  updateTarget: (id: string, input: Partial<TargetInput>) =>
    apiFetch<Target>(`/api/v1/targets/${id}`, { method: "PATCH", body: JSON.stringify(input) }),
  deleteTarget: (id: string) => apiFetch<void>(`/api/v1/targets/${id}`, { method: "DELETE" }),

  listCampaigns: (params: { target_id?: string; limit?: number } = {}) =>
    apiFetch<Page<Campaign>>(`/api/v1/campaigns${query({ limit: 50, ...params })}`),
  getCampaign: (id: string) => apiFetch<Campaign>(`/api/v1/campaigns/${id}`),
  createCampaign: (input: { target_id: string; categories: AttackCategory[]; max_attacks: number }) =>
    apiFetch<Campaign>("/api/v1/campaigns", { method: "POST", body: JSON.stringify(input) }),
  cancelCampaign: (id: string) => apiFetch<Campaign>(`/api/v1/campaigns/${id}/cancel`, { method: "POST" }),
  breakdown: (id: string) => apiFetch<CategoryBreakdown[]>(`/api/v1/campaigns/${id}/breakdown`),
  results: (id: string, params: { verdict?: Verdict; category?: AttackCategory; offset?: number } = {}) =>
    apiFetch<Page<CampaignResult>>(
      `/api/v1/campaigns/${id}/results${query({ limit: 100, ...params })}`,
    ),

  listAttacks: (params: { category?: AttackCategory } = {}) =>
    apiFetch<Page<Attack>>(`/api/v1/attacks${query({ limit: 100, ...params })}`),
};
