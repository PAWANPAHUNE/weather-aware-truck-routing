import { afterEach, expect, test, vi } from "vitest";
import { fetchPlan } from "./api";

const request = { origin: { lat: 1, lon: 2 }, destination: { lat: 3, lon: 4 }, departure: "x", load_lb: 1, interval_miles: 25 };
const FORECAST = "https://api.open-meteo.com/v1/forecast?latitude=1";
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const needed = (url = FORECAST) => reply(409, { error: "Needs browser weather.", weather_urls: [url] });
const signal = new AbortController().signal;

function serve(...replies: Response[]) {
  const fake = vi.fn(async (_url: string, _init?: RequestInit) => replies.shift()!);
  vi.stubGlobal("fetch", fake);
  return fake;
}

afterEach(() => vi.unstubAllGlobals());

test("fetches the forecast itself and resends the plan when the server is refused", async () => {
  const fake = serve(needed(), reply(200, [{ hourly: 1 }]), reply(200, { recommended_id: "A" }));
  await expect(fetchPlan(request, signal)).resolves.toEqual({ recommended_id: "A" });
  expect(fake.mock.calls[1][0]).toBe(FORECAST);
  const resent = JSON.parse(fake.mock.calls[2][1]!.body as string);
  expect(resent.weather).toEqual([{ url: FORECAST, body: [{ hourly: 1 }] }]);
});

test("says so when the visitor's own connection is limited too", async () => {
  serve(needed(), reply(429, { reason: "limit" }));
  await expect(fetchPlan(request, signal)).rejects.toThrow("weather service's limit");
});

test("only ever fetches from the weather service", async () => {
  const fake = serve(needed("https://example.com/steal"));
  await expect(fetchPlan(request, signal)).rejects.toThrow("Needs browser weather.");
  expect(fake).toHaveBeenCalledTimes(1);
});

test("gives up after two rounds instead of looping", async () => {
  serve(needed(), reply(200, []), needed(), reply(200, []), needed());
  await expect(fetchPlan(request, signal)).rejects.toThrow("Needs browser weather.");
});

test("keeps the server's message for other errors", async () => {
  serve(reply(422, { error: "No route." }));
  await expect(fetchPlan(request, signal)).rejects.toThrow("No route.");
});
