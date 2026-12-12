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
