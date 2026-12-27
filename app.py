import spatial
from fastapi import Query
import os, sqlite3, json, csv, io, uuid, base64, re
from contextlib import contextmanager, asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from mapping import parse, preview, describe
from rules import text_limit, validate, columns, analyze, apply_acceptances, EXPORTED

ROOT = Path(__file__).parent
URL = os.getenv("DATABASE_URL")


@contextmanager
def db():
    if URL:
        import psycopg

        con = psycopg.connect(URL)
    else:
        con = sqlite3.connect(os.getenv("STRATA_DB", "strata.db"))
    try:
        with con:
            yield lambda sql, *args: con.execute(
                sql.replace("?", "%s") if URL else sql, args
            )
    finally:
        con.close()


def now():
    return datetime.now(timezone.utc).isoformat()


def create(q, key, name, raw, mapping=None):
    try:
        rows = parse(raw, mapping)
    except (ValueError, csv.Error) as ex:
        raise HTTPException(422, str(ex))
    q(
        "INSERT INTO surveys VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
        key,
        name,
        now(),
        base64.b64encode(raw).decode(),
        json.dumps(rows),
        0,
    )
    if mapping:
        event = dict(at=now(), id=None, **describe(raw, mapping))
        q("INSERT INTO edits VALUES(?,?,?)", key, 0, json.dumps(event))


@asynccontextmanager
async def lifespan(app):
    with db() as q:
        q(
            "CREATE TABLE IF NOT EXISTS surveys (id TEXT PRIMARY KEY,name TEXT,created TEXT,original TEXT,records TEXT,revision INTEGER)"
        )
        q(
            "CREATE TABLE IF NOT EXISTS edits (survey TEXT,revision INTEGER,event TEXT,PRIMARY KEY(survey,revision))"
        )
        if URL:
            spatial.initialize(q)
        create(q, "demo", "Copperbelt survey", (ROOT / "demo.csv").read_bytes())
    yield


app = FastAPI(title="Strata", lifespan=lifespan)


@app.get("/api/surveys")
def surveys():
    with db() as q:
        return [
            dict(id=i, name=n)
            for i, n in q(
                "SELECT id,name FROM surveys ORDER BY created DESC"
            ).fetchall()
        ]


def receive(file):
    raw = file.file.read(2000001)
    if len(raw) > 2000000:
        raise HTTPException(413, "2 MB maximum")
    return raw


@app.post("/api/columns")
def inspect_columns(file: UploadFile):
    try:
        return preview(receive(file))
    except (ValueError, csv.Error) as ex:
        raise HTTPException(422, str(ex))


@app.post("/api/surveys")
def upload(file: UploadFile, mapping: str | None = Form(None, max_length=5000)):
    raw = receive(file)
    if mapping is not None:
        try:
            mapping = json.loads(mapping)
        except ValueError:
            mapping = {}
        mapping = mapping or {"columns": None}
    key = uuid.uuid4().hex
    with db() as q:
        create(q, key, (file.filename or "Survey")[:100], raw, mapping)
    return key


def fetch(q, key):
    row = q(
        "SELECT name,created,original,records,revision FROM surveys WHERE id=?", key
    ).fetchone()
    if not row:
        raise HTTPException(404, "Dataset not found")
    name, created, original, records, revision = row
    return dict(
        name=name,
        created=created,
        original=original,
        rows=json.loads(records),
        revision=revision,
    )


def history(q, key, revision):
    return [
        json.loads(e[0])
        for e in q(
            "SELECT event FROM edits WHERE survey=? AND revision<=? ORDER BY revision DESC",
            key,
            revision,
        ).fetchall()
    ]


@app.get("/api/surveys/{key}")
def read(key: str):
    with db() as q:
        d = fetch(q, key)
        d.pop("original")
        d["history"] = history(q, key, d["revision"])
        d["rows"] = apply_acceptances(validate(d["rows"]), d["history"])
        d["stats"] = analyze(d["rows"])
        return d


