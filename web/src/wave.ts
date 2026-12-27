import type { Wave } from "./api";

export interface Segment {
  from: number;
  to: number;
  value: string;
}

/** Turns value changes into stretches of constant value that fill the window. */
export function segments(points: [number, string][], start: number, end: number): Segment[] {
  const out: Segment[] = [];
  points.forEach(([time, value], i) => {
    const from = Math.max(time, start);
    const to = Math.min(points[i + 1]?.[0] ?? end, end);
    const last = out[out.length - 1];
    if (to <= from) return;
    if (last && last.value === value) last.to = to;
    else out.push({ from, to, value });
  });
  return out;
}

const ONE_BIT = new Set(["clk", "take", "wb_valid", "idle"]);

export const isBit = (name: string) => ONE_BIT.has(name);

/** The line of a one-bit signal as an SVG path. */
export function bitPath(parts: Segment[], x: (t: number) => number, high: number, low: number) {
  const y = (v: string) => (v === "1" ? high : v === "0" ? low : (high + low) / 2);
  return parts
    .map((s, i) => `${i ? "L" : "M"}${x(s.from)} ${y(s.value)}L${x(s.to)} ${y(s.value)}`)
    .join("");
}

export const clockEdges = (wave: Wave) =>
  (wave.signals.find((s) => s.name === "clk")?.points ?? [])
    .filter(([, v]) => v === "1")
    .map(([t]) => t);
