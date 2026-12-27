import csv from "./usgs.csv?raw";
export const deposits = csv
  .trim()
  .split("\n")
  .slice(1)
  .map((line) => {
    const [id, name, y, x, grade] = line.split(",");
    return { id, name, y: +y, x: +x, grade: +grade };
  });
export const source =
  "https://pubs.usgs.gov/sir/2010/5090/j/sir2010-5090j_text.pdf#page=122";
export type Site = (typeof deposits)[number];
const rad = Math.PI / 180;
export function distance(point: [number, number] | null, d: Site) {
  if (!point) return Infinity;
  const [x, y] = point;
  const h =
    Math.sin(((y - d.y) * rad) / 2) ** 2 +
    Math.cos(y * rad) *
      Math.cos(d.y * rad) *
      Math.sin(((x - d.x) * rad) / 2) ** 2;
  return 12742.0176 * Math.asin(Math.sqrt(Math.min(1, h)));
}
export function ring(d: Site, km: number) {
  const t = km / 6371.0088,
    lat = d.y * rad;
  return Array.from({ length: 129 }, (_, i) => {
    const b = ((i % 128) * Math.PI) / 64;
    const y = Math.asin(
      Math.sin(lat) * Math.cos(t) + Math.cos(lat) * Math.sin(t) * Math.cos(b),
    );
    return [
      d.x +
        Math.atan2(
          Math.sin(b) * Math.sin(t) * Math.cos(lat),
          Math.cos(t) - Math.sin(lat) * Math.sin(y),
        ) /
          rad,
      y / rad,
    ];
  });
}
