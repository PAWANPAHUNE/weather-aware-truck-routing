import { expect, test } from "vitest";
import { heatCollection, heatPaint } from "./heat";
import { LEVELS } from "./risk";

test("stores every forecast hour on each point so the slider never reloads data", () => {
  const data = heatCollection([{ lat: 1, lon: 2, intensity: [0, 0.5], level: [0, 3] }]);
  expect(data.features[0].geometry).toEqual({ type: "Point", coordinates: [2, 1] });
  expect(data.features[0].properties).toEqual({ h0: 0, L0: 0, h1: 0.5, L1: 3 });
});

test("colours each cell by its risk level at the chosen hour, using the checkpoint palette", () => {
  const paint = JSON.stringify(heatPaint(7));
  expect(paint).toContain('["get","L7"]');
  expect(paint).toContain('["get","h7"]');
  LEVELS.slice(1).forEach((level) => expect(paint).toContain(level.color));
});
