# Strata

**Check copper assay data before it enters an exploration workflow.** Strata maps samples, flags inconsistent records and keeps a history of corrections. The original CSV stays available for comparison.

[Open the live demo](https://strata-copperbelt.edgytoffee17.chatgpt.site/) · [Watch the 90-second walkthrough](https://strata-copperbelt.edgytoffee17.chatgpt.site/watch.html) · [Test results](docs/verification.md) · [Benchmarks](BENCHMARK.md)

## Try it in a minute

1. Open the read-only demo. The survey contains 120 **synthetic** samples. Of these, 103 pass, 13 need review and four contain errors.
2. Toggle **◆ USGS** to inspect 34 historical deposits. Select Mindola–Nkana N–S to see the pre-mining deposit grade. These reference points stay separate from survey grades.
3. Set **Radius** to **25 km** around Mindola–Nkana. The map and table show 29 nearby samples, ordered by distance in the table. Clear filters to restore all 120.
4. Open **Samples**, search for **CB-1001** and inspect its 18,000 ppm result. In the writable local app, apply the suggested conversion to 1.8%, enter a reason and save. **History** shows the change. The validated export now contains 104 rows.

The [captioned video](docs/walkthrough.mp4) shows the writable workflow. A [text transcript](https://strata-copperbelt.edgytoffee17.chatgpt.site/watch.html) is available below the player.

## Architecture

```mermaid
flowchart TD
    File["Assay CSV"] -->|Upload| UI["Local React and TypeScript app"]
    UI -->|HTTP| API["FastAPI"]
    API --> Rules["Validation and IQR screening"]
    API -->|Original, snapshot and history| Store{"Storage"}
    Store --> SQLite["SQLite"]
    Store --> PG["PostgreSQL and PostGIS"]
    API --> Export["Original or validated CSV"]
    Ref["USGS reference data"] --> Map["MapLibre or 2D map"]
    Ref -->|Indexed deposits| PG
    UI --> Map
    Demo["Read-only static demo"] --> Map
    Fixtures["Synthetic survey snapshot"] --> Demo
```

The browser handles interactive filtering. The server owns validation, version checks and writes. The static site loads a fixed snapshot and has no connection to the writable database. Read the [engineering decisions](docs/decisions.md) for trade-offs and failure modes.

## Installation

Use Git, Python 3.12 and Node.js 24 with npm. Run these commands in a POSIX shell.

```sh
git clone https://github.com/Elyumusa/strata.git
cd strata
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
npm run build
python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

Open [Strata](http://127.0.0.1:8765/) or [API docs](http://127.0.0.1:8765/docs). The health endpoint at [/api/health](http://127.0.0.1:8765/api/health) reports the storage engine and 34 deposits. SQLite persists local changes in `strata.db`. Set `STRATA_DB` before starting to use another file.

On Windows PowerShell, create the environment with `py -3.12 -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1`.

### PostgreSQL and PostGIS

Stop any other server on port 8765. With Docker Compose installed, run the following in the repository root.

```sh
docker compose up --build -d --wait
curl --retry 8 --retry-connrefused -fsS http://127.0.0.1:8765/api/health
```

Compose runs PostgreSQL 16 and PostGIS 3.4 with local development credentials and a persistent volume. Stop with `docker compose down`. For an existing development database, set `DATABASE_URL` before starting FastAPI. Startup requires PostGIS and permission to initialize the extension, tables and GiST index.

## Input and validation

UTF-8 comma-separated text, header required, up to 2 MB and 5,000 records. Exactly five columns, any order, up to 80 characters per field.

    sample_id,latitude,longitude,copper,unit
    TEST-001,-12.81,28.22,18000,ppm

Use WGS84 decimal degrees. IDs start with a letter or digit and allow ASCII letters, digits, dots, dashes and underscores. Duplicate checks ignore case and surrounding spaces. Invalid IDs, duplicates, impossible coordinates, invalid units and physically impossible grades block validation. Valid coordinates outside the broad regional box (21–34° E, 8–19° S) trigger review. This is a heuristic, not a boundary check. Check suspected swaps against field records. Missing grades and ppm values require review. No imputation occurs. High grades within the physical range remain eligible. A pass cannot establish scientific accuracy.

The validated export includes only passing rows, strips surrounding spaces and uses standard column order. Original downloads are unmodified. Treat external CSVs as untrusted when opening in spreadsheet software.

## Run the tests

Use a fresh, disposable database. The browser tests create surveys and edit test data. After building the interface, run the following with the virtual environment active.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install --with-deps chromium
python -m pytest -q
STRATA_DB="$(mktemp)" python -m uvicorn app:app --port 8765
```

In a second terminal, activate the same virtual environment and run the browser checks.

```sh
python smoke.py
python check_ui.py
```

For a PostGIS run, replace the SQLite server with the Compose stack above, then run `python verify_pg.py` and both browser checks. Use `CHROME` to choose a compatible local Chromium executable.

[Local results](docs/verification.md) include 17 passing tests, two dependency warnings and browser checks against both databases. [GitHub Actions](https://github.com/Elyumusa/strata/actions/workflows/check.yml) runs the checks on pushes and pull requests.

## Performance

Median latency in milliseconds on a local PostgreSQL 17.12 and PostGIS 3.5.2 server, using one sequential client and 20 measured runs per size.

| Rows | Import | Validate and read | Correct | Export |
| ---: | ---: | ---: | ---: | ---: |
| 120 | 6.31 | 8.34 | 14.83 | 6.22 |
| 1,000 | 11.30 | 28.96 | 39.68 | 11.51 |
| 5,000 | 30.96 | 132.04 | 179.63 | 31.65 |

Run `python benchmark.py` against a **disposable** server. The default run creates 63 surveys. [Full measurements](BENCHMARK.md) include p95 latency. These figures exclude map rendering and concurrent load.

## Data and acknowledgements

- [USGS Scientific Investigations Report 2010–5090–J, Table A1](https://pubs.usgs.gov/sir/2010/5090/j/sir2010-5090j_text.pdf#page=122) supplies the deposit IDs, names, coordinates and pre-mining copper grades in [usgs.csv](usgs.csv). The 34 Zambian deposits form a selected historical subset.
- [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) supply the bundled regional relief via Mapzen and SRTM. Terrarium tiles use zoom 9, x 294–297 and y 273–275. Town labels are approximate.
- [demo.csv](demo.csv) contains invented examples with deliberate errors. No sample represents a field observation or resource estimate.
- [Third-party notices](licenses/) cover bundled frontend components. Strata is independent and has no affiliation with KoBold.

## Known limitations

- Single-user local prototype. The writable server lacks authentication, tenant isolation, backup automation and undo. Keep it on localhost and use non-confidential data.
- The region check uses a rectangle. Distance to a deposit cannot establish mineralization. The relief image has limited coverage.
- Outliers are advisory. The survey needs at least eight valid percentage grades for screening. Filters change the map and table while quality metrics and exports cover the whole survey.
- CSV only. The app does not process drillholes, multi-element assays or Excel files. Audit history is an application log with no independent tamper protection.

## Versions and deployment

- [v0.1](https://github.com/Elyumusa/strata/tree/v0.1) introduced validation, correction history, mapping and exports.
- [v0.2](https://github.com/Elyumusa/strata/tree/v0.2) added USGS deposits, spatial queries, anomaly screening, benchmarks, geographical filters and the static demo.

To reproduce the public build, run the following after installing dependencies. Serve the resulting `dist` directory at the domain root. Run `npm run build` again before using the writable server.

```sh
VITE_DEMO=1 npm run build
python snapshot_demo.py
cp -R licenses dist/
cp docs/watch.html docs/walkthrough.mp4 dist/
python -m http.server 8080 --bind 127.0.0.1 --directory dist
```
