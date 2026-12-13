import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "archive"))
import archive  # noqa: E402
import catalog  # noqa: E402


def test_layer_base():
    assert archive.layer_base("https://h/rest/services/A/FeatureServer/0/query?where=1") == "https://h/rest/services/A/FeatureServer/0"
    assert archive.layer_base("https://h/a/MapServer/12?f=json") == "https://h/a/MapServer/12"
    assert archive.layer_base("https://h/file.zip") is None


def test_socrata_id():
    assert archive.socrata_id("https://datacatalog.cookcountyil.gov/resource/uzyt-m557.json?$limit=5") == \
        ("datacatalog.cookcountyil.gov", "uzyt-m557")


def test_groups_split_big_layers_and_skip_them_in_importers():
    g = archive.groups()
    assert "layer 1/6 MN" in g and "Franklin OH" in g and "MN local Ramsey" in g and any(x.startswith("socrata ") for x in g)
    assert "Ramsey" not in g   # run inside the MN local group


def test_terms_pick_longest_match():
    terms = {"arcgis.com": {"note": "a"}, "services2.arcgis.com/ziX": {"note": "b"}}
    assert catalog.terms_for("https://services2.arcgis.com/ziX/x", terms)["note"] == "b"
    assert catalog.terms_for("https://nowhere.example/x", terms)["note"] == "Not reviewed yet."


def test_purchase_rows_keep_paid_and_decode_home():
    import customers
    ref = "dakota|apple-valley.json|01-123".encode().hex()
    rows = list(customers.purchase_rows([
        {"id": "cs_1", "payment_status": "paid", "client_reference_id": ref, "livemode": True, "amount_total": 3900,
         "customer_details": {"email": "a@b.c", "name": "A"}, "line_items": {"data": [{"description": "Packet", "quantity": 1}]}},
        {"id": "cs_2", "payment_status": "unpaid"}]))
    assert len(rows) == 1 and rows[0]["home_county"] == "dakota" and rows[0]["home_pin"] == "01-123"
    assert rows[0]["products"] == "Packet"
    assert customers.unpack_home("zz")["home"] is None


def test_appeal_rule_files_are_sourced():
    import json
    from pathlib import Path
    for f in (Path(archive.__file__).parent / "appeal_rules").glob("*.json"):
        rows = archive.appeal_rows(json.loads(f.read_text()), f.stem)
        assert rows
        for r in rows:   # every fact has an official source, or says it is not published
            assert r["checked"] and (r["source"] or r["value"] == "not published"), (f.name, r)


def test_outcomes_never_guess():
    import customers
    rows = list(customers.outcome_rows(
        [{"session_id": "a", "home_county": "franklin-oh"}, {"session_id": "b", "home_county": "anoka"}],
        {"a": {"filed": "yes"}}, {}))
    assert rows[0]["state"] == "oh" and rows[0]["survey_due"] == "2027-04-14" and rows[0]["filed"] == "yes"
    assert rows[0]["tax_saved_dollars"] is None
    assert rows[1]["state"] == "mn" and rows[1]["status"] == "not answered" and rows[1]["survey_due"] is None


def test_funnel_links_purchase_to_check():
    import customers
    lk = [{"t": "2026-12-20T10:00:00Z", "home": "franklin-oh|columbus.json|1", "verdict": "over", "offer": True,
           "utm": {"utm_source": "google", "utm_term": "property tax appeal"}, "city": "X"},
          {"t": "2026-12-20T10:00:00Z", "home": "test|test.json|PING"}]
    pu = [{"session_id": "cs", "home": "franklin-oh|columbus.json|1", "home_county": "franklin-oh",
           "created": 1797760800 + 3600, "test": False, "metadata": "{}"}]
    rows = list(customers.funnel_rows(lk, pu))
    assert len(rows) == 1 and rows[0]["bought"] and rows[0]["search_term"] == "property tax appeal"
    assert "city" not in rows[0]


def test_ratio_ranking_within_state():
    rows = [{"state": "NY", "county": c, "jurisdiction": j, "year": 2025, "property_type": "residential",
             "median_ratio": m, "cod": 10.0, "prd": 1.0, "target_level": 1.0, "relative_level": m, "source": "x"}
            for c, j, m in (("A", "a1", 1.10), ("A", "a2", 1.20), ("B", "b1", 0.90))]
    out = archive.ratio_ranking(rows)
    assert [r["county"] for r in out] == ["A", "B"] and out[0]["relative_level"] == 1.15


def test_modiv_layout_never_keeps_ssn():
    import archive as a
    names = [n for n, _, _ in a.MODIV_LAYOUT]
    assert not any("social" in n or "ssn" in n or "mortgage" in n or "bank" in n for n in names)
    assert all(start + size - 1 <= 700 for _, start, size in a.MODIV_LAYOUT)
