import { Marker, Popup, type LngLatLike, type Map as MapLibre } from "maplibre-gl";
import type { Plan, Route } from "../lib/types";
import { routePopupContent } from "./popup";

// Labels sit at different fractions so routes that share a corridor do not stack their labels.
const LABEL_POSITIONS = [0.5, 0.34, 0.66];

export function openRoutePopup(map: MapLibre, route: Route, at: LngLatLike, recommended: boolean): Popup {
  return new Popup({ offset: 12 }).setLngLat(at).setDOMContent(routePopupContent(route, recommended)).addTo(map);
}

/** Adds an A/B/C button on every route; returns a function that removes them. */
export function addRouteLabels(map: MapLibre, plan: Plan, selectedId: string, onSelect: (id: string) => void) {
  let popup: Popup | null = null;
  const markers = plan.routes.map((route, i) => {
    const recommended = route.id === plan.recommended_id;
    const at = route.geometry[Math.floor(route.geometry.length * LABEL_POSITIONS[i % LABEL_POSITIONS.length])];
    const element = document.createElement("button");
    element.type = "button";
    element.className = route.id === selectedId ? "route-label selected" : "route-label";
    element.textContent = recommended ? `${route.id} \u2605` : route.id;
    element.setAttribute("aria-label", `Route ${route.id}${recommended ? ", recommended" : ""}`);
    element.addEventListener("click", (event) => {
      event.stopPropagation();
      popup?.remove();
      popup = openRoutePopup(map, route, at, recommended);
      onSelect(route.id);
    });
    return new Marker({ element }).setLngLat(at).addTo(map);
  });
  return () => markers.forEach((marker) => marker.remove());
}
