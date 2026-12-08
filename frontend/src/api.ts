// Typed klient til ProjectGuard API. Token gemmes i sessionStorage (ryddes, når fanen lukkes).

export type Role = "ADMIN" | "PROJECT_MANAGER" | "CONTROLLER" | "VIEWER";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH";

export interface User { username: string; full_name: string; role: Role }

export interface Snapshot {
  id: string; period_end: string; actual_cost: number; estimate_to_complete: number;
  estimate_at_completion: number; budget_variance: number; percent_complete: number;
  actual_hours: number; cost_performance_index: number | null;
}

export interface Project {
  id: string; project_number: string; name: string; project_type: string; project_manager: string;
  start_date: string; planned_end_date: string; status: "ACTIVE" | "COMPLETED"; currency: string;
  working_budget: number; planned_hours: number; contract_value: number;
  latest: Snapshot | null; snapshots: Snapshot[] | null;
}

export interface Factor { feature: string; value: number; contribution: number }

export interface Assessment {
  id: string; project_id: string; snapshot_id: string; risk_type: string; probability: number;
  risk_level: RiskLevel; model_version: string; baseline_flag: boolean; assessed_at: string;
  factors: Factor[]; features: Record<string, number | string>;
}

export interface MitigationAction {
  id: string; description: string; responsible: string; due_date: string | null;
  registered_by: string; registered_at: string;
}

export interface Alert {
  id: string; project_id: string; risk_type: string; assessment_id: string; latest_probability: number;
  priority: "HIGH" | "CRITICAL"; status: "OPEN" | "IN_PROGRESS" | "CLOSED"; owner: string;
  created_at: string; closed_at: string | null; closure_note: string | null;
  actions: MitigationAction[];
  history: { from_status: string | null; to_status: string; changed_by: string; changed_at: string; note: string }[];
}

export interface Overview {
  active_projects: number; total_budget: number; actual_cost: number; estimate_at_completion: number;
  budget_variance: number; high_risk_projects: number; active_alerts: number;
  avg_current_probability: number;
  risk_trend: { month: string; avg_probability: number; high: number; medium: number; low: number }[];
  top_risks: { project_id: string; project_number: string; name: string; project_manager: string;
    probability: number; risk_level: RiskLevel; budget_variance: number; percent_complete: number }[];
}

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

const TOKEN_KEY = "pg_token";
export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (t: string) => sessionStorage.setItem(TOKEN_KEY, t),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  const t = tokenStore.get();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401 && t) {
    tokenStore.clear();
    window.dispatchEvent(new Event("pg-logout"));
  }
  if (!res.ok) {
    let msg = `Fejl ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body.detail === "string") msg = body.detail;
      else if (Array.isArray(body.detail)) msg = body.detail.map((d: { msg: string }) => d.msg).join(", ");
    } catch { /* ingen JSON */ }
    throw new ApiError(res.status, msg);
  }
  return res.status === 204 ? (undefined as T) : res.json();
}

export const post = <T>(path: string, body: unknown) => api<T>(path, { method: "POST", body: JSON.stringify(body) });
export const put = <T>(path: string, body: unknown) => api<T>(path, { method: "PUT", body: JSON.stringify(body) });
