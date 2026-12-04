import type { Place, Plan, PlanRequest } from "./types";

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
const FORECAST_PREFIX = "https://api.open-meteo.com/v1/forecast?";
const MAX_FORECAST_ROUNDS = 2;

interface Forecast {
  url: string;
  body: unknown;
}

async function fetchForecast(url: string, signal: AbortSignal): Promise<Forecast> {
  let response: Response;
  try {
    response = await fetch(url, { signal });
  } catch (error) {
    if ((error as Error).name === "AbortError") throw error;
    throw new Error("Can't reach the weather service. Check your connection and try again.");
  }
  if (response.status === 429) throw new Error("The weather service's limit was reached. Try again later.");
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok || body === null) throw new Error("The weather service couldn't provide a forecast. Try again.");
  return { url, body };
}

class ApiError extends Error {
  readonly weatherUrls: string[];

  constructor(message: string, weatherUrls: string[] = []) {
    super(message);
    this.weatherUrls = weatherUrls;
  }
}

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
  throw new ApiError(body?.error ?? "The server couldn't complete the request. Try again.", body?.weather_urls);
}

export const pingServer = () => call<{ status: string }>("/health");

export const searchPlaces = (query: string, signal: AbortSignal) =>
  call<{ places: Place[] }>(`/geocode?q=${encodeURIComponent(query)}`, { signal }).then((r) => r.places);

const postPlan = (body: PlanRequest & { weather?: Forecast[] }, signal: AbortSignal) =>
  call<Plan>("/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

/**
 * The hosted server shares its address with other apps, so the weather service can refuse it.
 * The server then lists the forecasts it needs, and the visitor's browser fetches them.
 */
export async function fetchPlan(request: PlanRequest, signal: AbortSignal): Promise<Plan> {
  let weather: Forecast[] | undefined;
  for (let round = 0; ; round += 1) {
    try {
      return await postPlan({ ...request, weather }, signal);
    } catch (error) {
      const urls = error instanceof ApiError ? error.weatherUrls : [];
      const trusted = urls.length > 0 && urls.every((url) => url.startsWith(FORECAST_PREFIX));
      if (!trusted || round >= MAX_FORECAST_ROUNDS) throw error;
      weather = await Promise.all(urls.map((url) => fetchForecast(url, signal)));
    }
  }
}
