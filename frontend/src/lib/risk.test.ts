import { describe, expect, test } from "vitest";
import { describeCause, explainChoice, stripSegments } from "./risk";
import type { Checkpoint, Plan } from "./types";

const checkpoint = (over: Partial<Checkpoint>): Checkpoint => ({
  mile: 0, covers_miles: 10, lat: 0, lon: 0, eta: "", level: 0, drivers: [], load_rule: null,
  wind_mph: 0, gust_mph: 0, rain_in: 0, snow_in: 0, ...over,
});

describe("risk", () => {
  test("merges neighbouring checkpoints of the same level into one strip segment", () => {
    const segments = stripSegments([checkpoint({}), checkpoint({}), checkpoint({ level: 3, covers_miles: 20 })]);
    expect(segments).toEqual([{ level: 0, share: 0.5 }, { level: 3, share: 0.5 }]);
  });

  test("states the measurement behind a risk level", () => {
    const text = describeCause(checkpoint({ level: 2, drivers: ["wind", "rain"], gust_mph: 38.2, rain_in: 0.3 }));
    expect(text).toBe("Gusts 38 mph, rain 0.30 in/h");
  });

  test("calm checkpoints say so", () => {
    expect(describeCause(checkpoint({}))).toBe("No hazards");
  });

  test("names the rule that decided the recommendation", () => {
    const plan = { recommended_id: "B", decided_by: "Severe miles", routes: [{ id: "B" }, { id: "A" }] } as Plan;
    expect(explainChoice(plan)).toBe("Route B has fewer Severe miles than route A.");
  });

  test("explains a travel-time decision as a tie on risk", () => {
    const plan = { recommended_id: "A", decided_by: "travel time", routes: [{ id: "A" }, { id: "C" }] } as Plan;
    expect(explainChoice(plan)).toBe("Weather risk is effectively equal, so route A wins on travel time over route C.");
  });
});
