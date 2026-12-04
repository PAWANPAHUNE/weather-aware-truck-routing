const SHORT_DISTANCE_MILES = 10;

export function formatDuration(seconds: number): string {
  const minutes = Math.round(seconds / 60);
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

export function formatMiles(miles: number): string {
  return `${miles < SHORT_DISTANCE_MILES ? miles.toFixed(1) : Math.round(miles)} mi`;
}

export function formatTime(iso: string | Date): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZoneName: "short",
  });
}

/** Value for a datetime-local input, in the browser's own time zone. */
export function localInputValue(date: Date): string {
  const shifted = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return shifted.toISOString().slice(0, 16);
}

export function toUtcIso(localValue: string): string {
  const date = new Date(localValue);
  if (!localValue || Number.isNaN(date.getTime())) throw new Error("Choose a departure date and time.");
  return date.toISOString();
}
