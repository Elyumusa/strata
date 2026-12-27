import pytest
from fastapi.testclient import TestClient
import app
from mapping import parse
from rules import validate

row = dict(sample_id="A", latitude="-13", longitude="28", copper="1", unit="%")


@pytest.mark.parametrize(
    "field,value,status",
    [
        ("latitude", "nan", "Error"),
        ("latitude", "91", "Error"),
        ("longitude", "181", "Error"),
        ("longitude", "0", "Review"),
        ("unit", "mg", "Error"),
        ("unit", "ppm", "Valid"),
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
        assert len(records) == 113 and all(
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


def check(**values):
    return validate([{**row, **values}])[0]


def test_ppm_is_valid_and_keeps_its_recorded_value():
    r = check(copper="18000", unit="ppm")
    assert (r["status"], r["issues"], r["suggest"]) == ("Valid", [], {})
    assert r["values"]["copper"] == "18000" and r["values"]["unit"] == "ppm"
    assert r["measured"]["copper"] == pytest.approx(1.8)


def test_statistics_compare_ppm_and_percent_on_one_scale():
    rs = validate(
        [dict(row, sample_id=f"P{i}") for i in range(8)]
        + [dict(row, sample_id=f"M{i}", copper="10000", unit="ppm") for i in range(8)]
    )
    stats = app.analyze(rs)
    assert stats["n"] == 16 and stats["median"] == 1 and stats["count"] == 0


def test_tiny_ppm_among_percent_grades_needs_a_unit_check():
    mixed = validate(
        [row, dict(row, sample_id="B", copper="1.8", unit="ppm")]
    )
    assert mixed[0]["status"] == "Valid"
    assert mixed[1]["issues"] == ["Very low ppm in a mixed-unit survey. Check unit"]
    assert mixed[1]["suggest"] == {}
    assert check(copper="1.8", unit="ppm")["status"] == "Valid"


@pytest.mark.parametrize("value", ["<0.01", "< 0.01", " <0.01 "])
def test_below_detection_is_valid_and_marked(value):
    r = check(copper=value)
    assert r["status"] == "Valid" and r["censored"] == ["copper"]
    assert r["values"]["copper"] == value
    assert r["measured"]["copper"] == 0.005


@pytest.mark.parametrize("value", ["<", "<0", "<-1", "<nan", "<101", "<<1", ">10"])
def test_malformed_limits_are_errors(value):
    assert check(copper=value)["status"] == "Error"


def test_below_detection_works_for_other_elements():
    r = check(zinc_ppm="<5")
    assert r["status"] == "Valid" and r["censored"] == ["zinc_ppm"]
    assert r["measured"]["zinc_ppm"] == 2.5


@pytest.mark.parametrize(
    "values,suggest",
    [
        (dict(copper="-0.005"), dict(copper="<0.005")),
        (dict(copper="-5", unit="ppm"), dict(copper="<5")),
        (dict(copper="-999"), dict(copper="")),
        (dict(copper="-9999", unit="ppm"), dict(copper="")),
        (dict(zinc_ppm="-5"), dict(zinc_ppm="<5")),
        (dict(zinc_ppm="-999"), dict(zinc_ppm="")),
    ],
)
def test_negative_lab_codes_need_review_with_a_suggestion(values, suggest):
    r = check(**values)
    assert r["status"] == "Review" and r["suggest"] == suggest
    assert not set(suggest) & set(r["measured"])


def test_median_is_not_invented_when_most_grades_are_below_detection():
    rs = validate(
        [dict(row, sample_id=f"L{i}", copper="<0.01") for i in range(9)]
        + [dict(row, sample_id="H", copper="2")]
    )
    stats = app.analyze(rs)
    assert stats["median"] is None and stats["median_below"] == 0.01
    assert stats["censored"] == 9
    assert not any(r.get("anomaly") == "Low Cu" for r in rs)


def test_median_is_exact_when_it_sits_above_every_limit():
    rs = validate(
        [dict(row, sample_id="L", copper="<0.01")]
        + [dict(row, sample_id=f"H{i}", copper="2") for i in range(4)]
    )
    stats = app.analyze(rs)
    assert stats["median"] == 2 and stats["median_below"] is None


HEADER = "sample_id,latitude,longitude,copper,unit\n"


@pytest.fixture
def survey(tmp_path, monkeypatch):
    """Upload a CSV and return (client, url) for it."""
    monkeypatch.setenv("STRATA_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(app, "URL", None)
    with TestClient(app.app) as client:

        def upload(text):
            files = {"file": ("t.csv", (HEADER + text).encode())}
            return "/api/surveys/" + client.post("/api/surveys", files=files).json()

        yield client, upload


def accept(client, url, idx=0, revision=0, reason="Core lost, field book p. 12"):
    return client.post(
        f"{url}/{idx}/accept", json=dict(revision=revision, reason=reason)
    )


def exported(client, url):
    return client.get(url + "/csv/valid").text.splitlines()[1:]


def test_accepting_a_warning_exports_the_unchanged_row(survey):
    client, upload = survey
    url = upload("A1,-12.8,28.2,,%\nA2,-20,28.2,1.8,%\n")
    assert exported(client, url) == []
    d = accept(client, url).json()
    assert [r["status"] for r in d["rows"]] == ["Accepted", "Review"]
    assert d["rows"][0]["issues"] == ["Missing copper grade"]
    assert exported(client, url) == ["A1,-12.8,28.2,,%"]


def test_acceptance_is_recorded_in_history(survey):
    client, upload = survey
    url = upload("A1,-12.8,28.2,,%\n")
    event = accept(client, url).json()["history"][0]
    assert event["accepted"] == ["Missing copper grade"]
    assert event["reason"] == "Core lost, field book p. 12"
    assert event["before"] == event["after"]


@pytest.mark.parametrize(
    "line", ["A1,-12.8,28.2,136,%", "A1,-12.8,28.2,1,%", "A1,-20,28.2,136,%"]
)
def test_only_warnings_can_be_accepted(survey, line):
    client, upload = survey
    url = upload(line + "\n")
    assert accept(client, url).status_code == 422
    assert client.get(url).json()["revision"] == 0


def test_acceptance_needs_a_reason_and_current_revision(survey):
    client, upload = survey
    url = upload("A1,-12.8,28.2,,%\n")
    assert accept(client, url, reason="  ").status_code == 422
    assert accept(client, url, idx=9).status_code == 404
    assert accept(client, url, idx=-1).status_code == 404
    assert accept(client, url, revision=3).status_code == 409
    assert accept(client, url).status_code == 200
    assert accept(client, url).status_code == 409
    assert accept(client, url, revision=1).status_code == 422


def test_editing_an_accepted_row_cancels_the_acceptance(survey):
    client, upload = survey
    url = upload("A1,-20,28.2,1,%\n")
    accept(client, url)
    values = dict(sample_id="A1", latitude="-21", longitude="28.2", copper="1", unit="%")
    d = client.put(url + "/0", json=dict(revision=1, values=values, reason="Typo"))
    assert d.json()["rows"][0]["status"] == "Review"
    assert exported(client, url) == []


def test_acceptance_does_not_cover_a_later_error_or_new_warning(survey):
    client, upload = survey
    url = upload("A1,-20,28.2,1.8,ppm\nA2,-12.8,28.2,30,ppm\n")
    assert accept(client, url).json()["rows"][0]["status"] == "Accepted"
    values = dict(sample_id="A2", latitude="-12.8", longitude="28.2", copper="1", unit="%")
    d = client.put(url + "/1", json=dict(revision=1, values=values, reason="Unit"))
    assert d.json()["rows"][0]["status"] == "Review"


def test_accepted_grades_count_in_the_statistics(survey):
    client, upload = survey
    url = upload("A1,-20,28.2,3,%\nA2,-12.8,28.2,1,%\n")
    assert client.get(url).json()["stats"]["n"] == 1
    assert accept(client, url).json()["stats"]["n"] == 2
