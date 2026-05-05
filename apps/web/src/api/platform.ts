import { apiClient } from "./client";

export type LlmProviderProfile = {
  id: string;
  label: string;
  provider_type: string;
  base_url: string;
  model: string;
  batch_enabled: boolean;
  interactive_enabled: boolean;
  api_key_masked: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export async function fetchOverview() {
  const { data } = await apiClient.get("/overview");
  return data;
}

export async function fetchExperiments() {
  const { data } = await apiClient.get("/experiments");
  return data;
}

export async function fetchScenes() {
  const { data } = await apiClient.get("/scenes");
  return data;
}

export async function createRun(
  experimentId: string,
  seed?: number,
  injectedEvents?: Array<{
    step: number;
    event: string;
    type?: string;
    description?: string;
    scope?: string;
    target?: string | null;
    impact_override?: Record<string, number> | null;
  }>
) {
  const { data } = await apiClient.post("/runs", {
    experiment_id: experimentId,
    seed: seed ?? Date.now(),
    steps: 24,
    injected_events: injectedEvents ?? [],
  });
  return data;
}

export async function fetchRunSummary(runId: string) {
  const { data } = await apiClient.get(`/runs/${runId}`);
  return data;
}

export async function injectEvent(
  runId: string,
  event: {
    event: string;
    type?: string;
    description?: string;
    scope?: string;
    target?: string | null;
    impact_override?: Record<string, number> | null;
  }
) {
  const { data } = await apiClient.post(`/runs/${runId}/inject`, {
    step: 0,
    ...event,
  });
  return data as { ok: boolean; message: string };
}

export async function fetchRunResult(runId: string) {
  const { data } = await apiClient.get(`/results/${runId}`);
  return data;
}

const RUN_RECORD_KEY = "campus-mas-latest-runs";

export function saveLatestRunRecord(experimentId: string, runId: string) {
  if (typeof window === "undefined") return;
  const current = loadRunRecordMap();
  current[experimentId] = { runId, savedAt: Date.now() };
  window.localStorage.setItem(RUN_RECORD_KEY, JSON.stringify(current));
}

export function getLatestRunRecord(experimentId: string) {
  if (typeof window === "undefined") return null;
  const current = loadRunRecordMap();
  return current[experimentId] ?? null;
}

function loadRunRecordMap(): Record<string, { runId: string; savedAt: number }> {
  if (typeof window === "undefined") return {};
  try {
    const raw = window.localStorage.getItem(RUN_RECORD_KEY);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

export async function requestDialogueReply(payload: {
  scene_id: string;
  source_id: string;
  target_id: string;
  mode: string;
  event?: string | null;
  user_message: string;
  source_state: Record<string, unknown>;
  target_state: Record<string, unknown>;
  memory?: string[];
}) {
  const { data } = await apiClient.post("/dialogue/reply", payload);
  return data as {
    reply: string;
    provider: string;
    model: string;
    mode: string;
    used_fallback: boolean;
    cache_hit: boolean;
    elapsed_ms: number;
    prompt_digest: string;
  };
}

export async function fetchLlmProviders() {
  const { data } = await apiClient.get("/llm/providers");
  return data as { active_provider_id: string | null; providers: LlmProviderProfile[] };
}

export async function createLlmProvider(payload: {
  label: string;
  provider_type: string;
  base_url: string;
  model: string;
  api_key: string;
  batch_enabled: boolean;
  interactive_enabled: boolean;
}) {
  const { data } = await apiClient.post("/llm/providers", payload);
  return data as LlmProviderProfile;
}

export async function updateLlmProvider(
  providerId: string,
  payload: {
    label?: string;
    provider_type?: string;
    base_url?: string;
    model?: string;
    api_key?: string;
    batch_enabled?: boolean;
    interactive_enabled?: boolean;
  }
) {
  const { data } = await apiClient.put(`/llm/providers/${providerId}`, payload);
  return data as LlmProviderProfile;
}

export async function activateLlmProvider(providerId: string) {
  const { data } = await apiClient.post(`/llm/providers/${providerId}/activate`);
  return data as { active_provider_id: string | null; providers: LlmProviderProfile[] };
}

export async function deleteLlmProvider(providerId: string) {
  const { data } = await apiClient.delete(`/llm/providers/${providerId}`);
  return data as { active_provider_id: string | null; providers: LlmProviderProfile[] };
}
