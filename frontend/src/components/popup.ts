import { formatDuration, formatMiles, formatTime } from "../lib/format";
import { describeCause, LEVELS } from "../lib/risk";
import type { Checkpoint, Route } from "../lib/types";

/** Built with textContent so no server string is ever parsed as HTML. */
function textBlock(lines: string[]): HTMLElement {
  const root = document.createElement("div");
  lines.forEach((text, i) => {
    const line = document.createElement(i === 0 ? "strong" : "div");
    line.textContent = text;
    root.append(line);
  });
  return root;
}

export function routePopupContent(route: Route, recommended: boolean): HTMLElement {
  return textBlock([
    `Route ${route.id}${recommended ? " (recommended)" : ""}`,
    `${formatDuration(route.duration_s)}, ${formatMiles(route.distance_miles)}`,
    `Arrives ${formatTime(route.arrival)}`,
    ...LEVELS.flatMap((level, i) =>
      route.miles_by_level[i] > 0 ? [`${level.name}: ${formatMiles(route.miles_by_level[i])}`] : [],
    ),
  ]);
}

export function popupContent(routeId: string, c: Checkpoint): HTMLElement {
  return textBlock([
    `Route ${routeId}, mile ${Math.round(c.mile)}`,
    `${LEVELS[c.level].name}. ${describeCause(c)}`,
    `ETA ${formatTime(c.eta)}`,
    `Wind ${Math.round(c.wind_mph)} mph, gusts ${Math.round(c.gust_mph)} mph`,
    `Rain ${c.rain_in.toFixed(2)} in/h, snow ${c.snow_in.toFixed(1)} in/h`,
    ...(c.load_rule ? [c.load_rule] : []),
  ]);
}
