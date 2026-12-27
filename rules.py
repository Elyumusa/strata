import csv, io, re, math
from collections import Counter

FIELDS = ["sample_id", "latitude", "longitude", "copper", "unit"]


EXTRA = ["cobalt_ppm", "zinc_ppm", "nickel_ppm"]


def columns(row):
    return FIELDS + [k for k in EXTRA if k in row]


def parse(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = [s.strip().lower() for s in next(reader, [])]
    if sorted(header) != sorted(columns(header)):
        raise ValueError(
            "Required columns (optional cobalt_ppm, zinc_ppm, nickel_ppm): "
            + ", ".join(FIELDS)
        )
    records = []
    for i, row in enumerate(reader, 2):
        if not row:
            continue
        if len(row) != len(header) or any(len(v) > 80 or "\x00" in v for v in row):
            raise ValueError(
                f"Check record {i}. Use {len(header)} fields of up to 80 characters."
            )
        records.append(dict(zip(header, row)))
        if len(records) > 5000:
            raise ValueError("Limit of 5,000 samples exceeded.")
    if not records:
        raise ValueError("Include at least one sample.")
    return records


def number(v):
    try:
        x = float(v)
        if math.isfinite(x) and "_" not in v:
            return x
    except ValueError:
        pass


def region(y, x):
    return -19 <= y <= -8 and 21 <= x <= 34


def validate(records):
    counts = Counter(r["sample_id"].strip().upper() for r in records)
    result = []
    for i, row in enumerate(records):
        sid, lat, lon, grade, unit = [row[k].strip() for k in FIELDS]
        y, x, g = map(number, [lat, lon, grade])
        errors = []
        warnings = []
        suggest = {}
        if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_.-]*", sid):
            errors.append("Invalid sample ID")
        elif counts[sid.upper()] > 1:
            errors.append("Duplicate sample ID")
        if y is None or abs(y) > 90:
            errors.append("Invalid latitude")
        if x is None or abs(x) > 180:
            errors.append("Invalid longitude")
        mapped = y is not None and x is not None and abs(y) <= 90 and abs(x) <= 180
        if mapped and not region(y, x):
            if region(x, y):
                warnings.append("Coordinates may be reversed")
                suggest.update(latitude=lon, longitude=lat)
            else:
                warnings.append("Outside survey region")
        if unit.lower() not in ("%", "ppm"):
            errors.append("Unknown copper unit")
        if not grade:
            warnings.append("Missing copper grade")
        elif g is None or g < 0:
            errors.append("Invalid copper grade")
        elif unit.lower() in ("%", "ppm"):
            pct = g / 10000 if unit.lower() == "ppm" else g
            if pct > 100:
                errors.append("Copper exceeds 100%")
            elif unit.lower() == "ppm":
                warnings.append("Convert ppm to %")
                suggest.update(unit="%", copper=str(pct))
        for key in EXTRA:
            value = row.get(key, "").strip()
            if value:
                grade_ppm = number(value)
                if grade_ppm is None or not 0 <= grade_ppm <= 1_000_000:
                    errors.append("Invalid " + key.replace("_", " "))
        result.append(
            dict(
                id=i,
                values=row,
                issues=errors + warnings,
                status="Error" if errors else "Review" if warnings else "Valid",
                suggest=suggest,
                point=[x, y] if mapped else None,
            )
        )
    return result


def analyze(rows):
    from statistics import median, quantiles

    eligible = [r for r in rows if r["status"] == "Valid"]
    grades = [float(r["values"]["copper"]) for r in eligible]
    summary = dict(
        n=len(grades),
        median=median(grades) if grades else None,
        count=0,
        low=None,
        high=None,
    )
    if len(grades) < 8:
        return summary
    q1, _, q3 = quantiles(grades, n=4, method="inclusive")
    margin = 1.5 * (q3 - q1)
    summary.update(low=q1 - margin, high=q3 + margin)
    for r, g in zip(eligible, grades):
        if g < summary["low"] or g > summary["high"]:
            r["anomaly"] = "Low Cu" if g < summary["low"] else "High Cu"
            summary["count"] += 1
    return summary
