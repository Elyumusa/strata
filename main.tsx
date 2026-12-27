import { Explore } from "./Explore";
import { useState as state, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  Map as GeoMap,
  Marker,
  NavigationControl,
  LngLatBounds,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import {
  Layers,
  LayoutDashboard,
  Table2,
  History,
  Upload,
  Download,
  ChevronDown,
  ChevronRight,
  Scan,
  Search,
  X,
  MapPin,
  ArrowRight,
  FileSpreadsheet,
  Activity,
  TriangleAlert,
  Box,
  CheckCircle2,
} from "lucide-react";
import "./style.css";
import { MatchColumns, Mapping, Preview } from "./MatchColumns";
import { deposits, source, distance, ring, Site } from "./deposits";
type Values = Record<string, string>;
export type Row = {
  id: number;
  values: Values;
  issues: string[];
  anomaly?: string;
  suggest: Values;
  // Copper in %, other elements in ppm. Half the limit when below detection.
  measured: Record<string, number>;
  censored: string[];
  status: string;
  point: [number, number] | null;
};
type Data = {
  stats: {
    n: number;
    median: number | null;
    median_below: number | null;
    censored: number;
    low: number | null;
    high: number | null;
    count: number;
  };
  name: string;
  revision: number;
  created: string;
  rows: Row[];
  history: {
    at: string;
    // Null for the import event, which has a mapping instead of values.
    id: number | null;
    mapping?: Values;
    unit?: string | null;
    kept?: string[];
    before: Values;
    after: Values;
    reason: string;
    accepted?: string[];
  }[];
};
const requiredFields = ["sample_id", "latitude", "longitude", "copper", "unit"];
const colors: Values = {
  Valid: "#58d5ad",
  Accepted: "#86b9ff",
  Review: "#f5bb56",
  Error: "#ff716b",
};
const statuses = Object.keys(colors);
const unresolved = (r: Row) => r.status === "Review" || r.status === "Error";
function dot(s: string) {
  return <i style={{ background: colors[s] }} />;
}
const webgl = !!document.createElement("canvas").getContext("webgl2");
function merc(y: number) {
  return (
    (-180 / Math.PI) *
    Math.asinh(Math.tan((Math.min(85, Math.max(-85, y)) * Math.PI) / 180))
  );
}
function Terrain({
  rows,
  select,
  focus,
  radius,
}: {
  focus: Site;
  radius: number;
  rows: Row[];
  select: (r: Row) => void;
}) {
  const el = useRef<HTMLDivElement>(null),
    reset = useRef(() => {});
  const [show, S] = state(false),
    [site, B] = state(deposits[0]);
  const points = rows.filter((r) => r.point);
  useEffect(() => {
    if (!webgl) return;
    const map = new GeoMap({
      container: el.current!,
      attributionControl: false,
      style: {
        version: 8,
        sources: {
          terrain: {
            type: "image",
            url: "/relief.webp",
            coordinates: [
              [26.71875, -11.86735],
              [29.53125, -11.86735],
              [29.53125, -13.9234],
              [26.71875, -13.9234],
            ],
          },
        },
        layers: [
          {
            id: "bg",
            type: "background",
            paint: { "background-color": "#202c30" },
          },
          { id: "terrain", type: "raster", source: "terrain" },
        ],
      },
    });
    map.addControl(new NavigationControl({ showCompass: false }));
    const bounds = new LngLatBounds();
    for (const r of points) bounds.extend(r.point!);
    reset.current = () => {
      if (points.length)
        map.fitBounds(bounds, { padding: 52, maxZoom: 12, duration: 0 });
      else map.jumpTo({ center: [28.2, -12.8], zoom: 8 });
    };
    reset.current();
    if (radius) {
      const circle = ring(focus, radius);
      const area = new LngLatBounds();
      circle.forEach(([x, y]) => area.extend([x, y]));
      map.fitBounds(area, { padding: 35, duration: 0 });
      map.on("load", () => {
        map.addSource("area", {
          type: "geojson",
          data: {
            type: "Feature",
            properties: {},
            geometry: { type: "LineString", coordinates: circle },
          },
        });
        map.addLayer({
          id: "ring",
          source: "area",
          type: "line",
          paint: {
            "line-color": "#91d6ff",
            "line-width": 2,
            "line-dasharray": [3, 2],
          },
        });
      });
      if (!show)
        new Marker({ color: "#86d1ff", scale: 0.65 })
          .setLngLat([focus.x, focus.y])
          .addTo(map);
    }
    if (show) {
      const area = new LngLatBounds();
      for (const d of deposits) {
        area.extend([d.x, d.y]);
        const marker = document.createElement("button");
        marker.className = "deposit";
        marker.title = d.name;
        marker.onclick = () => B(d);
        new Marker({ element: marker }).setLngLat([d.x, d.y]).addTo(map);
      }
      if (!radius) map.fitBounds(area, { padding: 48, duration: 0 });
    }
    for (const [name, x, y] of [
      ["Chingola", 27.86, -12.53],
      ["Kitwe", 28.21, -12.82],
      ["Ndola", 28.64, -12.97],
      ["Mufulira", 28.24, -12.55],
      ["Luanshya", 28.42, -13.14],
      ["Chililabombwe", 27.82, -12.37],
    ] as const) {
      const label = document.createElement("span");
      label.className = "town";
      label.innerText = name;
      new Marker({ element: label }).setLngLat([x, y]).addTo(map);
    }
    map.on("load", () => {
      map.addSource("samples", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: points
            .sort(
              (a, b) => statuses.indexOf(a.status) - statuses.indexOf(b.status),
            )
            .map((r) => ({
              type: "Feature",
              properties: { idx: r.id, color: colors[r.status] },
              geometry: { type: "Point", coordinates: r.point! },
            })),
        },
      });
      map.addLayer({
        id: "points",
        source: "samples",
        type: "circle",
        paint: {
          "circle-radius": 5,
          "circle-color": ["get", "color"],
          "circle-stroke-color": "#122121",
          "circle-stroke-width": 1.3,
        },
      });
      map.once("idle", () => {
        el.current?.setAttribute(
          "data-rendered",
          String(map.queryRenderedFeatures({ layers: ["points"] }).length),
        );
      });
      map.on("click", "points", (e) =>
        select(rows.find((r) => r.id === e.features![0].properties.idx)!),
      );
      map.on(
        "mouseenter",
        "points",
        () => (map.getCanvas().style.cursor = "pointer"),
      );
      map.on("mouseleave", "points", () => (map.getCanvas().style.cursor = ""));
    });
    return () => {
      map.remove();
    };
  }, [rows.map((r) => r.id).join(","), show, focus, radius]);
  const extent = radius ? ring(focus, radius) : points.map((r) => r.point!);
  if (show && !radius) extent.push(...deposits.map((d) => [d.x, d.y]));
  if (!extent.length) extent.push([27, -12], [29, -13]);
  const xs = extent.map((p) => p[0]),
    ys = extent.map((p) => merc(p[1]));
  const w = Math.max(0.025, Math.max(...xs) - Math.min(...xs)),
    h = Math.max(0.025, Math.max(...ys) - Math.min(...ys));
  const size = Math.max(w / 1.8, h) / 70;
  return (
    <section>
      <h3>
        <MapPin />
        Sample map
        <button aria-pressed={show} className="toggle" onClick={() => S(!show)}>
          ◆ USGS · {deposits.length}
        </button>
        <small>
          {points.length} of {rows.length} mapped
        </small>
        <button
          hidden={!webgl}
          style={{ display: webgl ? "flex" : "none" }}
          title="Fit samples"
          onClick={() => reset.current()}
        >
          <Scan />
        </button>
      </h3>
      <div className="terrain">
        {webgl ? (
          <div ref={el} style={{ height: "100%" }} />
        ) : (
          <svg
            aria-label="2D sample map"
            style={{
              position: "absolute",
              width: "100%",
              height: "100%",
              background: "#202c30",
            }}
            viewBox={[
              Math.min(...xs) - w * 0.12,
              Math.min(...ys) - h * 0.12,
              w * 1.24,
              h * 1.24,
            ].join(" ")}
          >
            <image
              href="/relief.webp"
              x={26.71875}
              y={merc(-11.86735)}
              width={2.8125}
              height={merc(-13.9234) - merc(-11.86735)}
              preserveAspectRatio="none"
            />
            {radius > 0 && (
              <polyline
                points={ring(focus, radius)
                  .map(([x, y]) => [x, merc(y)].join(","))
                  .join(" ")}
                stroke="#91d6ff"
                strokeWidth={size * 0.4}
                fill="none"
              />
            )}
            {points.map((r) => (
              <circle
                key={r.id}
                cx={r.point![0]}
                cy={merc(r.point![1])}
                r={size}
                fill={colors[r.status]}
                stroke="#122121"
                strokeWidth={size * 0.25}
                onClick={() => select(r)}
                style={{ cursor: "pointer" }}
              >
                <title>{r.values.sample_id}</title>
              </circle>
            ))}
            {(show ? deposits : radius ? [focus] : []).map((d) => (
              <rect
                key={d.id}
                transform={
                  "translate(" + d.x + " " + merc(d.y) + ") rotate(45)"
                }
                x={-size}
                y={-size}
                width={size * 2}
                height={size * 2}
                fill="#90cdff"
                style={{ cursor: "pointer" }}
                onClick={() => {
                  B(d);
                  S(true);
                }}
              >
                <title>{d.name}</title>
              </rect>
            ))}
          </svg>
        )}
        <div className="legend">
          {statuses.map((s) => (
            <span key={s}>
              {dot(s)}
              {s}
            </span>
          ))}
        </div>
        {show && (
          <div className="site">
            <select
              aria-label="USGS deposit"
              value={site.id}
              onChange={(e) =>
                B(deposits.find((d) => d.id === e.target.value)!)
              }
            >
              {deposits.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <p>
              Deposit #{site.id} · {site.grade}% Cu pre-mining
            </p>
            <p>
              {site.y}°, {site.x}° · Reference only
            </p>
            <a href={source} target="_blank" rel="noreferrer">
              USGS · Table A1 ↗
            </a>
          </div>
        )}
        <span className="credit">Copperbelt relief · Mapzen / SRTM</span>
      </div>
    </section>
  );
}
const demoOnly = import.meta.env.VITE_DEMO === "1";
async function api(path: string, options?: RequestInit, root = "/api/surveys") {
  if (demoOnly) {
    if (options) throw Error("Read-only demo");
    return path
      ? fetch("/survey.json").then((r) => r.json())
      : [{ id: "demo", name: "Copperbelt survey" }];
  }
  const res = await fetch(root + path, options);
  const body = await res.json();
  if (!res.ok)
    throw Error(
      typeof body.detail === "string" ? body.detail : "Check the input fields.",
    );
  return body;
}
function App() {
  const [list, setList] = state<{ id: string; name: string }[]>([]),
    [key, K] = state("demo"),
    [data, D] = state<Data>(),
    [tab, T] = state(0),
    [filter, F] = state("All"),
    [focus, Focus] = state(deposits.find((d) => d.id === "92")!),
    [radius, Radius] = state(0),
    [query, Q] = state(""),
    [modal, M] = state(""),
    [chosen, C] = state<Row>(),
    [draft, V] = state<Values>({}),
    [reason, R] = state(""),
    [error, E] = state(""),
    [page, P] = state(0);
  const [matching, Matching] = state<{ file: File; preview: Preview }>();
  const request = useRef(0);
  function close() {
    M("");
    E("");
  }
  function go(t: number, f = "All") {
    T(t);
    Radius(0);
    F(f);
    Q("");
    P(0);
    window.scrollTo(0, 0);
  }
  async function load(k: string) {
    const n = ++request.current;
    try {
      const [items, d] = await Promise.all([api(""), api("/" + k)]);
      if (request.current === n) {
        K(k);
        setList(items);
        D(d);
        go(0);
        close();
      }
    } catch (e) {
      E(String(e));
    }
  }
  useEffect(() => {
    load("demo");
  }, []);
  if (!data) return <main>{error || "Opening Strata…"}</main>;
  const { rows, history } = data;
  const extra = ["cobalt_ppm", "zinc_ppm", "nickel_ppm"].filter(
    (k) => k in rows[0].values,
  );
  const located = "latitude" in rows[0].values;
  const fields = [...requiredFields, ...extra].filter(
    (f) => f in rows[0].values,
  );
  const kept = Object.keys(rows[0].values).filter((k) => !fields.includes(k));
  const counts = statuses.map((s) => rows.filter((r) => r.status === s).length);
  const flagged = rows
    .filter(unresolved)
    .sort((a, b) => a.status.localeCompare(b.status));
  const filtered = rows.filter(
    (r) =>
      (!radius || distance(r.point, focus) <= radius) &&
      (filter === "All" ||
        filter === r.status ||
        (filter === "Outliers" && r.anomaly) ||
        (filter === "Flagged" && unresolved(r))) &&
      [r.values.sample_id, ...r.issues]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  if (radius)
    filtered.sort(
      (a, b) => distance(a.point, focus) - distance(b.point, focus),
    );
  function edit(r: Row) {
    C(r);
    V({ ...r.values });
    R("");
    M(demoOnly ? "Inspect sample" : "Edit sample");
  }
  async function send(file: File, mapping?: Mapping) {
    const body = new FormData();
    body.append("file", file);
    if (mapping) body.append("mapping", JSON.stringify(mapping));
    await load(await api("", { method: "POST", body }));
  }
  async function choose(file: File) {
    E("");
    try {
      const body = new FormData();
      body.append("file", file);
      const preview = await api("", { method: "POST", body }, "/api/columns");
      if (preview.ready) return await send(file);
      Matching({ file, preview });
      M("Match columns");
    } catch (e) {
      E(String(e));
    }
  }
  async function save(accept = false) {
    try {
      D(
        await api("/" + key + "/" + chosen!.id + (accept ? "/accept" : ""), {
          method: accept ? "POST" : "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            revision: data!.revision,
            reason,
            ...(accept ? {} : { values: draft }),
          }),
        }),
      );
      close();
      P(0);
    } catch (e) {
      E(String(e));
    }
  }
  const changed = !!chosen && fields.some((f) => draft[f] !== chosen.values[f]);
  const table = (
    <section className="table">
      <h3>
        Samples <small>{filtered.length}</small>
        <div className="spacer" />
        <label className="search">
          <Search />
          <input
            placeholder="Search ID or issue"
            value={query}
            onChange={(e) => {
              Q(e.target.value);
              P(0);
            }}
          />
        </label>
        <select
          aria-label="Filter status"
          value={filter}
          onChange={(e) => {
            F(e.target.value);
            P(0);
          }}
        >
          {["All", "Flagged", ...statuses, "Outliers"].map((s) => (
            <option value={s} key={s}>
              {s === "All" ? "All statuses" : s}
            </option>
          ))}
        </select>
      </h3>
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead>
            <tr>
              {[
                "Sample ID",
                ...(located ? ["Latitude", "Longitude"] : []),
                ...(radius ? ["Distance"] : []),
                "Copper",
                ...extra.map((k) => k.replace("_", " ")),
                "Status",
                "Finding",
                "",
              ].map((s) => (
                <th key={s}>{s}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.slice(page * 10, page * 10 + 10).map((r) => (
              <tr key={r.id} onClick={() => edit(r)}>
                <td>{r.values.sample_id || "—"}</td>
                {located && <td>{r.values.latitude}</td>}
                {located && <td>{r.values.longitude}</td>}
                {!!radius && <td>{distance(r.point, focus).toFixed(2)} km</td>}
                <td>
                  {r.values.copper
                    ? r.values.copper + " " + r.values.unit
                    : "—"}
                </td>
                {extra.map((k) => (
                  <td key={k}>{r.values[k] || "—"}</td>
                ))}
                <td style={{ color: colors[r.status] }}>
                  {dot(r.status)}
                  {r.status}
                </td>
                <td>
                  {[...r.issues, r.anomaly].filter(Boolean).join(" · ") || "—"}
                </td>
                <td>
                  <button aria-label={"Inspect record " + (r.id + 1)}>
                    <ChevronRight />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <footer>
        {filtered.length
          ? page * 10 +
            1 +
            "–" +
            Math.min(filtered.length, page * 10 + 10) +
            " of " +
            filtered.length
          : "No samples match"}
        <div className="spacer" />
        <button disabled={!page} onClick={() => P(page - 1)}>
          Previous
        </button>
        <button
          disabled={(page + 1) * 10 >= filtered.length}
          onClick={() => P(page + 1)}
        >
          Next
        </button>
      </footer>
    </section>
  );
  return (
    <>
      <header>
        <nav>
          <strong>
            <Layers />
            Strata
          </strong>
          {[LayoutDashboard, Table2, History, MapPin].map((Icon, i) => (
            <button
              key={i}
              className={tab === i ? "on" : ""}
              onClick={() => go(i)}
            >
              <Icon />
              {["Overview", "Samples", "History", "Explore"][i]}
            </button>
          ))}
          <div className="spacer" />
          <button onClick={() => M("Export CSV")}>
            <Download />
            Export
          </button>
          {demoOnly ? (
            <em>Read-only demo</em>
          ) : (
            <button className="primary" onClick={() => M("Import CSV")}>
              <Upload />
              Import CSV
            </button>
          )}
        </nav>
      </header>
      <main>
        {!modal && error && <p>{error}</p>}
        <div className="title">
          <div>
            <b className="eyebrow">STRATA v0.3 · SURVEY WORKSPACE</b>
            <h1>
              <button onClick={() => M("Select dataset")}>
                {data.name}
                <ChevronDown />
              </button>
              {key === "demo" && <em>Synthetic data</em>}
            </h1>
          </div>
        </div>
        {tab < 2 && (
          <section className="geo">
            <MapPin /> Within
            <select
              aria-label="Radius"
              value={radius}
              onChange={(e) => {
                Radius(+e.target.value);
                P(0);
              }}
            >
              {[0, 5, 10, 25, 50, 100].map((k) => (
                <option key={k} value={k}>
                  {k ? k + " km" : "All distances"}
                </option>
              ))}
            </select>{" "}
            of
            <select
              aria-label="Reference location"
              value={focus.id}
              onChange={(e) => {
                Focus(deposits.find((d) => d.id === e.target.value)!);
                if (!radius) Radius(25);
                P(0);
              }}
            >
              {deposits.map((d) => (
                <option value={d.id} key={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <b>
              {filtered.length} / {rows.length} samples
            </b>
            <button onClick={() => go(tab)}>Clear filters</button>
          </section>
        )}
        {!tab && (
          <div className="grid">
            <Terrain
              key={key + ":" + data.revision}
              focus={focus}
              radius={radius}
              rows={filtered}
              select={edit}
            />
            <section>
              <h3>
                <Activity />
                Survey quality
              </h3>
              <div className="quality">
                <div>
                  <strong>
                    {+((100 * counts[0]) / rows.length).toFixed(1)}%
                  </strong>{" "}
                  valid samples
                </div>
                <div className="bar">
                  {counts.map((n, i) => (
                    <div
                      key={i}
                      style={{ flex: n, background: colors[statuses[i]] }}
                    />
                  ))}
                </div>
                <div className="counts">
                  {counts.map((n, i) => (
                    <button key={i} onClick={() => go(1, statuses[i])}>
                      {dot(statuses[i])}
                      {statuses[i]} <b>{n}</b>
                    </button>
                  ))}
                </div>
              </div>
              <h3>
                Review queue <small>{flagged.length}</small>
                <div className="spacer" />
                <button className="text" onClick={() => go(1, "Flagged")}>
                  View all <ArrowRight />
                </button>
              </h3>
              {flagged.slice(0, 3).map((r) => (
                <button key={r.id} className="issue" onClick={() => edit(r)}>
                  <TriangleAlert style={{ color: colors[r.status] }} />
                  <b>{r.values.sample_id || "No ID"}</b>
                  <span>{r.issues[0]}</span>
                  <ChevronRight />
                </button>
              ))}
              {!flagged.length && (
                <footer>
                  <CheckCircle2 />
                  No samples need review
                </footer>
              )}
            </section>
          </div>
        )}
        {tab < 2 && (
          <section className="summary">
            <article>
              <button onClick={() => go(1, "Outliers")}>
                {data.stats.count}{" "}
                {data.stats.count === 1 ? "outlier" : "outliers"}
              </button>{" "}
              <b>
                Survey median Cu{" "}
                {data.stats.median_below !== null
                  ? "<" + +data.stats.median_below.toPrecision(4)
                  : (data.stats.median?.toFixed(3) ?? "—")}
                %
              </b>{" "}
              · {data.stats.n} grades ·{" "}
              {data.stats.censored > 0 &&
                data.stats.censored + " below detection · "}
              {data.stats.low === null ? (
                "Need 8 valid grades for screening"
              ) : (
                <>
                  1.5 × IQR limits {data.stats.low.toFixed(3)} to{" "}
                  {data.stats.high?.toFixed(3)}% Cu
                </>
              )}{" "}
              · Advisory only
            </article>
          </section>
        )}
        {tab === 3 ? (
          <Explore
            key={key}
            rows={rows}
            select={edit}
            demo={key === "demo"}
            readonly={demoOnly}
          />
        ) : tab !== 2 ? (
          table
        ) : (
          <section>
            <h3>
              <History />
              Change history
            </h3>
            {history.map((h, i) =>
              h.mapping ? (
                <article key={i}>
                  <b>Columns matched at import</b>
                  <p>
                    {Object.entries(h.mapping)
                      .map(([k, v]) => v + " → " + k.replace("_", " "))
                      .join(" · ")}
                    {h.unit && " · All copper values in " + h.unit}
                  </p>
                  {!!h.kept?.length && (
                    <p>Kept unchecked · {h.kept.join(" · ")}</p>
                  )}
                  {new Date(h.at).toLocaleString()}
                </article>
              ) : (
                <article key={i}>
                  <b>
                    {h.after.sample_id} · Record {h.id! + 1}
                  </b>{" "}
                  — {h.reason}
                  {h.accepted && (
                    <p>Accepted as recorded · {h.accepted.join(" · ")}</p>
                  )}
                  <p>
                    {fields
                      .filter((f) => h.before[f] !== h.after[f])
                      .map(
                        (f) =>
                          f + " " + (h.before[f] || "—") + " → " + h.after[f],
                      )
                      .join(" · ")}
                  </p>
                  {new Date(h.at).toLocaleString()}
                </article>
              ),
            )}
            <article>
              Imported {rows.length} samples ·{" "}
              {new Date(data.created).toLocaleString()}
            </article>
          </section>
        )}
      </main>
      {modal && (
        <div
          className="overlay"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) close();
          }}
        >
          <section role="dialog" aria-label={modal}>
            <h3>
              {modal}
              <div className="spacer" />
              <button aria-label="Close" onClick={close}>
                <X />
              </button>
            </h3>
            <article>
              {modal === "Select dataset" &&
                list.map((l) => (
                  <button
                    className="option"
                    key={l.id}
                    onClick={() => load(l.id)}
                  >
                    <FileSpreadsheet />
                    {l.name} {l.id === "demo" ? "(synthetic)" : ""}
                  </button>
                ))}
              {modal === "Import CSV" && (
                <>
                  <p>
                    UTF-8 CSV · Up to 5,000 samples and 2 MB. Use decimal
                    degrees and % or ppm.
                  </p>
                  <p>
                    Files with these headers import at once ·{" "}
                    {requiredFields.join(", ")}. For other headers, you match
                    the columns first.
                  </p>
                  <p>
                    Optional columns · cobalt_ppm, zinc_ppm, nickel_ppm. Leave
                    unmeasured values blank. Write results below detection as
                    &lt;0.01.
                  </p>
                  <a href="/api/surveys/demo/csv/original">
                    Download synthetic example
                  </a>
                  <p>Extra columns are kept and exported unchanged.</p>
                  <input
                    type="file"
                    accept=".csv"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      e.target.value = "";
                      if (f) choose(f);
                    }}
                  />
                </>
              )}
              {modal === "Match columns" && matching && (
                <MatchColumns
                  file={matching.file.name}
                  preview={matching.preview}
                  submit={async (m) => {
                    E("");
                    try {
                      await send(matching.file, m);
                    } catch (e) {
                      E(String(e));
                    }
                  }}
                />
              )}
              {modal === "Export CSV" && (
                <>
                  <a
                    className="option"
                    href={
                      demoOnly
                        ? "/valid.csv"
                        : "/api/surveys/" + key + "/csv/valid"
                    }
                  >
                    Validated CSV · Full survey · {counts[0] + counts[1]}{" "}
                    samples
                  </a>
                  <p>
                    Excludes {flagged.length} unresolved samples. Includes saved
                    corrections and {counts[1]} accepted with a reason. Copper
                    keeps its recorded unit, so check the unit column.
                  </p>
                  <a
                    className="option"
                    href={
                      demoOnly
                        ? "/demo.csv"
                        : "/api/surveys/" + key + "/csv/original"
                    }
                  >
                    Original CSV · {rows.length} samples
                  </a>
                </>
              )}
              {(modal === "Edit sample" || modal === "Inspect sample") &&
                chosen && (
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      save();
                    }}
                  >
                    <b>Record {chosen.id + 1}</b>
                    <p>
                      {chosen.anomaly && <b> · {chosen.anomaly} outlier</b>}
                      {chosen.issues.join(" · ") || "Passed validation"}
                    </p>
                    {!demoOnly && Object.keys(chosen.suggest).length > 0 && (
                      <button
                        type="button"
                        onClick={() => V({ ...draft, ...chosen.suggest })}
                      >
                        Apply suggested changes
                      </button>
                    )}
                    {fields.map((f) => (
                      <label key={f}>
                        {f.replace("_", " ")}
                        <input
                          maxLength={80}
                          readOnly={demoOnly}
                          value={draft[f]}
                          onChange={(e) => V({ ...draft, [f]: e.target.value })}
                        />
                      </label>
                    ))}
                    {kept.length > 0 && (
                      <details>
                        <summary>Other columns ({kept.length})</summary>
                        {kept.map((k) => (
                          <p key={k}>
                            {k} · {chosen.values[k] || "—"}
                          </p>
                        ))}
                      </details>
                    )}
                    {!demoOnly && (
                      <>
                        <label>
                          Reason
                          <input
                            required
                            maxLength={300}
                            value={reason}
                            onChange={(e) => R(e.target.value)}
                          />
                        </label>
                        <button className="primary">Save correction</button>
                        {chosen.status === "Review" && (
                          <>
                            <button
                              type="button"
                              disabled={!reason.trim() || changed}
                              onClick={() => save(true)}
                            >
                              Accept as recorded
                            </button>
                            <small>
                              {changed
                                ? "You changed a value. Save it as a correction."
                                : "Accepting keeps the values, records your reason and includes the sample in exports."}
                            </small>
                          </>
                        )}
                      </>
                    )}
                  </form>
                )}
              {error && <p role="alert">{error}</p>}
            </article>
          </section>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
