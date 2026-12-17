import { describe, expect, it } from "vitest";
import { compactNumber, formatMinutes, metricLabel, niceTicks, plural, shortDay, timeAgo } from "./format";

describe("formatMinutes", () => {
  it("formats hours and minutes", () => {
    expect(formatMinutes(245)).toBe("4h 5m");
    expect(formatMinutes(40)).toBe("40m");
    expect(formatMinutes(120)).toBe("2h");
    expect(formatMinutes(null)).toBe("–");
  });
});

describe("shortDay", () => {
  it("reads calendar days without timezone drift", () => {
    expect(shortDay("2026-12-05")).toBe("Dec 5");
    expect(shortDay("2026-01-31")).toBe("Jan 31");
  });
});

describe("compactNumber", () => {
  it("keeps small numbers whole and compacts large ones", () => {
    expect(compactNumber(1284)).toBe("1,284");
    expect(compactNumber(12900)).toBe("12.9K");
    expect(compactNumber(4_200_000)).toBe("4.2M");
  });
});

describe("niceTicks", () => {
  it("rounds the top up to a clean step", () => {
    expect(niceTicks(7.3)).toEqual([0, 2, 4, 6, 8]);
    expect(niceTicks(420)).toEqual([0, 200, 400, 600]);
    expect(niceTicks(60)).toEqual([0, 20, 40, 60]);
    expect(niceTicks(0)).toEqual([0, 1]);
  });
});

describe("plural / metricLabel / timeAgo", () => {
  it("pluralizes", () => {
    expect(plural(1, "day")).toBe("1 day");
    expect(plural(3, "day")).toBe("3 days");
  });
  it("labels metrics with units", () => {
    expect(metricLabel("screen_time_min")).toBe("Screen time (min)");
    expect(metricLabel("steps")).toBe("Steps");
  });
  it("describes elapsed time", () => {
    const now = new Date("2026-12-17T12:00:00Z");
    expect(timeAgo("2026-12-17T11:59:30Z", now)).toBe("just now");
    expect(timeAgo("2026-12-17T09:00:00Z", now)).toBe("3h ago");
    expect(timeAgo("2026-12-16T09:00:00Z", now)).toBe("yesterday");
  });
});
