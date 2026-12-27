export type XY = [number, number];
export type Unit = { name: string; rings: XY[][] };
export function parseGeology(data: any): Unit[] {
  if (
    data?.type !== "FeatureCollection" ||
    !Array.isArray(data.features) ||
    !data.features.length
  )
    throw Error("Expected a GeoJSON FeatureCollection.");
  return data.features.flatMap((f: any) => {
    const name = f.properties?.lithology;
    const g = f.geometry;
    if (
      typeof name !== "string" ||
      !name.trim() ||
      name.length > 60 ||
      !["Polygon", "MultiPolygon"].includes(g?.type) ||
      !g.coordinates?.length
    )
      throw Error("Use polygons with a lithology property.");
    return (g.type === "Polygon" ? [g.coordinates] : g.coordinates).map(
      (rings: XY[][]) => {
        if (
          !Array.isArray(rings) ||
          !rings.length ||
          !rings.every(
            (r) =>
              Array.isArray(r) &&
              r.length >= 4 &&
              r.every(
                (p) =>
                  Array.isArray(p) &&
                  p.length >= 2 &&
                  Number.isFinite(p[0]) &&
                  Number.isFinite(p[1]) &&
                  Math.abs(p[0]) <= 180 &&
                  Math.abs(p[1]) <= 85,
              ) &&
              r[0][0] === r.at(-1)![0] &&
              r[0][1] === r.at(-1)![1],
          )
        )
          throw Error("Use closed rings with WGS84 longitude and latitude.");
        return { name: name.trim(), rings };
      },
    );
  });
}
export function contains(u: Unit, [x, y]: XY) {
  let inside = false;
  for (const r of u.rings)
    for (let i = 1; i < r.length; i++) {
      const [a, b] = r[i - 1],
        [c, d] = r[i];
      if (b > y !== d > y && x < ((c - a) * (y - b)) / (d - b) + a)
        inside = !inside;
    }
  return inside;
}
export const rockColors = [
  "#e4b567",
  "#80c4bd",
  "#b09bde",
  "#d88479",
  "#95bf7c",
  "#819ec4",
];
