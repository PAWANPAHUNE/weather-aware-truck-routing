import { useEffect, useId, useState, type KeyboardEvent } from "react";
import { searchPlaces } from "../lib/api";
import { placeOptions } from "../lib/cities";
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
  const [found, setFound] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [status, setStatus] = useState("");

  useEffect(() => {
    setFound([]);
    setStatus("");
    setActive(0);
    if (value || text.trim().length < MIN_QUERY) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      searchPlaces(text.trim(), controller.signal)
        .then((results) => {
          setFound(results);
          setActive(0);
          setStatus(results.length ? "" : "No places match. Try a city and state.");
        })
        .catch((error: Error) => error.name !== "AbortError" && setStatus(error.message));
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [text, value]);

  // A chosen city reopens the full list, so it can be swapped without clearing the box first.
  const places = open ? placeOptions(value ? "" : text, found) : [];

  const choose = (place: Place) => {
    onChange(place);
    setText(place.label);
    setOpen(false);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (!open && event.key === "ArrowDown") {
      setOpen(true);
      event.preventDefault();
      return;
    }
    if (!places.length) return;
    const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
    if (step) setActive((i) => (i + step + places.length) % places.length);
    else if (event.key === "Enter") choose(places[active]);
    else if (event.key === "Escape") setOpen(false);
    else return;
    event.preventDefault();
  };

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder="Choose a city or type an address"
        autoComplete="off"
        role="combobox"
        aria-expanded={places.length > 0}
        aria-controls={`${id}-list`}
        aria-activedescendant={places.length ? `${id}-${active}` : undefined}
        onKeyDown={onKeyDown}
        onFocus={(e) => {
          // Tabbing back onto a chosen city leaves Enter free to submit; a click reopens the list.
          setOpen(!value);
          e.target.select();
        }}
        onClick={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onChange={(e) => {
          setText(e.target.value);
          setOpen(true);
          setActive(0);
          if (value) onChange(null);
        }}
      />
      {places.length > 0 && (
        <ul id={`${id}-list`} role="listbox" className="suggestions" onMouseDown={(e) => e.preventDefault()}>
          {places.map((place, i) => (
            <li key={place.label} id={`${id}-${i}`} role="option" aria-selected={i === active}
              onClick={() => choose(place)}>
              {place.label}
            </li>
          ))}
        </ul>
      )}
      {status && <p className="hint" role="status">{status}</p>}
    </div>
  );
}
