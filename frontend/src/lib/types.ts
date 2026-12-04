export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface PlanRequest {
  origin: { lat: number; lon: number };
  destination: { lat: number; lon: number };
  departure: string;
  load_lb: number;
  interval_miles: number;
}

export interface Checkpoint {
  mile: number;
  covers_miles: number;
  lat: number;
  lon: number;
  eta: string;
  level: number;
  drivers: string[];
  load_rule: string | null;
  wind_mph: number;
  gust_mph: number;
  rain_in: number;
  snow_in: number;
}

export interface Route {
  id: string;
  rank: number;
  profile: "truck" | "car";
  distance_miles: number;
  duration_s: number;
  arrival: string;
  miles_by_level: number[];
  average_risk: number;
  max_level: number;
  checkpoints: Checkpoint[];
  geometry: [number, number][];
}

export interface HeatPoint {
  lat: number;
  lon: number;
  intensity: number[];
  level: number[];
}

export interface Plan {
  departure: string;
  recommended_id: string;
  decided_by: string | null;
  warnings: string[];
  routes: Route[];
  heatmap: { start: string; points: HeatPoint[] };
}
