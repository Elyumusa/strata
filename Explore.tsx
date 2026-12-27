import { DrillLog } from "./DrillLog";
import { readHoles, Hole } from "./holes";
import { cluster, heatCells } from "./analysis";
import { useState, useMemo, useEffect } from "react";
import type { Row } from "./main";
import { parseGeology, contains, rockColors, Unit, XY } from "./geology";
import "./explore.css";
const elements: Record<string, string> = {
  copper: "Cu %",
  cobalt_ppm: "Co ppm",
  zinc_ppm: "Zn ppm",
  nickel_ppm: "Ni ppm",
};
function project([x, y]: XY): XY {
  return [
    x * 100,
    (-18000 / Math.PI) * Math.asinh(Math.tan((y * Math.PI) / 180)),
  ];
}
const [left, top] = project([26.71875, -11.86735]);
const fill = ["#65cebe", "#90d489", "#f6cf66", "#ff9655", "#eb516f"];
export function Explore({
  rows,
  select,
  demo,
  readonly,
}: {
  rows: Row[];
  select: (r: Row) => void;
  demo: boolean;
  readonly: boolean;
}) {
  const [element, E] = useState("copper"),
    [units, U] = useState<Unit[]>([]),
    [label, L] = useState(""),
    [rock, R] = useState(""),
    [error, Err] = useState(""),
    [picked, P] = useState<number>(),
    [show, S] = useState(true);
  useEffect(() => {
    if (!demo) return;
    let active = true;
    fetch("/synthetic.geojson")
      .then((r) => r.json())
      .then((d) => {
        if (active) {
          U(parseGeology(d));
          L("Synthetic lithology");
        }
      })
      .catch(() => {
        if (active) Err("Could not load synthetic units");
      });
    return () => {
      active = false;
    };
  }, [demo]);
  const [mode, M] = useState("Grades"),
    [km, K] = useState(12),
    [minimum, N] = useState(4);
  const [holes, H] = useState<Hole[]>([]),
    [holeId, Id] = useState(""),
    [origin, O] = useState(""),
    [holeError, HE] = useState("");
  const drilling = mode === "Drillholes";
  const hole = holes.find((h) => h.id === holeId) ?? holes[0];
  useEffect(() => {
    if (!demo) return;
    let active = true;
    fetch("/drillholes.csv")
      .then((r) => r.text())
      .then((t) => {
        if (active) {
          H(readHoles(t));
          O("Synthetic drillholes");
        }
      })
      .catch(() => {
        if (active) HE("Could not load drillholes");
      });
    return () => {
      active = false;
    };
  }, [demo]);
  const names = [...new Set(units.map((u) => u.name))];
  const samples = useMemo(
    () =>
      rows
        .filter(
          (r) =>
            (r.status === "Valid" || r.status === "Accepted") &&
            r.point &&
            r.measured[element] !== undefined,
        )
        .map((r) => ({
          r,
          point: r.point!,
          pos: project(r.point!),
          v: r.measured[element],
          below: r.censored.includes(element),
        })),
    [rows, element],
  );
  const data = useMemo(
    () =>
      rock
        ? samples.filter((p) =>
            units.some((u) => u.name === rock && contains(u, p.point)),
          )
        : samples,
    [samples, units, rock],
  );
  const belowCount = data.filter((p) => p.below).length;
  const ids = useMemo(
    () =>
      mode === "Clusters"
        ? cluster(
            data.map((p) => p.point),
            km,
            minimum,
          )
        : [],
    [mode, data, km, minimum],
  );
  const groups = new Set(ids.filter(Boolean)).size;
  const groupColor = (id: number) =>
    id ? "hsl(" + ((id * 137) % 360) + " 75% 65%)" : "#a0acb5";
  const [step, Step] = useState(15);
  const heat = mode === "Heatmap";
  const coords =
    drilling && holes.length
      ? holes.map((h) => project([h.x, h.y]))
      : samples.map((p) => p.pos);
  if (heat && coords.length) {
    const bounds = coords.map(([x, y]) => [
      Math.floor(x / step) * step,
      Math.floor(y / step) * step,
    ]);
    coords.push(
      ...bounds.map(([x, y]): XY => [x, y]),
      ...bounds.map(([x, y]): XY => [x + step, y + step]),
    );
  }
  if (coords.length === 1) {
    const [x, y] = coords[0];
    coords.push([x + 3, y + 3], [x - 3, y - 3]);
  }
  if (!coords.length) coords.push([left, top], [left + 281, top + 210]);
  const xs = coords.map((p) => p[0]),
    ys = coords.map((p) => p[1]);
  const x0 = Math.min(...xs),
    y0 = Math.min(...ys),
    w = Math.max(0.02, Math.max(...xs) - x0),
    h = Math.max(0.02, Math.max(...ys) - y0),
    scale = Math.max(w / 1.65, h),
    size = scale / 110;
  const cells = useMemo(
    () => (heat ? heatCells(data, step) : []),
    [heat, data, step],
  );
  const values = heat ? cells.map((c) => c.mean) : data.map((p) => p.v);
  const min = Math.min(...values),
    max = Math.max(...values);
  const color = (v: number) =>
    fill[Math.min(4, Math.floor((5 * (v - min)) / (max - min || 1)))];
  const current = data.find((p) => p.r.id === picked) ?? data[0];
  const activeCell =
    current &&
    cells.find(
      (c) =>
        current.pos[0] >= c.x &&
        current.pos[0] < c.x + step &&
        current.pos[1] >= c.y &&
        current.pos[1] < c.y + step,
    );
  const palette = [
    ...new Set([...names, ...holes.flatMap((h) => h.log.map((r) => r.rock))]),
  ];
  const rockColor = (n: string) =>
    rockColors[palette.indexOf(n) % rockColors.length];
  return (
    <div className="explore">
      <section className="tools">
        <select
          aria-label="Map mode"
          value={mode}
          onChange={(e) => M(e.target.value)}
        >
          {["Grades", "Clusters", "Heatmap", "Drillholes"].map((m) => (
            <option key={m}>{m}</option>
          ))}
        </select>
        {drilling ? (
          <>
            <b>{origin || "No drillholes loaded"}</b>
            {hole && (
              <select
                aria-label="Drillhole"
                value={hole.id}
                onChange={(e) => Id(e.target.value)}
              >
                {holes.map((h) => (
                  <option key={h.id}>{h.id}</option>
                ))}
              </select>
            )}
            <a download href="/drillholes.csv">
              Synthetic CSV
            </a>
            {!readonly && (
              <input
                type="file"
                aria-label="Load drillholes"
                accept=".csv"
                onChange={async (e) => {
                  const f = e.target.files?.[0];
                  if (!f) return;
                  try {
                    if (f.size > 1000000) throw Error("1 MB maximum");
                    H(readHoles(await f.text()));
                    O(f.name);
                    Id("");
                    HE("");
                  } catch (e) {
                    HE(String(e));
                  }
                }}
              />
            )}
            {holeError && <p role="alert">{holeError}</p>}
          </>
        ) : (
          <>
            <select
              aria-label="Element"
              value={element}
              onChange={(e) => E(e.target.value)}
            >
              {Object.keys(elements)
                .filter((k) => k in rows[0].values)
                .map((k) => (
                  <option value={k} key={k}>
                    {elements[k]}
                  </option>
                ))}
            </select>
            <span>
              {data.length} valid measurements
              {belowCount > 0 &&
                ` · ${belowCount} below detection, shown at half the limit`}
            </span>
          </>
        )}
        <div className="spacer" />
        {units.length > 0 && (
          <>
            <label>
              <input type="checkbox" checked={show} onChange={() => S(!show)} />{" "}
              {label}
            </label>
            {!drilling && (
              <select
                aria-label="Rock unit"
                value={rock}
                onChange={(e) => R(e.target.value)}
              >
                <option value="">All rocks</option>
                {names.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            )}
          </>
        )}
      </section>
      <div className="exploreLayout">
        <section>
          <div className="atlas">
            <svg
              aria-label="Exploration map"
              viewBox={[x0 - w * 0.09, y0 - h * 0.09, w * 1.18, h * 1.18].join(
                " ",
              )}
            >
              <image
                href="/relief.webp"
                x={left}
                y={top}
                width={281.25}
                height={project([0, -13.9234])[1] - top}
                preserveAspectRatio="none"
              />
              {show &&
                units.map((u, i) => (
                  <path
                    key={i}
                    d={u.rings
                      .map(
                        (r) =>
                          "M" +
                          r.map((p) => project(p).join(",")).join("L") +
                          "Z",
                      )
                      .join("")}
                    fillRule="evenodd"
                    fill={rockColor(u.name)}
                    fillOpacity={
                      !drilling && rock && rock !== u.name ? 0.04 : 0.31
                    }
                    stroke={rockColor(u.name)}
                    strokeWidth={size * 0.25}
                    onClick={() => {
                      if (!drilling) R(rock === u.name ? "" : u.name);
                    }}
                  >
                    <title>{u.name}</title>
                  </path>
                ))}
              {heat &&
                cells.map((c) => (
                  <rect
                    key={c.first}
                    x={c.x}
                    y={c.y}
                    width={step}
                    height={step}
                    fill={color(c.mean)}
                    fillOpacity=".82"
                    stroke={activeCell === c ? "white" : "#102530"}
                    strokeWidth={size * 0.23}
                    onClick={() => P(data[c.first].r.id)}
                  >
                    <title>
                      {c.count} samples · Mean {+c.mean.toFixed(4)}{" "}
                      {elements[element]}
                    </title>
                  </rect>
                ))}
              {drilling &&
                holes.map((h) => {
                  const [x, y] = project([h.x, h.y]);
                  return (
                    <g key={h.id} className="collar" onClick={() => Id(h.id)}>
                      <circle
                        cx={x}
                        cy={y}
                        r={size * 2}
                        fill={h === hole ? "#ffa465" : "#1b3535"}
                        stroke="white"
                        strokeWidth={size * 0.4}
                      />
                      <text
                        x={x}
                        y={y - size * 3}
                        fontSize={size * 3.2}
                        textAnchor="middle"
                        stroke="#141b1e"
                        paintOrder="stroke"
                        strokeWidth={size * 0.6}
                      >
                        {h.id}
                      </text>
                    </g>
                  );
                })}
              {!heat &&
                !drilling &&
                data.map((p, i) => (
                  <circle
                    key={p.r.id}
                    cx={p.pos[0]}
                    cy={p.pos[1]}
                    r={size * (current === p ? 1.63 : 1)}
                    stroke={current === p ? "white" : "#142124"}
                    strokeWidth={size * 0.3}
                    fill={mode === "Clusters" ? groupColor(ids[i]) : color(p.v)}
                    onClick={() => P(p.r.id)}
                  >
                    <title>
                      {p.r.values.sample_id} · {p.below ? "<" + p.v * 2 : p.v}{" "}
                      {elements[element]}
                    </title>
                  </circle>
                ))}
            </svg>
          </div>
          {drilling ? (
            <article>
              {holes.length} collars · Select a collar to inspect its log.
              Drillhole intervals are independent of surface assays.
            </article>
          ) : mode === "Clusters" ? (
            <article className="scale">
              <b>{groups} clusters</b> · {ids.filter((i) => i === 0).length}{" "}
              noise points (gray)
              <label>
                Radius{" "}
                <select
                  aria-label="Cluster radius"
                  value={km}
                  onChange={(e) => K(+e.target.value)}
                >
                  {[1, 2, 5, 8, 12, 20, 30].map((n) => (
                    <option value={n} key={n}>
                      {n} km
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Min points{" "}
                <select
                  aria-label="Minimum points"
                  value={minimum}
                  onChange={(e) => N(+e.target.value)}
                >
                  {[3, 4, 5, 8, 10].map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
              <small>
                DBSCAN groups nearby measurements by location. Grade does not
                affect membership.
              </small>
            </article>
          ) : (
            <article className="scale">
              {heat && (
                <>
                  <label>
                    Grid{" "}
                    <select
                      aria-label="Grid size"
                      value={step}
                      onChange={(e) => Step(+e.target.value)}
                    >
                      {[2, 5, 10, 15, 25].map((n) => (
                        <option key={n} value={n}>
                          {n} units
                        </option>
                      ))}
                    </select>
                  </label>
                  <b>{cells.length} occupied cells</b> · Mean grade · 1 unit ≈
                  1.08 km in the Copperbelt
                </>
              )}
              {data.length ? (
                <>
                  {+min.toPrecision(5)}
                  <div
                    style={{
                      background:
                        "linear-gradient(90deg," + fill.join(",") + ")",
                    }}
                  />
                  {+max.toPrecision(5)} {elements[element]}
                </>
              ) : (
                "No valid measurements for this selection."
              )}
            </article>
          )}
        </section>
        <section className="side">
          <h3>{drilling ? "Drillhole log" : "Sample inspector"}</h3>
          {drilling && hole && (
            <DrillLog
              key={origin + JSON.stringify(hole)}
              hole={hole}
              color={rockColor}
            />
          )}
          {!drilling && current && (
            <article>
              <select
                aria-label="Active sample"
                value={current.r.id}
                onChange={(e) => P(+e.target.value)}
              >
                {data.map((p) => (
                  <option key={p.r.id} value={p.r.id}>
                    {p.r.values.sample_id}
                  </option>
                ))}
              </select>
              {mode === "Clusters" && (
                <p className="membership">
                  {ids[data.indexOf(current)]
                    ? "Cluster " + ids[data.indexOf(current)]
                    : "Noise point"}{" "}
                  ·{" "}
                  {ids.filter((id) => id === ids[data.indexOf(current)]).length}{" "}
                  samples
                </p>
              )}
              {activeCell && (
                <p className="cellInfo">
                  Cell mean · {+activeCell.mean.toFixed(4)} {elements[element]}
                  <br />
                  {activeCell.count} measured samples
                </p>
              )}
              <p>
                {current.point[1]}°, {current.point[0]}°
              </p>
              {Object.entries(elements)
                .filter(([k]) => k in current.r.values)
                .map(([k, name]) => (
                  <div className="measure" key={k}>
                    <span>{k === "copper" ? "Cu" : name}</span>
                    <b>
                      {current.r.values[k].trim() || "—"}{" "}
                      {k === "copper" && current.r.values.unit}
                    </b>
                  </div>
                ))}
              <button onClick={() => select(current.r)}>Inspect record</button>
            </article>
          )}
          <h3>Rock units</h3>
          <article>
            {label || "No geology loaded"}
            {names.map((n) => (
              <button
                disabled={drilling}
                className="rock"
                key={n}
                aria-pressed={rock === n}
                onClick={() => R(rock === n ? "" : n)}
              >
                <i style={{ background: rockColor(n) }} />
                {n}
              </button>
            ))}
            {!readonly && (
              <>
                <p>Load GeoJSON · session only</p>
                <input
                  type="file"
                  aria-label="Load lithology"
                  accept=".geojson,.json"
                  onChange={async (e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    try {
                      if (f.size > 1000000) throw Error("1 MB maximum");
                      U(parseGeology(JSON.parse(await f.text())));
                      L(f.name);
                      R("");
                      S(true);
                      Err("");
                    } catch (e) {
                      Err(String(e));
                    }
                  }}
                />
              </>
            )}
            {error && <p role="alert">{error}</p>}
          </article>
        </section>
      </div>
    </div>
  );
}
