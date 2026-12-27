import csv, math
from pathlib import Path

with Path(__file__).with_name("usgs.csv").open(encoding="utf8") as f:
    sites = {int(r["deposit_id"]): r for r in csv.DictReader(f)}


def initialize(q):
    q("CREATE EXTENSION IF NOT EXISTS postgis")
    q(
        "CREATE TABLE IF NOT EXISTS deposits(id integer primary key, location geography(Point,4326) NOT NULL)"
    )
    for i, r in sites.items():
        q(
            "INSERT INTO deposits VALUES (?,ST_SetSRID(ST_MakePoint(?,?),4326)) ON CONFLICT(id) DO UPDATE SET location=excluded.location",
            i,
            float(r["longitude"]),
            float(r["latitude"]),
        )
    q("CREATE INDEX IF NOT EXISTS deposits_geo ON deposits USING gist(location)")


def distance(y, x, r):
    a, b, c, d = map(math.radians, [y, x, float(r["latitude"]), float(r["longitude"])])
    h = (
        math.sin((a - c) / 2) ** 2
        + math.cos(a) * math.cos(c) * math.sin((b - d) / 2) ** 2
    )
    return 12742.0176 * math.asin(math.sqrt(min(1, h)))


def nearby(q, y, x, km):
    if q:
        rows = q(
            """WITH origin AS (SELECT ST_SetSRID(ST_MakePoint(?,?),4326)::geography AS pt)
        SELECT id,ST_Distance(location,pt,false)/1000 FROM deposits,origin
        WHERE ST_DWithin(location,pt,?,false) ORDER BY 2,id""",
            x,
            y,
            km * 1000,
        ).fetchall()
    else:
        rows = sorted(
            ((i, distance(y, x, r)) for i, r in sites.items()),
            key=lambda t: (t[1], t[0]),
        )
    return [dict(**sites[i], km=round(d, 3)) for i, d in rows if i in sites and d <= km]
