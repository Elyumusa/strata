"""Build the static demo exclusively from checked-in fixtures."""

from pathlib import Path
import json, csv
from mapping import parse
from rules import validate, analyze, columns, EXPORTED

dest = Path("dist")
raw = Path("demo.csv").read_bytes()
rows = validate(parse(raw))
survey = dict(
    name="Copperbelt survey",
    created="2026-12-26T19:00:00Z",
    revision=0,
    rows=rows,
    history=[],
    stats=analyze(rows),
)
(dest / "survey.json").write_text(json.dumps(survey))
(dest / "demo.csv").write_bytes(raw)
with (dest / "valid.csv").open("w", newline="") as out:
    w = csv.DictWriter(out, fieldnames=columns(rows[0]["values"]))
    w.writeheader()
    w.writerows(r["values"] for r in rows if r["status"] in EXPORTED)
