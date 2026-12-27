"""Read a CSV and match its headers to the fields Strata checks.

A mapping is {"columns": {field: column index}, "unit": "%" | "ppm" | None}. Indexes
are used because lab files can repeat a header. "unit" is for files that put the unit
in the header, such as Cu_ppm, and is None when a column holds the unit.
"""

import csv, io, re
from rules import FIELDS, EXTRA, text_limit

COORDINATES = ("latitude", "longitude")
MAX_ROWS, MAX_COLUMNS = 5000, 100

ELEMENTS = {
    "copper": {"cu", "copper"},
    "cobalt_ppm": {"co", "cobalt"},
    "zinc_ppm": {"zn", "zinc"},
    "nickel_ppm": {"ni", "nickel"},
}
UNIT_WORDS = {"pct": "%", "percent": "%", "ppm": "ppm", "gpt": "ppm", "ppb": "ppb"}
# Words that do not change what was measured. Others, such as the AS in Cu_AS_pct
# (acid-soluble copper), do, so those headers are left for a person to match.
NEUTRAL = {"wt", "grade", "assay", "icp", "aas", "xrf"}
SAMPLE = {"sample", "sampleid", "sampleno", "samplenumber", "samplename"}
UNIT_COLUMN = {"unit", "units", "uom", "copperunit", "cuunit"}
LATITUDE, LONGITUDE = {"lat", "latitude"}, {"lon", "long", "lng", "longitude"}
DEGREES = {"wgs84", "dd", "deg", "degrees", "decimal"}


def words(header):
    s = header.lower().replace("%", " pct ")
    s = re.sub(r"mg[\W_]*kg", " ppm ", s)
    s = re.sub(r"(?<![a-z])g[/_]t(?![a-z])", " ppm ", s)
    s = re.sub(r"(?<![a-z])(cu|co|zn|ni|au|ag)(ppm|pct|ppb)(?![a-z])", r"\1 \2", s)
    return re.findall(r"[a-z0-9]+", s)


def header_unit(header):
    found = {UNIT_WORDS[w] for w in words(header) if w in UNIT_WORDS}
    return found.pop() if len(found) == 1 else None


def matches(field, header):
    found = words(header)
    if field in ELEMENTS:
        unit = header_unit(header)
        allowed = ("%", "ppm", None) if field == "copper" else ("ppm",)
        rest = set(found) - NEUTRAL - set(UNIT_WORDS)
        return unit in allowed and len(rest) == 1 and rest <= ELEMENTS[field]
    if field in COORDINATES:
        names = LATITUDE if field == "latitude" else LONGITUDE
        rest = set(found) - DEGREES
        return len(rest) == 1 and rest <= names
    return "".join(found) in (SAMPLE if field == "sample_id" else UNIT_COLUMN)


def suggest(headers):
    """Propose a mapping. Fields with no match, or several, are left out."""
    exact = [h.lower() for h in headers]
    columns = {}
    for field in FIELDS + EXTRA:
        found = [i for i, h in enumerate(exact) if h == field]
        found = found or [i for i, h in enumerate(headers) if matches(field, h)]
        if len(found) == 1:
            columns[field] = found[0]
    if not all(c in columns for c in COORDINATES):
        for c in COORDINATES:
            columns.pop(c, None)
    unit = header_unit(headers[columns["copper"]]) if "copper" in columns else None
    if unit:
        columns.pop("unit", None)
    return dict(columns=columns, unit=unit)


def standard(headers):
    """The mapping for a file that already uses Strata's names, or None."""
    exact = [h.lower() for h in headers]
    known = [h for h in exact if h in FIELDS + EXTRA]
    if len(set(known)) != len(known) or not set(FIELDS) <= set(known):
        return None
    return dict(columns={h: exact.index(h) for h in known}, unit=None)


