export type Interval = {
  from: number;
  to: number;
  rock: string;
  grade: number | null;
};
export type Hole = { id: string; x: number; y: number; log: Interval[] };
export function readHoles(text: string) {
  const lines = text.trim().split(/\r?\n/);
  if (
    lines.shift()?.trim() !==
      "hole_id,latitude,longitude,from_m,to_m,lithology,copper_pct" ||
    !lines.length ||
    lines.length > 5000
  )
    throw Error("Use the drillhole CSV template with 1–5,000 intervals.");
  const holes = new Map<string, Hole>();
  for (const [i, line] of lines.entries()) {
    const fields = line.split(",").map((s) => s.trim());
    const [id, y, x, a, b, rock, g] = fields;
    const numeric = (s: string) =>
      /^-?(?:\d+(?:\.\d*)?|\.\d+)$/.test(s) && Number.isFinite(+s);
    if (
      fields.length !== 7 ||
      !/^[A-Za-z0-9._-]{1,60}$/.test(id) ||
      ![x, y, a, b].every(numeric) ||
      Math.abs(+x) > 180 ||
      Math.abs(+y) > 85 ||
      +a < 0 ||
      +b <= +a ||
      +b > 100000 ||
      !rock ||
      rock.length > 60 ||
      (g !== "" && (!numeric(g) || +g < 0 || +g > 100))
    )
      throw Error("Check drillhole row " + (i + 2));
    const h: Hole = holes.get(id) ?? { id, x: +x, y: +y, log: [] };
    if (h.x !== +x || h.y !== +y) throw Error("Inconsistent collar for " + id);
    h.log.push({ from: +a, to: +b, rock, grade: g === "" ? null : +g });
    holes.set(id, h);
  }
  for (const h of holes.values()) {
    h.log.sort((a, b) => a.from - b.from);
    if (h.log.some((r, i) => i > 0 && h.log[i - 1].to > r.from))
      throw Error("Overlapping intervals in " + h.id);
  }
  return [...holes.values()];
}
