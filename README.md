# Strata 0.2

A local workbench for checking copper assay CSVs before analysis. The first screen uses 120 invented samples in Zambia’s Copperbelt. No sample represents a real assay or resource estimate. This independent prototype has no affiliation with KoBold.

## Start with Python 3.12

The release ZIP includes the compiled interface in dist. From the extracted strata folder run

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m uvicorn app:app --port 8765

On Windows PowerShell use .venv\Scripts\Activate.ps1 for activation. On macOS or Linux use python3 if necessary. Visit http://127.0.0.1:8765 and /docs for the API. Local state persists in strata.db. Use STRATA_DB to select another database file. A Git checkout needs the frontend build below before serving.

Alternatively, with Docker Compose, run `docker compose up --build` and visit the same address. This configuration provisions a PostGIS-enabled PostgreSQL server and persistent volume. Its credentials are local development defaults. The server initializes a GiST index over the reference deposits and uses PostGIS for the nearby API.

## Two-minute walkthrough

1. Check the overview. The initial dataset has 103 valid samples, 13 for review and four errors. Zoom the terrain map and select a point to inspect the record.
2. Open CB-1001 in Samples. Apply the proposed conversion from 18,000 ppm to 1.8%. Read the new values and enter a reason before saving.
3. Check History for the before and after values. Export the 104 passing records. Download the original separately to verify its unchanged contents.
4. Import demo.csv as a fresh dataset to repeat. Switch between imports using the title dropdown. Each import has independent history.

## Input and validation

UTF-8 comma-separated text, header required, up to 2 MB and 5,000 records. Exactly five columns, any order, up to 80 characters per field.

    sample_id,latitude,longitude,copper,unit
    TEST-001,-12.81,28.22,18000,ppm

Use WGS84 decimal degrees. IDs start with a letter or digit and allow ASCII letters, digits, dots, dashes and underscores. Duplicate checks ignore case and surrounding spaces. Invalid IDs, duplicates, impossible coordinates, invalid units and physically impossible grades block validation. Valid coordinates outside the broad regional box (21–34° E, 8–19° S) trigger review. This is a heuristic, not a boundary check. Check suspected swaps against field records. Missing grades and ppm values require review. No imputation occurs. High grades within the physical range remain eligible. A pass cannot establish scientific accuracy.

The validated export includes only passing rows, strips surrounding spaces and uses standard column order. Original downloads are unmodified. Treat external CSVs as untrusted when opening in spreadsheet software.

## Engineering

React and TypeScript render the workspace. MapLibre uses a bundled regional relief layer derived from the [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) Terrarium dataset (Mapzen, SRTM, zoom 9, x 294–297, y 273–275). City labels are approximate. The background outside this extent is blank. An interactive 2D map is used when WebGL 2 is unavailable.

FastAPI delegates validation to rules.py. Each survey keeps original bytes, a working JSON snapshot and a revision. A conditional update and audit entry share one transaction. Conflicting edits require a refresh. Validation scans the whole survey after edits because an ID change can resolve a duplicate elsewhere. This design favors small batches. History is an application log, not tamper-proof storage.

## Build and test

Use Node 24 and Python 3.12. After installing requirements run

    npm ci
    npm run build
    python -m pip install pytest httpx playwright
    python -m pytest -q
    playwright install chromium

Run the server with a fresh disposable database and execute `python smoke.py` in a second terminal. Set CHROME to a compatible local browser executable if needed. The browser test checks rendered sample features, imports a survey, corrects a record, inspects history and checks both downloads. CI runs on pushes and pull requests.

## Boundaries

Single-user prototype. Keep it on localhost. No login, access isolation, automatic backups, undo, XLSX, live exploration data or ML scoring. Do not use confidential data. The terrain is illustrative. This project was developed with AI assistance.

## Version 0.2

Select ◆ USGS to explore 34 Zambian deposits, a curated subset of [USGS SIR 2010–5090–J, Table A1](https://pubs.usgs.gov/sir/2010/5090/j/sir2010-5090j_text.pdf#page=122). The deposit IDs, coordinates and pre-mining copper percentages in usgs.csv are historical deposit-level summaries. They never enter the assay population, correction workflow or validated export. Proximity alone does not establish mineralization.

Pick a reference location and radius to sort mapped samples by spherical distance. Search and status filters apply to the map and table. Quality, review queue, grade statistics and downloads cover the entire survey. At least eight valid percentage grades enable advisory screening outside Q1 − 1.5 IQR and Q3 + 1.5 IQR using inclusive quartiles. A zero IQR flags all departures from the common quartile. Review geological populations separately before interpreting these flags.

Run python check_ui.py on a disposable server after smoke.py. For PostgreSQL, run python verify_pg.py to compare ST_DWithin and ST_Distance results with local spherical calculations. GET /api/health shows database versions. Try /api/nearby?latitude=-12.8233&longitude=28.1908&km=25. The UI filters offline in the browser. PostgreSQL requires PostGIS installed and permission to initialize it.

See BENCHMARK.md for measured results. Run python benchmark.py only on a disposable server as it creates 63 surveys at default settings.

For read-only static hosting run VITE_DEMO=1 npm run build followed by python snapshot_demo.py and copy licenses into dist. Serve dist at the domain root. Only checked-in demo fixtures are included. Run npm run build again for the writable FastAPI edition. Keep the writable installation on localhost.

## Public demo

[Explore Strata](https://strata-copperbelt.edgytoffee17.chatgpt.site). To publish a fresh extracted release as Elyumusa/strata, authenticate with GitHub CLI and run ./publish.sh. This creates a public repository and pushes the source. The compiled interface, databases and local uploads are excluded.
