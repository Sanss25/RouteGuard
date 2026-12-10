export type Place = { label: string; lat: number; lon: number };
export type Level = 0 | 1 | 2 | 3 | 4;
export const LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const LEVEL_COLORS = ["#2e9e5b", "#e4c000", "#f08a24", "#d93025", "#6a1b9a"];
export const UNKNOWN_COLOR = "#8a8f98";

export type Checkpoint = {
  index: number; mile: number; lat: number; lon: number; eta: string;
  level: Level | null; level_name: string; reasons: string[];
  weather: { wind_mph: number; rain_in_hr: number; snow_in_hr: number } | null;
};
export type Summary = {
  no_travel_miles: number; severe_miles: number; high_miles: number; moderate_miles: number;
  low_miles: number; unknown_miles: number; avg_risk: number; worst_level: number;
};
export type Route = {
  id: string; coords: [number, number][]; distance_miles: number; duration_s: number;
  arrival: string; via: string; summary: Summary; checkpoints: Checkpoint[]; rank: number | null; recommended: boolean;
};
export type PlanResponse = {
  recommended_id: string | null; why: string[]; routes: Route[];
  heatmap: { hours: number; points: { lat: number; lon: number; levels: (number | null)[] }[] };
  assumptions: string[];
};
export type PlanRequest = {
  origin: Place; destination: Place; departure: string; load_lb: number; interval_miles: 10 | 25 | 50;
};
