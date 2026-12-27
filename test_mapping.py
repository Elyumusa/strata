import json

import pytest
from fastapi.testclient import TestClient

import app
from mapping import header_unit, parse, suggest

LAB = (
    "SAMPLE,HOLE_ID,FROM,TO,Cu_ppm,Co_ppm,Au_ppb,Comment\n"
    'KB1,DD001,100,101,18000,240,<5,"Vein, oxidised"\n'
    "KB2,DD001,101,102,<20,<5,7,\n"
)
LAB_MAP = dict(columns=dict(sample_id=0, copper=4, cobalt_ppm=5), unit="ppm")


@pytest.mark.parametrize(
    "header,unit",
    [
        ("Cu_ppm", "ppm"),
        ("Cu (mg/kg)", "ppm"),
        ("Cu g/t", "ppm"),
        ("Cu%", "%"),
        ("Cu_pct", "%"),
        ("Cu wt%", "%"),
        ("Au_ppb", "ppb"),
        ("Cu", None),
        ("copper", None),
    ],
)
def test_header_unit(header, unit):
    assert header_unit(header) == unit


def test_suggests_matches_for_a_lab_file():
    headers = LAB.splitlines()[0].split(",")
    assert suggest(headers) == LAB_MAP


@pytest.mark.parametrize(
    "headers,columns,unit",
    [
        (["SampleID", "Lat", "Long", "Cu %"],
         dict(sample_id=0, latitude=1, longitude=2, copper=3), "%"),
        (["Sample No.", "Latitude (WGS84)", "Longitude (WGS84)", "Cu", "Units"],
         dict(sample_id=0, latitude=1, longitude=2, copper=3, unit=4), None),
        (["sample", "Cu_ppm_ICP"], dict(sample_id=0, copper=1), "ppm"),
    ],
)
def test_suggests_common_spellings(headers, columns, unit):
    assert suggest(headers) == dict(columns=columns, unit=unit)


@pytest.mark.parametrize(
    "headers",
    [
        ["Cu_ppm", "Cu_pct"],  # two candidates: a person must choose
        ["Cu_ppb"],  # unsupported unit
        ["Cu_AS_pct"],  # acid-soluble copper is not total copper
        ["Cu_ppm_flag"],
        ["Customer"],
    ],
)
def test_does_not_guess_copper(headers):
    assert "copper" not in suggest(headers)["columns"]


def test_does_not_match_metres_or_a_lone_coordinate():
    assert suggest(["Easting", "Northing", "Lat"])["columns"] == {}


def test_mapping_keeps_values_and_every_extra_column():
    rows = parse(LAB.encode(), LAB_MAP)
    assert rows[0] == {
        "sample_id": "KB1",
        "copper": "18000",
        "unit": "ppm",
        "cobalt_ppm": "240",
        "HOLE_ID": "DD001",
        "FROM": "100",
        "TO": "101",
        "Au_ppb": "<5",
        "Comment": "Vein, oxidised",
    }


def test_extra_columns_never_overwrite_mapped_or_repeated_ones():
    raw = b"SAMPLE,Cu_ppm,copper,unit,Note,note,\nA,5,OLD,m,x,y,z\n"
    row = parse(raw, dict(columns=dict(sample_id=0, copper=1), unit="ppm"))[0]
    assert row["copper"] == "5" and row["unit"] == "ppm"
    extras = list(row.values())[3:]
    assert extras == ["OLD", "m", "x", "y", "z"]
    names = [k.lower() for k in row]
    assert len(set(names)) == len(names) and all(names)


def test_extra_columns_may_hold_long_text_but_mapped_ones_may_not():
    text = "c" * 500
    m = dict(columns=dict(sample_id=0, copper=1), unit="%")
    assert parse(f"S,Cu,Note\nA,1,{text}\n".encode(), m)[0]["Note"] == text
    with pytest.raises(ValueError):
        parse(f"S,Cu,Note\n{text},1,\n".encode(), m)


@pytest.mark.parametrize(
    "mapping",
    [
        dict(columns=dict(copper=4), unit="ppm"),  # no sample ID
        dict(columns=dict(sample_id=0), unit="ppm"),  # no copper
        dict(columns=dict(sample_id=0, copper=4), unit=None),  # no unit
        dict(columns=dict(sample_id=0, copper=4, unit=1), unit="ppm"),  # two units
        dict(columns=dict(sample_id=0, copper=4), unit="ppb"),
        dict(columns=dict(sample_id=0, copper=0), unit="ppm"),  # one column twice
        dict(columns=dict(sample_id=0, copper=99), unit="ppm"),
        dict(columns=dict(sample_id=0, copper=-1), unit="ppm"),
        dict(columns=dict(sample_id=0, copper=4, gold=6), unit="ppm"),
        dict(columns=dict(sample_id=0, copper=4, latitude=2), unit="ppm"),
        dict(columns=dict(sample_id=0, copper=4), unit="%"),  # header says ppm
        dict(columns=dict(sample_id=0, copper=6), unit="ppm"),  # header says ppb
        dict(columns=dict(sample_id=0, copper=4, zinc_ppm=6), unit="ppm"),
    ],
)
def test_unsafe_mappings_are_refused(mapping):
    with pytest.raises(ValueError):
        parse(LAB.encode(), mapping)


