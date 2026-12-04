import { useCallback, useEffect, useRef, useState } from "react";
import { CheckpointList } from "./components/CheckpointList";
import { HeatControls } from "./components/HeatControls";
import { MapView, type Focus } from "./components/MapView";
import { RouteList } from "./components/RouteList";
import { TripForm } from "./components/TripForm";
import { fetchPlan, pingServer } from "./lib/api";
import type { Plan, PlanRequest } from "./lib/types";

type Server = "waking" | "ready" | "down";

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [focus, setFocus] = useState<Focus | null>(null);
  const [hour, setHour] = useState(0);
  const [heatVisible, setHeatVisible] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [server, setServer] = useState<Server>("waking");
  const inFlight = useRef<AbortController | null>(null);

  useEffect(() => {
    pingServer().then(() => setServer("ready"), () => setServer("down"));
  }, []);

  const select = useCallback((id: string) => {
    setSelectedId(id);
    setFocus(null);
  }, []);

  const focusCheckpoint = useCallback((next: Focus) => {
    setSelectedId(next.routeId);
    setFocus(next);
  }, []);

  const submit = async (request: PlanRequest) => {
    inFlight.current?.abort();
    const controller = new AbortController();
    inFlight.current = controller;
    setBusy(true);
    setError("");
    try {
      const next = await fetchPlan(request, controller.signal);
      setPlan(next);
      select(next.recommended_id);
      setHour(0);
      setServer("ready");
    } catch (problem) {
      if ((problem as Error).name === "AbortError") return;
      setPlan(null);
      setFocus(null);
      setError((problem as Error).message);
    } finally {
      if (inFlight.current === controller) setBusy(false);
    }
  };

  const selected = plan?.routes.find((r) => r.id === selectedId);
  return (
    <main>
      <aside>
        <header>
          <h1>Weather-aware truck routing</h1>
          <p>Compare routes by the weather you'll meet when you get there.</p>
        </header>
        <TripForm busy={busy} onSubmit={submit} />
        <div aria-live="polite">
          {server !== "ready" && !plan && (
            <p className="hint">
              {server === "waking" ? "Waking the server. This can take a minute." : "The server isn't responding yet. You can still try."}
            </p>
          )}
          {error && <p className="error" role="alert">{error}</p>}
        </div>
        {plan && selected && (
          <>
            <RouteList plan={plan} selectedId={selectedId} onSelect={select} />
            <CheckpointList route={selected}
              onFocus={(checkpoint) => focusCheckpoint({ routeId: selected.id, checkpoint })} />
          </>
        )}
      </aside>
      <div className="stage">
        <MapView plan={plan} selectedId={selectedId} focus={focus} hour={hour} heatVisible={heatVisible}
          onSelect={select} onFocus={focusCheckpoint} />
        {plan && (
          <HeatControls key={plan.heatmap.start} start={plan.heatmap.start} hour={hour} visible={heatVisible}
            onHour={setHour} onVisible={setHeatVisible} />
        )}
      </div>
    </main>
  );
}
