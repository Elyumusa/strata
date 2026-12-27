# Engineering decisions

## Keep the uploaded file and the working data separate

The API stores the original bytes as Base64 and parses the survey into a JSON snapshot. A correction updates that snapshot and appends its reason and before/after values in the same transaction. A conditional revision check rejects competing edits with HTTP 409. Reload before retrying. This preserves the source at the cost of additional storage and full-snapshot writes. The audit log has no cryptographic tamper protection or verified user identity.

## Validate the whole survey after an edit

Changing one ID can resolve a duplicate in another row. Running the same rules across all rows prevents stale results. The 5,000-row cap bounds this cost. At that size, median correction latency was 179.63 ms in the [single-client benchmark](../BENCHMARK.md). Larger workloads need a new benchmark before changing the cap.

## Separate validity from statistical screening

A valid grade can still be unusual. With at least eight usable grades, Strata uses inclusive quartiles and flags observations outside Q1 − 1.5 × IQR through Q3 + 1.5 × IQR. A zero IQR flags any departure from the common quartile. Screening does not change export eligibility. Mixed geological populations can distort these limits.

## Use two spatial paths

The browser calculates spherical distances to a selected deposit and orders samples locally. The nearby API queries indexed PostGIS geography points when PostgreSQL is configured. SQLite mode uses the Python spherical calculation. Tests compare both implementations against the same four radii. The map uses MapLibre with a 2D fallback. Coordinates are approximate for regional review.

## Keep the public demo read-only

The static build contains only checked-in fixtures. It has no connection to local uploads or audit history. The writable API has no authentication, so the local server binds to loopback. A shared deployment would need authentication, access isolation, backups, and operational monitoring.

## v0.3 exploration

Grade maps use the valid population for each element. Filtering by rock unit uses even–odd point-in-polygon membership and does not change the validated export. Polygon topology, coordinate provenance and geological interpretation remain the survey owner's responsibility.

DBSCAN uses three-dimensional chord distance on a sphere of radius 6,371.0088 km, with a geographic grid to narrow candidate searches in the validated region. Minimum points includes the point itself. IDs can change with the filtered population or row order. High sampling density can reflect field design alone.

Heatmap bins use a fixed Mercator grid anchored at the equator and prime meridian. One unit is 0.01 projected degrees, roughly 1.08 km in this region. Cells show arithmetic means without interpolation, weighting or uncertainty estimates. Changing grid size changes aggregation. Compare counts before interpreting differences.

The drillhole viewer renders one-dimensional measured depths. Missing intervals are gaps, unassayed intervals have no grade bar, and zero is a measured value. Grade bars scale independently per hole. The model lacks survey angles and cannot infer true thickness.

## Keep the lab's value and convert a copy

A ppm result is correct data, so it passes. `measure` in `rules.py` returns a separate number for statistics and maps, with copper in %. The recorded text is never rewritten. The cost is that one export can hold two units.

## Treat below detection as a measurement

`<0.01` says the grade is somewhere between 0 and 0.01. Rejecting it, or dropping it, would remove low grades and push averages up. Half the limit stands in for it in statistics and maps. This is a common convention and a crude one. When the survey median falls at or under the highest limit, Strata reports it as below that limit because the exact number would come from the substitution. Below-detection samples are never flagged as outliers. A negative number is ambiguous, so a person confirms the suggested limit.

## Derive acceptance from history

An acceptance is an event in the edit log that lists the warnings the person saw. No separate flag is stored. The status is recomputed each time from the row's latest event. An edit cancels it, and a new warning is not covered by an old acceptance. Errors always win. Existing databases need no migration.

## Suggest column matches and let a person confirm

A wrong match can turn 1.8% into 1.8 ppm without any visible error. `mapping.py` therefore suggests a match only when one header fits, and imports without asking only when every name is already standard. Unknown words in a header block a suggestion because they can change the meaning, as in acid-soluble copper. The unit in a header overrules a conflicting choice.

Matches use column positions because lab files can repeat a header. The match is saved as revision 0 in the edit log, so provenance starts at import and needs no new table. Extra columns travel with each sample unchecked. This makes every correction rewrite a larger snapshot. A file with 60 columns and 5,000 rows took about 0.4 seconds to read in a local test.
