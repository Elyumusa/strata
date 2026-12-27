import pytest
from fastapi.testclient import TestClient
import app
from rules import validate, parse

row = dict(sample_id="A", latitude="-13", longitude="28", copper="1", unit="%")


@pytest.mark.parametrize(
    "field,value,status",
    [
        ("latitude", "nan", "Error"),
        ("latitude", "91", "Error"),
        ("longitude", "181", "Error"),
        ("longitude", "0", "Review"),
        ("unit", "mg", "Error"),
        ("unit", "ppm", "Review"),
        ("copper", "-2", "Error"),
        ("copper", "inf", "Error"),
        ("copper", "", "Review"),
        ("copper", "0", "Valid"),
        ("copper", "100", "Valid"),
        ("copper", "101", "Error"),
        ("sample_id", "", "Error"),
        ("sample_id", "=SUM", "Error"),
    ],
)
def test_rules(field, value, status):
    assert validate([{**row, field: value}])[0]["status"] == status


def test_pairs():
    assert all(
        r["status"] == "Error" for r in validate([row, dict(row, sample_id="a")])
    )
    assert validate([dict(row, latitude="28", longitude="-13")])[0]["suggest"] == dict(
        latitude="-13", longitude="28"
    )
    assert (
        validate([dict(row, unit="ppm", copper="18000")])[0]["suggest"]["copper"]
        == "1.8"
    )


def test_api(tmp_path, monkeypatch):
    monkeypatch.setenv("STRATA_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(app, "URL", None)
    with TestClient(app.app) as client:
        root = "/api/surveys"
        assert (
            client.post(root, files={"file": ("test.csv", b"invalid")}).status_code
            == 422
        )
        raw = (app.ROOT / "demo.csv").read_bytes()
        url = root + "/" + client.post(root, files={"file": ("test.csv", raw)}).json()
        d = client.get(url).json()
        edit = dict(
            revision=0,
            values=dict(d["rows"][4]["values"], copper="1.36"),
            reason="Test",
        )
        assert (
            client.put(url + "/4", json=edit).json()["history"][0]["before"]["copper"]
            == "136"
        )
        assert client.put(url + "/4", json=edit).status_code == 409
        assert client.get(url + "/csv/original").content == raw
        records = parse(client.get(url + "/csv/valid").content)
        assert len(records) == 104 and all(
            r["status"] == "Valid" for r in validate(records)
        )


def test_anomaly():
    from rules import analyze

    for n in [7, 8, 32]:
        rs = validate(
            [
                dict(row, sample_id=str(i), copper="50" if i == 0 else "1")
                for i in range(n)
            ]
            + [dict(row, copper="200")]
        )
        assert analyze(rs)["count"] == int(n >= 8)
        assert not rs[-1].get("anomaly")


@pytest.mark.parametrize(
    "v,valid",
    [("", True), ("0", True), ("1000001", False), ("-1", False), ("NaN", False)],
)
def test_optional_ppm(v, valid):
    data = parse(
        f"sample_id,latitude,longitude,copper,unit,zinc_ppm\nABC,-13,28,1,%,{v}".encode()
    )
    assert (validate(data)[0]["status"] == "Valid") == valid


def test_repeated_field():
    with pytest.raises(ValueError):
        parse(b"sample_id,latitude,longitude,copper,unit,zinc_ppm,zinc_ppm\n")
