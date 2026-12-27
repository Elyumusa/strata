import httpx, spatial

with httpx.Client(trust_env=False, base_url="http://127.0.0.1:8765/api/") as c:
    h = c.get("health").raise_for_status().json()
    print(h)
    assert h["postgis"] and h["postgres"] and h["deposits"] == 34
    for km in (0.1, 10, 50, 200):
        rows = (
            c.get("nearby", params=dict(latitude=-12.8233, longitude=28.1908, km=km))
            .raise_for_status()
            .json()
        )
        assert rows == spatial.nearby(None, -12.8233, 28.1908, km)
        assert rows[0]["deposit_id"] == "92" and rows[0]["km"] == 0
    assert c.get("nearby?latitude=99&longitude=28&km=1").status_code == 422
    print("Spatial parity passed")
