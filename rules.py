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


# Codes that databases and labs commonly write in place of a missing number.
MISSING_CODES = {-99, -999, -9999, -99999}
# A negative number up to this size is read as a detection limit. In percent.
LARGEST_LIMIT = 0.1
# In a survey that also uses %, a ppm value below this may be a mislabelled %.
LOW_PPM = 10


def measure(text, per_percent):
    """Read one assay. Returns (value in the recorded unit, censored, problem, suggestion).

    "<5" means the lab could not detect the element below 5. The true value is
    unknown, so half the limit stands in for it and censored marks the substitution.
    """
    if text.startswith("<"):
        limit = number(text[1:])
        if limit is None or not 0 < limit <= 100 * per_percent:
            return None, False, "error", None
        return limit / 2, True, None, None
    value = number(text)
    if value is None:
        return None, False, "error", None
    if value in MISSING_CODES:
        return None, False, "missing code", ""
    if value < 0:
        if -value <= LARGEST_LIMIT * per_percent:
            return None, False, "negative", "<" + text.lstrip("-")
        return None, False, "error", None
    return value, False, None, None


def region(y, x):
    return -19 <= y <= -8 and 21 <= x <= 34


def validate(records):
    counts = Counter(r["sample_id"].strip().upper() for r in records)
    units = {r["unit"].strip().lower() for r in records if r["copper"].strip()}
    mixed = {"%", "ppm"} <= units
    result = []
    for i, row in enumerate(records):
        sid, lat, lon, grade, unit = [row[k].strip() for k in FIELDS]
        y, x = map(number, [lat, lon])
        errors = []
        warnings = []
        suggest = {}
        measured = {}
        censored = []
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
        unit = unit.lower()
        if unit not in ("%", "ppm"):
            errors.append("Unknown copper unit")
        if not grade:
            warnings.append("Missing copper grade")
        # Each assay: field, text, units per 1%, name used in messages.
        assays = [("copper", grade, 10000 if unit == "ppm" else 1, "copper grade")]
        assays += [
            (k, row.get(k, "").strip(), 10000, k.replace("_", " ")) for k in EXTRA
        ]
        for key, text, per_percent, label in assays:
            if not text:
                continue
            value, below, problem, fix = measure(text, per_percent)
            if problem == "error":
                errors.append("Invalid " + label)
            elif problem:
                warnings.append(
                    f"Missing-value code in {label}"
                    if problem == "missing code"
                    else f"Negative {label}. May mean below detection"
                )
                suggest[key] = fix
            elif value > 100 * per_percent:
                errors.append(
                    "Copper exceeds 100%" if key == "copper" else "Invalid " + label
                )
            else:
                # Copper is compared in %. The other columns are always ppm.
                measured[key] = value / per_percent if key == "copper" else value
                if below:
                    censored.append(key)
                elif key == "copper" and mixed and unit == "ppm" and 0 < value < LOW_PPM:
                    warnings.append("Very low ppm in a mixed-unit survey. Check unit")
        result.append(
            dict(
                id=i,
                values=row,
                issues=errors + warnings,
                status="Error" if errors else "Review" if warnings else "Valid",
                suggest=suggest,
                measured=measured,
                censored=censored,
                point=[x, y] if mapped else None,
            )
        )
    return result


EXPORTED = ("Valid", "Accepted")


def apply_acceptances(rows, history):
    """Mark rows whose current warnings a person has accepted. History is newest first.

    Only a row's latest event counts, so a later edit cancels an acceptance. Every
    current warning must be one the person saw. Errors can never be accepted.
    """
    latest = {}
    for event in history:
        latest.setdefault(event["id"], event)
    for r in rows:
        accepted = latest.get(r["id"], {}).get("accepted", [])
        if r["status"] == "Review" and set(r["issues"]) <= set(accepted):
            r["status"] = "Accepted"
    return rows


def analyze(rows):
    from statistics import median, quantiles

    eligible = [
        r for r in rows if r["status"] in EXPORTED and "copper" in r["measured"]
    ]
    grades = [r["measured"]["copper"] for r in eligible]
    # A censored grade is stored as half its limit, so doubling restores the limit.
    limits = [
        2 * r["measured"]["copper"] for r in eligible if "copper" in r["censored"]
    ]
    middle = median(grades) if grades else None
    # At or under the highest limit, the median depends on values nobody measured.
    # Report "below that limit" instead of a number.
    unknown = bool(limits) and middle <= max(limits)
    summary = dict(
        n=len(grades),
        median=None if unknown else middle,
        median_below=max(limits) if unknown else None,
        censored=len(limits),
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
        if "copper" in r["censored"]:
            continue
        if g < summary["low"] or g > summary["high"]:
            r["anomaly"] = "Low Cu" if g < summary["low"] else "High Cu"
            summary["count"] += 1
    return summary