def read_table(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Could not read this file. Save it as CSV UTF-8 and retry.")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    headers = [s.strip() for s in next(reader, [])]
    if len(headers) < 2:
        raise ValueError("Expected a comma-separated CSV with a header row.")
    if len(headers) > MAX_COLUMNS or any(len(h) > 80 or "\x00" in h for h in headers):
        raise ValueError(f"Use up to {MAX_COLUMNS} columns with names up to 80 characters.")
    return headers, reader


def preview(raw):
    headers, reader = read_table(raw)
    samples = []
    for row in reader:
        if row:
            samples.append([v[:80] for v in row])
        if len(samples) == 3:
            break
    suggested, exact = suggest(headers), standard(headers)
    return dict(
        headers=headers,
        units=[header_unit(h) for h in headers],
        samples=samples,
        suggested=suggested,
        # Import without asking only if nothing had to be interpreted.
        ready=exact is not None and exact["columns"] == suggested["columns"],
    )


def check(mapping, headers):
    """Return (columns, unit) or raise ValueError if values could be misread."""
    columns = mapping.get("columns") if isinstance(mapping, dict) else None
    if not isinstance(columns, dict) or not all(
        k in FIELDS + EXTRA and type(i) is int and 0 <= i < len(headers)
        for k, i in columns.items()
    ):
        raise ValueError("Column matches are not valid for this file.")
    unit = mapping.get("unit")
    if "sample_id" not in columns or "copper" not in columns:
        raise ValueError("Match a sample ID column and a copper column.")
    if len(set(columns.values())) != len(columns):
        raise ValueError("Each column can be matched only once.")
    if len([c for c in COORDINATES if c in columns]) == 1:
        raise ValueError("Match both latitude and longitude, or neither.")
    if ("unit" in columns) == (unit is not None) or unit not in (None, "%", "ppm"):
        raise ValueError("Choose %, ppm or a unit column for copper.")
    stated = header_unit(headers[columns["copper"]])
    if stated and stated != unit:
        raise ValueError(f"The copper header says {stated}. Choose a matching unit.")
    for k in EXTRA:
        if k in columns and header_unit(headers[columns[k]]) not in (None, "ppm"):
            raise ValueError(f"{headers[columns[k]]} is not in ppm.")
    return columns, unit


def layout(headers, mapping=None):
    """Decide the stored name of every column. Returns (names, unit)."""
    mapping = mapping if mapping is not None else standard(headers)
    if mapping is None:
        raise ValueError("Match your columns to these fields: " + ", ".join(FIELDS))
    columns, unit = check(mapping, headers)
    names = {i: k for k, i in columns.items()}
    used = set(FIELDS + EXTRA)
    for i, header in enumerate(headers):
        if i in names:
            continue
        base = name = header or f"column {i + 1}"
        n = 1
        while name.lower() in used:
            n += 1
            name = f"{base} ({n})"
        used.add(name.lower())
        names[i] = name
    return [names[i] for i in range(len(headers))], unit


def parse(raw, mapping=None):
    headers, reader = read_table(raw)
    names, unit = layout(headers, mapping)
    order = [k for k in FIELDS + EXTRA if k in names or (k == "unit" and unit)]
    order += [k for k in names if k not in order]
    records = []
    for i, row in enumerate(reader, 2):
        if not row:
            continue
        if len(row) != len(names):
            raise ValueError(f"Check record {i}. It needs {len(names)} columns.")
        for name, v in zip(names, row):
            if len(v) > text_limit(name) or "\x00" in v:
                raise ValueError(
                    f"Check record {i}. {name} allows {text_limit(name)} characters."
                )
        values = dict(zip(names, row))
        if unit:
            values["unit"] = unit
        records.append({k: values[k] for k in order})
        if len(records) > MAX_ROWS:
            raise ValueError("Limit of 5,000 samples exceeded.")
    if not records:
        raise ValueError("Include at least one sample.")
    return records


def describe(raw, mapping):
    """What the history records about how the columns were matched."""
    headers, _ = read_table(raw)
    names, unit = layout(headers, mapping)
    return dict(
        mapping={k: headers[i] for k, i in mapping["columns"].items()},
        unit=unit,
        kept=[n for n in names if n not in FIELDS + EXTRA],
    )
