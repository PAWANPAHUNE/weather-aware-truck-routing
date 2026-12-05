import type { Place } from "./types";

/** Common freight cities, offered before the visitor types. Coordinates come from the app's own place search. */
export const POPULAR_CITIES: readonly Place[] = (
  [
    ["Atlanta, Georgia", 33.7544657, -84.3898151],
    ["Chicago, Illinois", 41.8755616, -87.6244212],
    ["Columbus, Ohio", 39.9622601, -83.0007065],
    ["Dallas, Texas", 32.7762719, -96.7968559],
    ["Denver, Colorado", 39.7392364, -104.984862],
    ["Houston, Texas", 29.7589382, -95.3676974],
    ["Indianapolis, Indiana", 39.7683331, -86.1583502],
    ["Kansas City, Missouri", 39.100105, -94.5781416],
    ["Los Angeles, California", 34.0536923, -118.2427676],
    ["Memphis, Tennessee", 35.146026, -90.0517786],
    ["Miami, Florida", 25.7741566, -80.1935973],
    ["Nashville, Tennessee", 36.1622767, -86.7742984],
    ["New York", 40.7127281, -74.0060152],
    ["Phoenix, Arizona", 33.4484367, -112.074141],
    ["Saint Louis, Missouri", 38.6254063, -90.190009],
    ["Seattle, Washington", 47.6038321, -122.330062],
  ] as const
).map(([name, lat, lon]) => ({ label: `${name}, United States`, lat, lon }));

/** Matching popular cities first, then any other search results. */
export function placeOptions(text: string, found: readonly Place[]): Place[] {
  const typed = text.trim().toLowerCase();
  const popular = POPULAR_CITIES.filter((city) => city.label.toLowerCase().startsWith(typed));
  const shown = new Set(popular.map((city) => city.label));
  return [...popular, ...found.filter((place) => !shown.has(place.label))];
}
