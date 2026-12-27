# Local API benchmark

{'postgres': '17.12 (Debian 17.12-0+deb13u1)', 'postgis': '3.5.2', 'deposits': 34}

Single client, loopback HTTP, one warm-up and 20 measured runs per size. Includes transfer, excludes client parsing and browser rendering. Nearest-rank p95. Synthetic data only.

| Rows | Operation | Median ms | p95 ms |
|---:|---|---:|---:|
| 120 | import | 6.31 | 7.66 |
| 120 | validate + read | 8.34 | 12.41 |
| 120 | correct | 14.83 | 20.48 |
| 120 | export | 6.22 | 8.42 |
| 1000 | import | 11.30 | 15.65 |
| 1000 | validate + read | 28.96 | 55.85 |
| 1000 | correct | 39.68 | 68.89 |
| 1000 | export | 11.51 | 38.37 |
| 5000 | import | 30.96 | 40.32 |
| 5000 | validate + read | 132.04 | 160.60 |
| 5000 | correct | 179.63 | 242.08 |
| 5000 | export | 31.65 | 62.50 |
