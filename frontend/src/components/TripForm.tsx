import { useState, type FormEvent } from "react";
import { localInputValue, toUtcIso } from "../lib/format";
import type { Place, PlanRequest } from "../lib/types";
import { PlaceInput } from "./PlaceInput";

const INTERVALS = [10, 25, 50];
const DEFAULT_LOAD_LB = 35_000;
const MAX_LOAD_LB = 100_000;
const DEFAULT_LEAD_MS = 60 * 60 * 1000;

interface Props {
  busy: boolean;
  onSubmit: (request: PlanRequest) => void;
}

export function TripForm({ busy, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(() => localInputValue(new Date(Date.now() + DEFAULT_LEAD_MS)));
  const [load, setLoad] = useState(String(DEFAULT_LOAD_LB));
  const [intervalMiles, setIntervalMiles] = useState(25);
  const [problem, setProblem] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!origin || !destination) return setProblem("Pick an origin and a destination from the suggestions.");
    try {
      const point = ({ lat, lon }: Place) => ({ lat, lon });
      onSubmit({
        origin: point(origin),
        destination: point(destination),
        departure: toUtcIso(departure),
        load_lb: Number(load),
        interval_miles: intervalMiles,
      });
      setProblem("");
    } catch (error) {
      setProblem((error as Error).message);
    }
  };

  return (
    <form onSubmit={submit} className="trip-form">
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
      <PlaceInput label="Destination" value={destination} onChange={setDestination} />
      <div className="row">
        <div className="field">
          <label htmlFor="departure">Departure (your time)</label>
          <input id="departure" type="datetime-local" required value={departure}
            onChange={(e) => setDeparture(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="load">Load weight (lb)</label>
          <input id="load" type="number" required min={0} max={MAX_LOAD_LB} value={load}
            onChange={(e) => setLoad(e.target.value)} />
        </div>
      </div>
      <fieldset className="intervals">
        <legend>Check weather every</legend>
        {INTERVALS.map((miles) => (
          <label key={miles}>
            <input type="radio" name="interval" checked={intervalMiles === miles} onChange={() => setIntervalMiles(miles)} />
            <span>{miles} mi</span>
          </label>
        ))}
      </fieldset>
      {problem && <p className="error" role="alert">{problem}</p>}
      <button type="submit" className="primary" disabled={busy}>
        {busy ? "Comparing routes…" : "Compare routes"}
      </button>
    </form>
  );
}
