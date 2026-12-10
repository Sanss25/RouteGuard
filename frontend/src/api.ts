import type { PlanRequest, PlanResponse, Place } from "./types";
const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

async function json<T>(r: Response): Promise<T> {
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(body.error ?? `Request failed (${r.status})`);
  return body as T;
}

export const geocode = (q: string, signal?: AbortSignal) =>
  fetch(`${BASE}/api/geocode?q=${encodeURIComponent(q)}`, { signal })
    .then((r) => json<{ results: Place[] }>(r)).then((d) => d.results);

export const plan = (req: PlanRequest) =>
  fetch(`${BASE}/api/plan`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      origin: { lat: req.origin.lat, lon: req.origin.lon },
      destination: { lat: req.destination.lat, lon: req.destination.lon },
      departure: req.departure, load_lb: req.load_lb, interval_miles: req.interval_miles,
    }),
  }).then((r) => json<PlanResponse>(r));
