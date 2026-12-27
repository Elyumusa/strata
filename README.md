# Strata

**Check copper assay data before it enters an exploration workflow.** Strata maps samples, flags inconsistent records and keeps a history of corrections. The original CSV stays available for comparison.

[Open the live demo](https://strata-copperbelt.edgytoffee17.chatgpt.site/) · [Watch the 90-second walkthrough](https://strata-copperbelt.edgytoffee17.chatgpt.site/watch.html) · [Test results](docs/verification.md) · [Benchmarks](BENCHMARK.md)

## Try it in a minute

1. Open the read-only demo. The survey contains 120 **synthetic** samples. Of these, 112 pass, four need review and four contain errors.
2. Toggle **◆ USGS** to inspect 34 historical deposits. Select Mindola–Nkana N–S to see the pre-mining deposit grade. These reference points stay separate from survey grades.
3. Set **Radius** to **25 km** around Mindola–Nkana. The map and table show 29 nearby samples, ordered by distance in the table. Clear filters to restore all 120.
4. Open **Samples**, search for **CB-1013** and inspect its missing copper grade. In the writable local app, enter a reason and choose **Accept as recorded**. **History** shows the decision. The validated export now contains 113 rows, with the grade still blank.

The [v0.2 captioned video](docs/walkthrough.mp4) shows the writable workflow. A [text transcript](https://strata-copperbelt.edgytoffee17.chatgpt.site/watch.html) is available below the player.

## Explore in v0.3

Open **Explore** and use the mode selector above the map. The demo geology, additional assay values and drillholes are **synthetic**. Only the historical USGS deposit layer on Overview represents published deposits.

| Mode | What to try |
| --- | --- |
| Grades | Switch between Cu %, Co ppm, Zn ppm and Ni ppm. Select a point to compare measurements or open the record. Select Shale to restrict samples to those polygons. |
| Clusters | Start with 12 km and four points. Three groups appear. Change the radius to see how density affects membership. Gray markers are noise. |
| Heatmap | Select a grid cell to see its mean and sample count. The default grid has 36 occupied cells for copper. Empty cells are left blank. |
| Drillholes | Choose SYN-01 and select 45–72 m. Its 27 m interval shows 2.58% Cu. The 94–120 m interval has no assay. |

### Local files

The assay CSV accepts optional `cobalt_ppm`, `zinc_ppm` and `nickel_ppm` columns. Use blank for unmeasured and 0 for a measured zero. Only valid rows with a measurement for the chosen element enter its map. Original files, corrections and validated exports preserve the extra columns. Existing v0.2 databases keep their original survey. Use a fresh database to see the complete v0.3 fixture without overwriting edits.

The writable edition also accepts two temporary overlays. They stay in the browser until you leave Explore, switch surveys or reload. They are excluded from history and CSV exports.

- **Lithology** accepts a GeoJSON FeatureCollection of closed WGS84 Polygon or MultiPolygon features with a text `properties.lithology`. Coordinates follow longitude, latitude order. Holes in polygons are respected. [Synthetic example](public/synthetic.geojson).
- **Drillholes** accepts simple comma-separated rows with the exact header below. No quoted commas. Repeat one collar location for each hole, in decimal degrees. Use nonnegative start depths, increasing interval endpoints and Cu percentages from 0 to 100 or blank. Overlaps are rejected. Gaps remain visible. [Synthetic example](public/drillholes.csv).

```csv
hole_id,latitude,longitude,from_m,to_m,lithology,copper_pct
SYN-01,-12.71,28.08,45,72,Dolostone,2.58
```

Both overlays have a 1 MB limit. Drillhole imports allow 5,000 intervals. Explore uses regional coordinates and schematic depth logs. No mineral resources, ore continuity or drill targets are inferred.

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
    UI --> Explore["Explore · grade maps, DBSCAN and cell means"]
    Overlay["Local GeoJSON and intervals"] --> Explore
    Explore --> Logs["Measured-depth log"]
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

UTF-8 comma-separated text with the header in the first row, up to 2 MB, 5,000 records and 100 columns. A file with these five headers imports at once, in any column order.

    sample_id,latitude,longitude,copper,unit
    TEST-001,-12.81,28.22,18000,ppm

### Match other headers

For any other headers, Strata suggests matches and you confirm them before import. A lab file needs only a sample ID and copper.

- **Units in headers.** `Cu_ppm`, `Cu %`, `Cu (mg/kg)` and similar set the copper unit. Without a stated unit, you choose one. A choice that contradicts the header is refused, and so is ppb.
- **No guessing.** Two possible copper columns, or a different measurement such as `Cu_AS_pct` (acid-soluble copper), are left for you to match.
- **Coordinates are optional.** Without them, samples are checked but not mapped. Eastings and northings in metres are not supported.
- **Extra columns are kept.** `HOLE_ID`, `FROM`, comments and other elements stay with each sample and appear in the validated export. Strata does not check them. An extra column whose name repeats another gets a number, such as `Cu_ppm (2)`. Extra fields hold up to 1,000 characters and other fields up to 80.
- **History** records which header became which field.

### Checks

Use WGS84 decimal degrees. IDs start with a letter or digit and allow ASCII letters, digits, dots, dashes and underscores. Duplicate checks ignore case and surrounding spaces. Invalid IDs, duplicates, impossible coordinates, invalid units and physically impossible grades block validation. Valid coordinates outside the broad regional box (21–34° E, 8–19° S) trigger review. This is a heuristic, not a boundary check. Check suspected swaps against field records. Missing grades require review.

- **Units.** Both % and ppm are valid. Strata keeps the recorded value and converts to % only for statistics and maps. An export can therefore contain both units, so read the `unit` column. In a survey that mixes units, a ppm value below 10 triggers review because it may be a mislabelled %.
- **Below detection.** Write `<0.01` when the lab could not detect the element. The text is kept in exports. Statistics and maps use half the limit. Small negative values such as `-0.005` trigger review with `<0.005` suggested. The codes -99, -999, -9999 and -99999 are treated as missing.
- **Accept with reason.** A sample with warnings can be accepted unchanged if you give a reason. It then joins the validated export and statistics. Errors cannot be accepted. Editing the sample cancels the acceptance. The export itself does not mark accepted rows. History does.

High grades within the physical range remain eligible. A pass cannot establish scientific accuracy.

The validated export includes passing and accepted rows, strips surrounding spaces and uses standard column names, followed by any extra columns. Original downloads are unmodified. Treat external CSVs as untrusted when opening in spreadsheet software.

## Run the tests

Use a fresh, disposable database. The browser tests create surveys and edit test data. After building the interface, run the following with the virtual environment active.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install --with-deps chromium
python -m pytest -q
node analysis.test.mjs
STRATA_DB="$(mktemp)" python -m uvicorn app:app --port 8765
```

In a second terminal, activate the same virtual environment and run the browser checks.

```sh
python smoke.py
python check_ui.py
python explore_ui.py
python review_ui.py
python mapping_ui.py
```

For a PostGIS run, replace the SQLite server with the Compose stack above, then run `python verify_pg.py` and all five browser checks. Use `CHROME` to choose a compatible local Chromium executable.

[Local results](docs/verification.md) for v0.3 include 23 passing tests, two dependency warnings and browser checks against both databases. [GitHub Actions](https://github.com/Elyumusa/strata/actions/workflows/check.yml) runs the checks on pushes and pull requests.

## Performance (v0.2 baseline)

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
- Outliers are advisory. The survey needs at least eight grades for screening. Filters change the map and table while quality metrics and exports cover the whole survey.
- Excel files are unsupported, and so are report lines above the header. Standards, blanks and duplicates are not recognised, so laboratory quality control is not checked. Drillhole logs use measured depth and do not reconstruct 3D trajectories. Audit history is an application log with no independent tamper protection.

## Versions and deployment

- [v0.1](https://github.com/Elyumusa/strata/tree/v0.1) introduced validation, correction history, mapping and exports.
- [v0.2](https://github.com/Elyumusa/strata/tree/v0.2) added USGS deposits, spatial queries, anomaly screening, benchmarks, geographical filters and the static demo.

- [v0.3](https://github.com/Elyumusa/strata/tree/v0.3) adds multi-element assays, rock units, spatial clustering, grade heatmaps and drillhole logs.

To reproduce the public build, run the following after installing dependencies. Serve the resulting `dist` directory at the domain root. Run `npm run build` again before using the writable server.

```sh
VITE_DEMO=1 npm run build
python snapshot_demo.py
cp -R licenses dist/
cp docs/watch.html docs/walkthrough.mp4 dist/
python -m http.server 8080 --bind 127.0.0.1 --directory dist
```
