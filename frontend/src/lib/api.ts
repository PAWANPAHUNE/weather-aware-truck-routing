import type { Place, Plan, PlanRequest } from "./types";

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}/api${path}`, init);
  } catch (error) {
    if ((error as Error).name === "AbortError") throw error;
    throw new Error("Can't reach the server. Check your connection and try again.");
  }
  const body = await response.json().catch(() => null);
  if (response.ok && body) return body as T;
  if (response.status === 429) throw new Error("Too many requests. Wait a minute and try again.");
  throw new Error(body?.error ?? "The server couldn't complete the request. Try again.");
}

export const pingServer = () => call<{ status: string }>("/health");

export const searchPlaces = (query: string, signal: AbortSignal) =>
  call<{ places: Place[] }>(`/geocode?q=${encodeURIComponent(query)}`, { signal }).then((r) => r.places);

export const fetchPlan = (request: PlanRequest, signal: AbortSignal) =>
  call<Plan>("/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
