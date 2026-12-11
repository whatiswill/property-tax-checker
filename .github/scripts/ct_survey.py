"""Connecticut's statewide parcel layer: what each town's rows hold (value year, home size, addresses). No owner fields are requested."""
import json, sys, urllib.parse, urllib.request

URL = "https://services3.arcgis.com/3FL1kr7L4LvwA2Kb/ArcGIS/rest/services/Connecticut_CAMA_and_Parcel_Layer/FeatureServer/0/query"
FIELDS = ("Town_Name,Property_City,Location,Location_1,Unit_Type,ZIP_CODE,Property_Zip,Parcel_ID,CAMA_Link,Assessed_Total,"
          "Pre_Yr_Assessed_Total,Appraised_Land,Appraised_Building,Appraised_Outbuilding,Valuation_Year,State_Use,"
          "State_Use_Description,Model,Occupancy,Living_Area,Effective_Area,Sale_Price,Sale_Date,AYB,EYB,CAMA_Collection_Year")


def get(params):
    data = urllib.parse.urlencode({**params, "f": "json"}).encode()
    with urllib.request.urlopen(urllib.request.Request(URL, data=data, headers={"User-Agent": "property-tax-checker data robot"}), timeout=300) as r:
        return json.load(r)


def stats(where, group, extra=()):
    out = [{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}, *extra]
    d = get({"where": where, "groupByFieldsForStatistics": group, "outStatistics": json.dumps(out)})
    if "error" in d:
        print("  ERROR", json.dumps(d["error"])[:300])
    return [f["attributes"] for f in d.get("features", [])]


def table(title, rows, limit=400):
    print("\n==", title, len(rows))
    for r in rows[:limit]:
        print("  ", json.dumps(r, default=str))
    sys.stdout.flush()


try:
    table("all rows by town", sorted(stats("1=1", "Town_Name"), key=lambda r: str(r.get("Town_Name"))))
    homes = "Living_Area > 300 AND Assessed_Total > 20000"
    table("rows with home size by town and valuation year",
          sorted(stats(homes, "Town_Name,Valuation_Year,CAMA_Collection_Year"), key=lambda r: str(r.get("Town_Name"))))
    table("with size, by state use", sorted(stats(homes, "State_Use,State_Use_Description"), key=lambda r: -r["n"]), 80)
    table("with size, by occupancy", sorted(stats(homes, "Occupancy"), key=lambda r: -r["n"]), 30)
    table("with size, by model", sorted(stats(homes, "Model"), key=lambda r: -r["n"]), 30)
    table("with size and a year built, by town", sorted(stats(homes + " AND AYB > 1600", "Town_Name"), key=lambda r: str(r.get("Town_Name"))))
    table("with size and appraised building, by town", sorted(stats(homes + " AND Appraised_Building > 0", "Town_Name"), key=lambda r: str(r.get("Town_Name"))))
    table("with size and sale price over 10000, by town", sorted(stats(homes + " AND Sale_Price > 10000", "Town_Name"), key=lambda r: str(r.get("Town_Name"))))
except Exception as e:
    print("FAILED", repr(e)[:300])
for town in ("Hartford", "New Haven", "West Hartford", "Manchester", "Avon", "Groton", "Stamford", "Guilford"):
    try:
        d = get({"where": f"Town_Name = '{town}' AND Living_Area > 300", "outFields": FIELDS, "returnGeometry": "false",
                 "returnCentroid": "true", "outSR": 4326, "resultRecordCount": 4, "resultOffset": 700})
        print("\n== sample", town, json.dumps(d.get("error"))[:200] if "error" in d else "")
        for f in d.get("features", []):
            print("  ", json.dumps({**f["attributes"], "centroid": f.get("centroid")}, default=str))
    except Exception as e:
        print("FAILED", town, repr(e)[:300])
    sys.stdout.flush()
