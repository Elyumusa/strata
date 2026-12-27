"""Run only on a disposable local database. Each iteration creates a survey."""

import statistics, time, httpx, csv, io, math, os


def measure(client, n, runs):
    data = (
        "sample_id,latitude,longitude,copper,unit\n"
        + "".join(f"B{i},-12.{i:04},28.{i:04},{(i%400)/100},%\n" for i in range(n))
    ).encode()
    times = {op: [] for op in ("import", "validate + read", "correct", "export")}

    def call(op, method, path, **kw):
        start = time.perf_counter()
        r = client.request(method, path, **kw).raise_for_status()
        if iteration:
            times[op].append((time.perf_counter() - start) * 1000)
        return r

    for iteration in range(runs + 1):
        path = (
            "surveys/"
            + call(
                "import", "POST", "surveys", files={"file": ("bench.csv", data)}
            ).json()
        )
        d = call("validate + read", "GET", path).json()
        assert d["stats"]["n"] == n
        values = dict(d["rows"][0]["values"], copper="1.99")
        assert (
            call(
                "correct",
                "PUT",
                path + "/0",
                json=dict(revision=0, values=values, reason="benchmark"),
            ).json()["revision"]
            == 1
        )
        export = call("export", "GET", path + "/csv/valid")
        rows = list(csv.DictReader(io.StringIO(export.text)))
        assert len(rows) == n and rows[0]["copper"] == "1.99"
    for op, t in times.items():
        print(
            f"| {n} | {op} | {statistics.median(t):.2f} | {sorted(t)[math.ceil(.95*runs)-1]:.2f} |",
            flush=True,
        )


if __name__ == "__main__":
    runs = int(os.getenv("RUNS", "20"))
    with httpx.Client(
        base_url="http://127.0.0.1:8765/api/", trust_env=False, timeout=30
    ) as c:
        print("# Local API benchmark\n")
        print(c.get("health").raise_for_status().json())
        print(
            f"\nSingle client, loopback HTTP, one warm-up and {runs} measured runs per size. Includes transfer, excludes client parsing and browser rendering. Nearest-rank p95. Synthetic data only.\n"
        )
        print("| Rows | Operation | Median ms | p95 ms |\n|---:|---|---:|---:|")
        for n in (120, 1000, 5000):
            measure(c, n, runs)
