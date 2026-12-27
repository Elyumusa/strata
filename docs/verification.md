# Strata v0.3 verification

Local checks run on 27 December 2026. These are distinct from hosted GitHub Actions results. The previous v0.2 record follows below.

- Production and static builds passed TypeScript and Vite compilation.
- Python validation and API tests passed, including malformed optional grades, blanks, zeros, repeated fields and export round trips.
- Node checks passed for DBSCAN border points and noise, polygon interiors and holes, cell aggregation, overlapping intervals, invalid depths and conflicting collars.
- Both browser runs below exercised imports, corrections, exports, the USGS layer and advisory outliers. Explore checks switched elements, filtered by rock type, changed cluster radius and cell size, selected a collar, checked missing grades, rejected malformed input and checked narrow-screen layout.

```text
23 passed, 2 warnings in 0.40s
{"sqlite":"3.55.0","deposits":34}
OK
USGS passed
Geography passed 29
Outlier filter passed
Lithology and element checks passed
DBSCAN passed 3 clusters
Grade heatmap passed 36
Drillhole logs passed
Drillhole sizing, layout and session checks passed
{"postgres":"17.12 (Debian 17.12-0+deb13u1)","postgis":"3.5.2","deposits":34}
{'postgres': '17.12 (Debian 17.12-0+deb13u1)', 'postgis': '3.5.2', 'deposits': 34}
Spatial parity passed
OK
USGS passed
Geography passed 29
Outlier filter passed
Lithology and element checks passed
DBSCAN passed 3 clusters
Grade heatmap passed 36
Drillhole logs passed
Drillhole sizing, layout and session checks passed

```

# Verification record

Run on 27 December 2026 for the v0.2 application at `677bf21`. This is a local execution record. GitHub Actions runs independently on pushes and pull requests.

| Check | What a pass means |
| --- | --- |
| Production build | TypeScript checks, Vite build and MapLibre worker packaging succeeded. |
| pytest | IDs, coordinate ranges, units, grades, duplicates, swaps, stale edits, original file preservation, validated exports and IQR behavior passed. |
| smoke.py | Chromium rendered markers, imported a CSV, corrected a record, checked history and compared the original and validated downloads. |
| check_ui.py | All 34 USGS markers appeared. Deposit 92 showed 2.17% Cu. A 25 km search returned 29 synthetic samples and the correct nearest row. A constructed high outlier was isolated. |
| verify_pg.py | PostGIS agreed with the local spherical calculation at 0.1, 10, 50 and 200 km. Invalid latitude returned HTTP 422. |

## Captured output

### Python 3.12

```
.................                                                        [100%]
=============================== warnings summary ===============================
anyio/pytest_plugin.py:14
anyio/pytest_plugin.py:14: PytestRemovedIn10Warning: _pytest.python.CallSpec2 has been renamed to CallSpec.
  The CallSpec2 alias will be removed in pytest 10.
  Update imports to use CallSpec instead.
  See https://docs.pytest.org/en/stable/deprecations.html#callspec2-renamed
    from _pytest.python import CallSpec2

fastapi/testclient.py:1
fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
17 passed, 2 warnings in 0.43s

```

### SQLite browser run

```
{"sqlite":"3.55.0","deposits":34}
OK
USGS passed
Geography passed 29
Outlier filter passed

```

### PostgreSQL and PostGIS server and browser run

```
{"postgres":"17.12 (Debian 17.12-0+deb13u1)","postgis":"3.5.2","deposits":34}
{'postgres': '17.12 (Debian 17.12-0+deb13u1)', 'postgis': '3.5.2', 'deposits': 34}
Spatial parity passed
OK
USGS passed
Geography passed 29
Outlier filter passed
```

The warnings concern dependency deprecations. They did not fail tests. The live PostgreSQL process ran directly on Linux. The Compose configuration uses a different version pair and was not run locally. See [installation and test commands](../README.md#run-the-tests).
