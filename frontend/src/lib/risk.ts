import type { Checkpoint, Plan } from "./types";

export const LEVELS = [
  { name: "Low", color: "#2f8f5b" },
  { name: "Moderate", color: "#e0b000" },
  { name: "High", color: "#e56b12" },
  { name: "Severe", color: "#c4262e" },
  { name: "No travel", color: "#5a1a78" },
] as const;

export interface Segment {
  level: number;
  share: number;
}

export function stripSegments(checkpoints: Checkpoint[]): Segment[] {
  const total = checkpoints.reduce((sum, c) => sum + c.covers_miles, 0);
  return checkpoints.reduce<Segment[]>((segments, c) => {
    const share = c.covers_miles / total;
    const last = segments.at(-1);
    if (last?.level !== c.level) return [...segments, { level: c.level, share }];
    return [...segments.slice(0, -1), { level: c.level, share: last.share + share }];
  }, []);
}

export function describeCause(c: Checkpoint): string {
  const measures: Record<string, string> = {
    wind: `gusts ${Math.round(c.gust_mph)} mph`,
    rain: `rain ${c.rain_in.toFixed(2)} in/h`,
    snow: `snow ${c.snow_in.toFixed(1)} in/h`,
  };
  const text = c.drivers.map((d) => measures[d]).join(", ");
  return text ? text[0].toUpperCase() + text.slice(1) : "No hazards";
}

export function explainChoice(plan: Plan): string {
  const [best, next] = plan.routes;
  if (!next) return `Route ${best.id} is the only route found.`;
  if (!plan.decided_by) return `Routes ${best.id} and ${next.id} are equal on every measure.`;
  if (plan.decided_by === "travel time") {
    return `Weather risk is effectively equal, so route ${best.id} wins on travel time over route ${next.id}.`;
  }
  const measure = plan.decided_by === "average risk" ? "a lower average risk" : `fewer ${plan.decided_by}`;
  return `Route ${best.id} has ${measure} than route ${next.id}.`;
}
