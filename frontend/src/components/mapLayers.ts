import type { FeatureCollection } from "geojson";
import type { ExpressionSpecification, GeoJSONSource, Map as MapLibre } from "maplibre-gl";
import { heatCollection, heatPaint } from "../lib/heat";
import { LEVELS } from "../lib/risk";
import type { Plan } from "../lib/types";

const EMPTY: FeatureCollection = { type: "FeatureCollection", features: [] };
const levelColor: ExpressionSpecification = [
  "match", ["get", "level"],
  1, LEVELS[1].color, 2, LEVELS[2].color, 3, LEVELS[3].color, 4, LEVELS[4].color,
  LEVELS[0].color,
];
const SELECTED_ROUTE = "#14486e";
const OTHER_ROUTE = "#8a98a3";

export function addLayers(map: MapLibre) {
  for (const id of ["heat", "routes", "checkpoints"]) map.addSource(id, { type: "geojson", data: EMPTY });
  map.addLayer({
    id: "heat", type: "circle", source: "heat",
    paint: {
      ...heatPaint(0),
      // doubles with each zoom level, so a cell keeps the same size on the ground
      "circle-radius": ["interpolate", ["exponential", 2], ["zoom"], 0, 0.68, 12, 2800],
      "circle-blur": 0.9,
      "circle-pitch-alignment": "map",
    },
  });
  map.addLayer({
    id: "routes", type: "line", source: "routes",
    layout: { "line-cap": "round", "line-join": "round", "line-sort-key": ["get", "order"] },
    paint: {
      "line-color": ["case", ["get", "selected"], SELECTED_ROUTE, OTHER_ROUTE],
      "line-width": ["case", ["get", "selected"], 6, 4],
    },
  });
  map.addLayer({
    id: "checkpoints", type: "circle", source: "checkpoints",
    layout: { "circle-sort-key": ["get", "order"] },
    paint: {
      "circle-color": levelColor,
      "circle-radius": ["case", ["get", "selected"], 6, 3.5],
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": ["case", ["get", "selected"], 2, 1],
    },
  });
}

const setData = (map: MapLibre, id: string, data: FeatureCollection) =>
  (map.getSource(id) as GeoJSONSource).setData(data);

export function showHeat(map: MapLibre, plan: Plan | null) {
  setData(map, "heat", plan ? heatCollection(plan.heatmap.points) : EMPTY);
}

export function showRoutes(map: MapLibre, plan: Plan | null, selectedId: string) {
  const routes = plan?.routes ?? [];
  setData(map, "routes", {
    type: "FeatureCollection",
    features: routes.map((route) => ({
      type: "Feature",
      geometry: { type: "LineString", coordinates: route.geometry },
      properties: { id: route.id, selected: route.id === selectedId, order: route.id === selectedId ? 1 : 0 },
    })),
  });
  setData(map, "checkpoints", {
    type: "FeatureCollection",
    features: routes.flatMap((route) =>
      route.checkpoints.map((c, index) => ({
        type: "Feature" as const,
        geometry: { type: "Point" as const, coordinates: [c.lon, c.lat] },
        properties: {
          route: route.id, index, level: c.level,
          selected: route.id === selectedId, order: route.id === selectedId ? 1 : 0,
        },
      })),
    ),
  });
}

export function showHour(map: MapLibre, hour: number, visible: boolean) {
  const paint = heatPaint(hour);
  map.setPaintProperty("heat", "circle-color", paint["circle-color"]);
  map.setPaintProperty("heat", "circle-opacity", paint["circle-opacity"]);
  map.setLayoutProperty("heat", "visibility", visible ? "visible" : "none");
}
