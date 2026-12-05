import { describe, expect, test } from "vitest";
import { POPULAR_CITIES, placeOptions } from "./cities";

const found = [
  { label: "Houston, Texas, United States", lat: 29.7589382, lon: -95.3676974 },
  { label: "Houston, Missouri, United States", lat: 37.3261588, lon: -91.955988 },
];

describe("placeOptions", () => {
  test("offers every popular city before anything is typed", () => {
    expect(placeOptions("", [])).toEqual(POPULAR_CITIES);
  });

  test("narrows the popular cities by what is typed, ignoring case", () => {
    expect(placeOptions("  hOu", []).map((c) => c.label)).toEqual(["Houston, Texas, United States"]);
  });

  test("adds search results after the matching popular cities without repeats", () => {
    expect(placeOptions("Houston", found).map((c) => c.label)).toEqual([
      "Houston, Texas, United States",
      "Houston, Missouri, United States",
    ]);
  });

  test("shows only search results for places outside the list", () => {
    const place = { label: "Laredo, Texas, United States", lat: 27.5, lon: -99.5 };
    expect(placeOptions("Laredo", [place])).toEqual([place]);
  });

  test("lists popular cities alphabetically with coordinates inside the United States", () => {
    const labels = POPULAR_CITIES.map((c) => c.label);
    expect(labels).toEqual([...labels].sort((a, b) => a.localeCompare(b)));
    expect(POPULAR_CITIES.every((c) => c.lat > 24 && c.lat < 50 && c.lon > -125 && c.lon < -66)).toBe(true);
  });
});