def test_standard_headers_need_no_mapping_and_keep_extras():
    raw = b"HOLE_ID,sample_id,latitude,longitude,copper,unit\nDD1,A,-12.8,28.2,1,%\n"
    assert parse(raw)[0]["HOLE_ID"] == "DD1"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("STRATA_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(app, "URL", None)
    with TestClient(app.app) as c:
        yield c


def send(client, raw, mapping=None, path="surveys"):
    data = {} if mapping is None else {"mapping": json.dumps(mapping)}
    raw = raw if isinstance(raw, bytes) else raw.encode()
    return client.post("/api/" + path, files={"file": ("lab.csv", raw)}, data=data)


def test_columns_endpoint_previews_without_saving(client):
    before = len(client.get("/api/surveys").json())
    d = send(client, LAB, path="columns").json()
    assert d["headers"][4] == "Cu_ppm" and d["samples"][0][0] == "KB1"
    assert d["suggested"] == LAB_MAP and d["ready"] is False
    assert d["units"][4] == "ppm" and d["units"][6] == "ppb"
    assert len(client.get("/api/surveys").json()) == before


def test_standard_file_is_ready_but_an_unconfirmed_match_is_not(client):
    raw = "sample_id,latitude,longitude,copper,unit{}\nA,-12.8,28.2,1,%{}\n"
    assert send(client, raw.format("", ""), path="columns").json()["ready"]
    assert send(client, raw.format(",hole", ",D"), path="columns").json()["ready"]
    d = send(client, raw.format(",Co_ppm", ",5"), path="columns").json()
    assert not d["ready"] and d["suggested"]["columns"]["cobalt_ppm"] == 5


def test_lab_file_without_coordinates_loads_and_exports(client):
    url = "/api/surveys/" + send(client, LAB, LAB_MAP).json()
    d = client.get(url).json()
    assert [r["status"] for r in d["rows"]] == ["Valid", "Valid"]
    assert d["rows"][0]["point"] is None
    assert d["rows"][1]["censored"] == ["copper", "cobalt_ppm"]
    assert client.get(url + "/csv/original").content == LAB.encode()
    lines = client.get(url + "/csv/valid").text.splitlines()
    assert lines[0] == "sample_id,copper,unit,cobalt_ppm,HOLE_ID,FROM,TO,Au_ppb,Comment"
    assert lines[1] == 'KB1,18000,ppm,240,DD001,100,101,<5,"Vein, oxidised"'


def test_history_records_how_columns_were_matched(client):
    url = "/api/surveys/" + send(client, LAB, LAB_MAP).json()
    event = client.get(url).json()["history"][-1]
    assert event["mapping"] == dict(sample_id="SAMPLE", copper="Cu_ppm", cobalt_ppm="Co_ppm")
    assert event["unit"] == "ppm"
    assert event["kept"] == ["HOLE_ID", "FROM", "TO", "Au_ppb", "Comment"]


def test_mapped_survey_can_be_corrected_with_long_extras(client):
    raw = f"S,Cu_pct,Note\nA,136,{'n' * 300}\n"
    m = dict(columns=dict(sample_id=0, copper=1), unit="%")
    url = "/api/surveys/" + send(client, raw, m).json()
    values = dict(client.get(url).json()["rows"][0]["values"], copper="1.36")
    r = client.put(url + "/0", json=dict(revision=0, values=values, reason="Decimal"))
    assert r.status_code == 200 and r.json()["rows"][0]["status"] == "Valid"
    assert len(r.json()["history"]) == 2


@pytest.mark.parametrize("mapping", ["{", "[]", '{"columns": {"sample_id": "x"}}', '{"columns":{"sample_id":true}}'])
def test_malformed_mapping_is_refused(client, mapping):
    r = client.post(
        "/api/surveys", files={"file": ("a.csv", LAB)}, data={"mapping": mapping}
    )
    assert r.status_code == 422


def test_unreadable_files_get_a_plain_message(client):
    r = send(client, b"PK\x03\x04\xff\xfe", path="columns")
    assert r.status_code == 422 and "CSV" in r.json()["detail"]
