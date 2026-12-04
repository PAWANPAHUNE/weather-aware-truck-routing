import { LngLatBounds, Map as MapLibre, NavigationControl, Popup, setWorkerUrl, type LngLatLike } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useRef, useState } from "react";
import { singlePopup } from "../lib/singlePopup";
import type { Checkpoint, Plan, Route } from "../lib/types";
import { addLayers, showHeat, showHour, showRoutes } from "./mapLayers";
import { popupContent } from "./popup";
import { addRouteLabels, openRoutePopup } from "./routeLabels";

const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";
const US_CENTER: [number, number] = [-96, 38.5];
// The bundler must emit the worker itself; the library cannot locate it after bundling.
setWorkerUrl(workerUrl);

export interface Focus {
  routeId: string;
  checkpoint: Checkpoint;
}

interface Props {
  plan: Plan | null;
  selectedId: string;
  focus: Focus | null;
  hour: number;
  heatVisible: boolean;
  onSelect: (id: string) => void;
  onFocus: (focus: Focus) => void;
}

export function MapView(props: Props) {
  const { plan, selectedId, focus, hour, heatVisible } = props;
  const container = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibre | null>(null);
  const latest = useRef(props);
  latest.current = props;
  const popups = useRef(singlePopup()).current;
  const pickRoute = (route: Route, at: LngLatLike) => {
    const recommended = route.id === latest.current.plan?.recommended_id;
    popups.show(openRoutePopup(mapRef.current!, route, at, recommended));
    latest.current.onSelect(route.id);
  };
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const map = new MapLibre({ container: container.current!, style: STYLE_URL, center: US_CENTER, zoom: 3.6 });
    mapRef.current = map;
    map.addControl(new NavigationControl({ showCompass: false }), "top-right");
    map.on("error", () => !map.isStyleLoaded() && setFailed(true));
    map.on("load", () => {
      addLayers(map);
      setReady(true);
      setFailed(false);
    });
    map.on("click", "checkpoints", (event) => {
      const { route, index } = event.features![0].properties as { route: string; index: number };
      const checkpoint = latest.current.plan?.routes.find((r) => r.id === route)?.checkpoints[index];
      if (checkpoint) latest.current.onFocus({ routeId: route, checkpoint });
    });
    map.on("click", "routes", (event) => {
      if (map.queryRenderedFeatures(event.point, { layers: ["checkpoints"] }).length) return;
      const route = latest.current.plan?.routes.find((r) => r.id === event.features![0].properties.id);
      if (route) pickRoute(route, event.lngLat);
    });
    for (const layer of ["routes", "checkpoints"]) {
      map.on("mouseenter", layer, () => (map.getCanvas().style.cursor = "pointer"));
      map.on("mouseleave", layer, () => (map.getCanvas().style.cursor = ""));
    }
    return () => {
      setReady(false);
      map.remove();
    };
  }, []);

  useEffect(() => {
    if (!ready) return;
    const map = mapRef.current!;
    showHeat(map, plan);
    popups.clear(); // popups describe the previous trip
    if (!plan) return;
    const bounds = new LngLatBounds();
    plan.routes.forEach((r) => r.geometry.forEach((c) => bounds.extend(c)));
    map.fitBounds(bounds, { padding: { top: 50, left: 50, right: 50, bottom: 150 }, duration: 600 });
  }, [ready, plan]);

  useEffect(() => {
    if (ready) showRoutes(mapRef.current!, plan, selectedId);
  }, [ready, plan, selectedId]);

  useEffect(() => {
    if (!ready) return;
    showHour(mapRef.current!, hour, heatVisible);
  }, [ready, hour, heatVisible, plan]);

  useEffect(() => {
    if (!ready || !plan) return;
    return addRouteLabels(mapRef.current!, plan, selectedId, pickRoute);
  }, [ready, plan, selectedId]);

  useEffect(() => {
    if (!ready || !focus) return;
    const map = mapRef.current!;
    const at: [number, number] = [focus.checkpoint.lon, focus.checkpoint.lat];
    const popup = new Popup({ offset: 10 })
      .setLngLat(at)
      .setDOMContent(popupContent(focus.routeId, focus.checkpoint))
      .addTo(map);
    popups.show(popup);
    if (!map.getBounds().contains(at)) map.easeTo({ center: at });
    return () => void popup.remove();
  }, [ready, focus]);

  return (
    <div className="map">
      <div ref={container} className="map-canvas" />
      {failed && !ready && <p className="map-error" role="alert">The map couldn't load. Reload the page to retry.</p>}
    </div>
  );
}
