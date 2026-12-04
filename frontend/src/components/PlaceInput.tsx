import { useEffect, useId, useState, type KeyboardEvent } from "react";
import { searchPlaces } from "../lib/api";
import type { Place } from "../lib/types";

const DEBOUNCE_MS = 300;
const MIN_QUERY = 3;

interface Props {
  label: string;
  value: Place | null;
  onChange: (place: Place | null) => void;
}

export function PlaceInput({ label, value, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState("");
  const [places, setPlaces] = useState<Place[]>([]);
  const [active, setActive] = useState(0);
  const [status, setStatus] = useState("");

  useEffect(() => {
    setPlaces([]);
    setStatus("");
    if (value || text.trim().length < MIN_QUERY) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      searchPlaces(text.trim(), controller.signal)
        .then((found) => {
          setPlaces(found);
          setActive(0);
          setStatus(found.length ? "" : "No places match. Try a city and state.");
        })
        .catch((error: Error) => error.name !== "AbortError" && setStatus(error.message));
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text, value]);

  const choose = (place: Place) => {
    onChange(place);
    setText(place.label);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (!places.length) return;
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) setActive((i) => (i + step + places.length) % places.length);
    else if (event.key === "Enter") choose(places[active]);
    else if (event.key === "Escape") setPlaces([]);
    else return;
    event.preventDefault();
  };

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder="City, state or address"
        autoComplete="off"
        role="combobox"
        aria-expanded={places.length > 0}
        aria-controls={`${id}-list`}
        aria-activedescendant={places.length ? `${id}-${active}` : undefined}
        onKeyDown={onKeyDown}
        onChange={(e) => {
          setText(e.target.value);
          if (value) onChange(null);
        }}
      />
      {places.length > 0 && (
        <ul id={`${id}-list`} role="listbox" className="suggestions">
          {places.map((place, i) => (
            <li key={place.label} id={`${id}-${i}`} role="option" aria-selected={i === active}
              onMouseDown={() => choose(place)}>
              {place.label}
            </li>
          ))}
        </ul>
      )}
      {status && <p className="hint" role="status">{status}</p>}
    </div>
  );
}
