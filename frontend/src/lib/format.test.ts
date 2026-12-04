import { describe, expect, test } from "vitest";
import { formatDuration, formatMiles, formatTime, localInputValue, toUtcIso } from "./format";

describe("format", () => {
  test("rounds durations to whole minutes without showing 60", () => {
    expect(formatDuration(3599)).toBe("1 h 0 min");
    expect(formatDuration(5400)).toBe("1 h 30 min");
  });

  test("shows fractions only for short distances", () => {
    expect(formatMiles(2.46)).toBe("2.5 mi");
    expect(formatMiles(961.6)).toBe("962 mi");
  });

  test("round-trips a local date-time input through UTC", () => {
    const value = "2026-12-06T08:30";
    expect(localInputValue(new Date(toUtcIso(value)))).toBe(value);
    expect(toUtcIso(value).endsWith("Z")).toBe(true);
  });

  test("always names the time zone", () => {
    const withZone = formatTime("2026-12-05T10:00:00Z");
    const zone = new Intl.DateTimeFormat(undefined, { timeZoneName: "short" })
      .formatToParts(new Date("2026-12-05T10:00:00Z"))
      .find((part) => part.type === "timeZoneName")!.value;
    expect(withZone).toContain(zone);
  });

  test("rejects an empty departure", () => {
    expect(() => toUtcIso("")).toThrow("departure");
  });
});