def record(q, key, revision, rows, event):
    """Save rows and their history event together, unless someone saved first."""
    if (
        q(
            "UPDATE surveys SET records=?, revision=revision+1 WHERE id=? AND revision=?",
            json.dumps(rows),
            key,
            revision,
        ).rowcount
        != 1
    ):
        raise HTTPException(409, "Refresh and retry.")
    q("INSERT INTO edits VALUES(?,?,?)", key, revision + 1, json.dumps(event))


class Edit(BaseModel):
    revision: int
    values: dict[str, str]
    reason: str = Field(max_length=300)


@app.put("/api/surveys/{key}/{idx}")
def correct(key: str, idx: int, edit: Edit):
    with db() as q:
        d = fetch(q, key)
        rows = d["rows"]
        if not 0 <= idx < len(rows):
            raise HTTPException(404, "Sample not found")
        if (
            set(edit.values) != set(rows[idx])
            or any(
                len(v) > text_limit(k) or "\x00" in v for k, v in edit.values.items()
            )
            or not edit.reason.strip()
        ):
            raise HTTPException(422, "Check fields and provide a reason.")
        if d["revision"] != edit.revision:
            raise HTTPException(409, "Dataset changed. Refresh and retry.")
        old = rows[idx]
        rows[idx] = {k: edit.values[k] for k in old}
        if old == edit.values or validate(rows)[idx]["status"] == "Error":
            raise HTTPException(
                422,
                "Change a value and resolve all errors on this sample before saving.",
            )
        event = dict(
            at=now(), id=idx, before=old, after=edit.values, reason=edit.reason
        )
        record(q, key, edit.revision, rows, event)
    return read(key)


class Acceptance(BaseModel):
    revision: int
    reason: str = Field(max_length=300)


@app.post("/api/surveys/{key}/{idx}/accept")
def accept(key: str, idx: int, body: Acceptance):
    with db() as q:
        d = fetch(q, key)
        rows = d["rows"]
        if not 0 <= idx < len(rows):
            raise HTTPException(404, "Sample not found")
        if not body.reason.strip():
            raise HTTPException(422, "Provide a reason.")
        if d["revision"] != body.revision:
            raise HTTPException(409, "Dataset changed. Refresh and retry.")
        past = history(q, key, d["revision"])
        current = apply_acceptances(validate(rows), past)[idx]
        if current["status"] != "Review":
            raise HTTPException(
                422, "Only samples in review can be accepted. Correct errors instead."
            )
        event = dict(
            at=now(),
            id=idx,
            before=rows[idx],
            after=rows[idx],
            reason=body.reason,
            accepted=current["issues"],
        )
        record(q, key, body.revision, rows, event)
    return read(key)


@app.get("/api/surveys/{key}/csv/{mode}")
def download(key: str, mode: str):
    with db() as q:
        d = fetch(q, key)
        past = history(q, key, d["revision"])
    if mode == "original":
        body = base64.b64decode(d["original"])
    elif mode == "valid":
        out = io.StringIO()
        w = csv.writer(out)
        fields = columns(d["rows"][0])
        w.writerow(fields)
        for r in apply_acceptances(validate(d["rows"]), past):
            if r["status"] in EXPORTED:
                w.writerow([r["values"][k].strip() for k in fields])
        body = out.getvalue()
    else:
        raise HTTPException(404)
    return Response(
        body,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="strata-{mode}.csv"'},
    )


@app.get("/api/health")
def health():
    with db() as q:
        if URL:
            version, gis, count = q(
                "SELECT current_setting('server_version'),postgis_lib_version(),count(*) FROM deposits WHERE ST_SRID(location::geometry)=4326"
            ).fetchone()
            return dict(postgres=version, postgis=gis, deposits=count)
        return dict(
            sqlite=q("SELECT sqlite_version()").fetchone()[0],
            deposits=len(spatial.sites),
        )


@app.get("/api/nearby")
def nearby(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    km: float = Query(gt=0, le=2000),
):
    with db() as q:
        return spatial.nearby(q if URL else None, latitude, longitude, km)


app.mount("/", StaticFiles(directory=ROOT / "dist", html=True, check_dir=False))
