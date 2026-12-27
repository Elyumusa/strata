import type { XY } from "./geology";
// DBSCAN on a sphere. Chord distances preserve the order of great-circle distances.
export function cluster(points: XY[], km: number, minPoints: number) {
  const rad = Math.PI / 180,
    r = 6371.0088,
    eps = 2 * r * Math.sin(km / (2 * r));
  const xyz = points.map(([x, y]) => [
    r * Math.cos(y * rad) * Math.cos(x * rad),
    r * Math.cos(y * rad) * Math.sin(x * rad),
    r * Math.sin(y * rad),
  ]);
  const cells = new Map<string, number[]>();
  // Within the validated latitude range, 1 degree longitude exceeds 100 km.
  const cell = ([x, y]: XY) => [
    Math.floor((x * 100) / km),
    Math.floor((y * 100) / km),
  ];
  points.forEach((p, i) => {
    const k = cell(p).join();
    if (!cells.has(k)) cells.set(k, []);
    cells.get(k)!.push(i);
  });
  function neighbors(i: number) {
    const [a, b] = cell(points[i]),
      [x, y, z] = xyz[i],
      out: number[] = [];
    for (let dx = -1; dx <= 1; dx++)
      for (let dy = -1; dy <= 1; dy++) {
        for (const j of cells.get([a + dx, b + dy].join()) ?? []) {
          const q = xyz[j];
          if ((x - q[0]) ** 2 + (y - q[1]) ** 2 + (z - q[2]) ** 2 <= eps ** 2)
            out.push(j);
        }
      }
    return out;
  }
  const ids = points.map(() => -1);
  let group = 0;
  for (let i = 0; i < points.length; i++) {
    if (ids[i] !== -1) continue;
    const near = neighbors(i);
    if (near.length < minPoints) {
      ids[i] = 0;
      continue;
    }
    ids[i] = ++group;
    const queue: number[] = [];
    function assign(j: number) {
      if (ids[j] === -1) queue.push(j);
      if (ids[j] <= 0) ids[j] = group;
    }
    near.forEach(assign);
    for (let k = 0; k < queue.length; k++) {
      const list = neighbors(queue[k]);
      if (list.length >= minPoints) list.forEach(assign);
    }
  }
  return ids;
}

export function heatCells(data: { pos: XY; v: number }[], step: number) {
  const cells = new Map<
    string,
    { x: number; y: number; count: number; mean: number; first: number }
  >();
  data.forEach(({ pos: [x, y], v }, first) => {
    const a = Math.floor(x / step) * step,
      b = Math.floor(y / step) * step,
      key = [a, b].join();
    const cell = cells.get(key) ?? { x: a, y: b, count: 0, mean: 0, first };
    cell.mean += (v - cell.mean) / ++cell.count;
    cells.set(key, cell);
  });
  return Array.from(cells.values());
}
