# Engineering decisions

## Keep the uploaded file and the working data separate

The API stores the original bytes as Base64 and parses the survey into a JSON snapshot. A correction updates that snapshot and appends its reason and before/after values in the same transaction. A conditional revision check rejects competing edits with HTTP 409. Reload before retrying. This preserves the source at the cost of additional storage and full-snapshot writes. The audit log has no cryptographic tamper protection or verified user identity.

## Validate the whole survey after an edit

Changing one ID can resolve a duplicate in another row. Running the same rules across all rows prevents stale results. The 5,000-row cap bounds this cost. At that size, median correction latency was 179.63 ms in the [single-client benchmark](../BENCHMARK.md). Larger workloads need a new benchmark before changing the cap.

## Separate validity from statistical screening

A valid grade can still be unusual. With at least eight valid percentage grades, Strata uses inclusive quartiles and flags observations outside Q1 − 1.5 × IQR through Q3 + 1.5 × IQR. A zero IQR flags any departure from the common quartile. Screening does not change export eligibility. Mixed geological populations can distort these limits.

## Use two spatial paths

The browser calculates spherical distances to a selected deposit and orders samples locally. The nearby API queries indexed PostGIS geography points when PostgreSQL is configured. SQLite mode uses the Python spherical calculation. Tests compare both implementations against the same four radii. The map uses MapLibre with a 2D fallback. Coordinates are approximate for regional review.

## Keep the public demo read-only

The static build contains only checked-in fixtures. It has no connection to local uploads or audit history. The writable API has no authentication, so the local server binds to loopback. A shared deployment would need authentication, access isolation, backups, and operational monitoring.
