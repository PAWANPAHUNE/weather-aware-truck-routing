import type { FeatureCollection, Point } from "geojson";
import type { ExpressionSpecification } from "maplibre-gl";
import { LEVELS } from "./risk";
import type { HeatPoint } from "./types";

const CALM_COLOR = "#4fa9cf";
const CALM_BASE_OPACITY = 0.06;
const CALM_WIND_OPACITY = 0.35;
const HAZARD_OPACITY = 0.5;

export function heatCollection(points: HeatPoint[]): FeatureCollection<Point> {
  return {
    type: "FeatureCollection",
    features: points.map((p) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [p.lon, p.lat] },
      properties: Object.fromEntries(
        p.intensity.flatMap((value, hour) => [
          [`h${hour}`, value],
          [`L${hour}`, p.level[hour]],
        ]),
      ),
    })),
  };
}

/**
 * Colour comes from each cell's own risk level, never from how many cells overlap.
 * Low-risk cells stay a faint blue that deepens as gusts and precipitation build.
 */
export function heatPaint(hour: number) {
  const level: ExpressionSpecification = ["get", `L${hour}`];
  const color: ExpressionSpecification = [
    "match", level,
    1, LEVELS[1].color, 2, LEVELS[2].color, 3, LEVELS[3].color, 4, LEVELS[4].color,
    CALM_COLOR,
  ];
  const opacity: ExpressionSpecification = [
    "case", ["==", level, 0],
    ["+", CALM_BASE_OPACITY, ["*", CALM_WIND_OPACITY, ["get", `h${hour}`]]],
    HAZARD_OPACITY,
  ];
  return { "circle-color": color, "circle-opacity": opacity };
}
