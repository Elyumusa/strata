// MapLibre loads worker and shared modules by relative URL at runtime.
import { copyFileSync } from "node:fs";
for (const name of ["worker", "shared"]) {
  const file = "maplibre-gl-" + name + ".mjs";
  copyFileSync("node_modules/maplibre-gl/dist/" + file, "dist/assets/" + file);
}
