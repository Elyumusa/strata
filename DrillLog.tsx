import { useState } from "react";
import type { Hole } from "./holes";
export function DrillLog({
  hole,
  color,
}: {
  hole: Hole;
  color: (s: string) => string;
}) {
  const [index, I] = useState(0);
  const { log } = hole;
  const depth = log.at(-1)!.to;
  const peak = Math.max(1, ...log.map((r) => r.grade ?? 0));
  const r = log[index];
  return (
    <article className="log">
      <b>
        {hole.id} · {depth} m downhole
      </b>
      <div>
        {hole.y}°, {hole.x}°
      </div>
      <svg viewBox="0 0 285 335" aria-label="Downhole log">
        <text x="4" y="16">
          m
        </text>
        <text x="46" y="16">
          Rock
        </text>
        <text x="108" y="16">
          Cu %
        </text>
        {Array.from({ length: 6 }, (_, i) => (
          <g key={i}>
            <text x="2" y={38 + i * 57}>
              {+((depth * i) / 5).toFixed(1)}
            </text>
            <path
              d={"M40 " + (34 + i * 57) + "h240"}
              stroke="#46505a"
              strokeDasharray="3 3"
            />
          </g>
        ))}
        {log.map((d, i) => (
          <g
            key={i}
            onClick={() => I(i)}
            style={{ cursor: "pointer" }}
            transform={"translate(0 " + (34 + (d.from / depth) * 285) + ")"}
          >
            <title>
              {d.from}–{d.to} m · {d.rock} · {d.grade ?? "Unassayed"}
            </title>
            <rect
              x={42}
              width={49}
              height={((d.to - d.from) / depth) * 285}
              fill={color(d.rock)}
              stroke="#141b1e"
            />
            <rect
              x={105}
              width={d.grade === null ? 0 : (130 * d.grade) / peak}
              height={((d.to - d.from) / depth) * 285}
              fill="#f3a26c"
              fillOpacity={i === index ? 1 : 0.62}
            />
            {((d.to - d.from) / depth) * 285 > 15 && (
              <text x={240} y={((d.to - d.from) / depth) * 142.5 + 4}>
                {d.grade ?? "—"}
              </text>
            )}
            <rect
              x={41}
              width={241}
              height={((d.to - d.from) / depth) * 285}
              fill="transparent"
              stroke={i === index ? "white" : "none"}
            />
          </g>
        ))}
      </svg>
      <select
        aria-label="Depth interval"
        value={index}
        onChange={(e) => I(+e.target.value)}
      >
        {log.map((v, i) => (
          <option value={i} key={i}>
            {v.from}–{v.to} m · {v.rock}
          </option>
        ))}
      </select>
      <p className="interval">
        {r.to - r.from} m interval ·{" "}
        {r.grade === null ? "Unassayed" : r.grade + "% Cu"}
      </p>
      <small>
        Blank rock bands indicate gaps. Bar lengths scale to the selected hole.
        Depth is measured along the hole.
      </small>
    </article>
  );
}
