import { cluster } from "./analysis.ts";
import { parseGeology, contains } from "./geology.ts";
import assert from "node:assert/strict";
const pts = [
  [28, -13],
  [28.01, -13],
  [28.02, -13],
  [29, -13],
  [29.01, -13],
  [29.02, -13],
  [30, -13],
];
assert.deepEqual(cluster(pts, 1.2, 3), [1, 1, 1, 2, 2, 2, 0]);
assert.deepEqual(cluster([], 1, 3), []);
assert.deepEqual(
  cluster(pts, 0.1, 3),
  pts.map(() => 0),
);
const square = (a, b) => [
  [a, a],
  [b, a],
  [b, b],
  [a, b],
  [a, a],
];
const u = { name: "test", rings: [square(0, 4), square(1, 3)] };
assert(contains(u, [0.5, 0.5]));
assert(!contains(u, [2, 2]));
assert.throws(() => parseGeology({ type: "FeatureCollection", features: [] }));
import { heatCells } from "./analysis.ts";
const cells = heatCells(
  [
    { pos: [1, 1], v: 0 },
    { pos: [2, 2], v: 6 },
    { pos: [5, 2], v: 2 },
  ],
  5,
);
assert.deepEqual(
  cells.map((c) => [c.mean, c.count]),
  [
    [3, 2],
    [2, 1],
  ],
);
import { readHoles } from "./holes.ts";
const csv = "hole_id,latitude,longitude,from_m,to_m,lithology,copper_pct\n";
const row = "A,-13,28,10,20,Shale,\n";
assert.throws(() => readHoles(csv + row + row));
assert.throws(() => readHoles(csv + row + "A,-14,28,20,30,Rock,3"));
assert.throws(() => readHoles(csv + "A,-13,28,10,5,Rock,3"));
assert.equal(readHoles(csv + row)[0].log[0].grade, null);
console.log("Clustering, geometry, grid and drillhole checks passed");
