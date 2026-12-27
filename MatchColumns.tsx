import { useState } from "react";

export type Preview = {
  headers: string[];
  // Unit stated in each header, if any.
  units: (string | null)[];
  samples: string[][];
  suggested: Mapping;
  ready: boolean;
};
export type Mapping = { columns: Record<string, number>; unit: string | null };

const targets: [string, string][] = [
  ["sample_id", "Sample ID"],
  ["copper", "Copper"],
  ["latitude", "Latitude (optional)"],
  ["longitude", "Longitude (optional)"],
  ["cobalt_ppm", "Cobalt, ppm (optional)"],
  ["zinc_ppm", "Zinc, ppm (optional)"],
  ["nickel_ppm", "Nickel, ppm (optional)"],
];

export function MatchColumns({
  file,
  preview,
  submit,
}: {
  file: string;
  preview: Preview;
  submit: (m: Mapping) => void;
}) {
  const { headers, units, samples } = preview;
  const [columns, C] = useState(preview.suggested.columns),
    [unit, U] = useState(preview.suggested.unit);
  const stated = columns.copper === undefined ? null : units[columns.copper];
  function match(field: string, value: string) {
    const next = { ...columns };
    delete next[field];
    if (value) next[field] = +value;
    if (field === "copper") {
      // Never carry the previous column's unit over to a new one.
      const u = value ? units[+value] : null;
      U(u === "%" || u === "ppm" ? u : null);
      if (u) delete next.unit;
    }
    C(next);
  }
  const example = (i?: number) =>
    i === undefined
      ? ""
      : samples
          .map((r) => r[i])
          .filter(Boolean)
          .join(", ");
  const name = (i: number) => headers[i] || "Column " + (i + 1);
  const options = headers.map((_, i) => (
    <option key={i} value={i}>
      {name(i)}
    </option>
  ));
  const used = new Set(Object.values(columns));
  const kept = headers.map((_, i) => i).filter((i) => !used.has(i));
  const ready =
    columns.sample_id !== undefined &&
    columns.copper !== undefined &&
    (unit !== null || columns.unit !== undefined);
  return (
    <form
      className="match"
      onSubmit={(e) => {
        e.preventDefault();
        submit({ columns, unit });
      }}
    >
      <b>{file}</b>
      <p>
        Check each match before importing. Strata suggested the ones it
        recognised.
      </p>
      {targets.map(([field, label]) => (
        <label key={field}>
          {label}
          <select
            aria-label={label}
            value={columns[field] ?? ""}
            onChange={(e) => match(field, e.target.value)}
          >
            <option value="">Not matched</option>
            {options}
          </select>
          <small>{example(columns[field])}</small>
        </label>
      ))}
      <label>
        Copper unit
        <select
          aria-label="Copper unit"
          disabled={!!stated}
          value={unit ?? columns.unit ?? ""}
          onChange={(e) => {
            const v = e.target.value;
            const { unit: _, ...rest } = columns;
            const fixed = v === "%" || v === "ppm";
            U(fixed ? v : null);
            C(v && !fixed ? { ...rest, unit: +v } : rest);
          }}
        >
          <option value="">Choose a unit</option>
          <option value="%">All values are %</option>
          <option value="ppm">All values are ppm</option>
          {headers.map((_, i) => (
            <option key={i} value={i}>
              From column: {name(i)}
            </option>
          ))}
        </select>
        <small>
          {stated === "ppb"
            ? "This column is in ppb, which Strata cannot read as copper."
            : stated
              ? "Stated in the header."
              : example(columns.unit)}
        </small>
      </label>
      {columns.latitude === undefined && (
        <p>
          Without coordinates, samples are checked but not mapped. Eastings and
          northings in metres are not supported.
        </p>
      )}
      <p>
        {kept.length
          ? `Kept unchanged and unchecked (${kept.length}): ${kept.map(name).join(", ")}`
          : "Every column is matched."}
      </p>
      <button className="primary" disabled={!ready}>
        Import samples
      </button>
    </form>
  );
}
