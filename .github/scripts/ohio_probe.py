import io, re, sys, urllib.request, zipfile, csv
csv.field_size_limit(10**8)
BASE = "https://apps.franklincountyauditor.com/"
UA = {"User-Agent": "property-tax-checker data robot"}
def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()
def links(url):
    html = get(url).decode("utf8", "replace")
    return [BASE.rstrip("/") + h for h in re.findall(r'HREF="([^"]+)"', html, re.I) if not h.endswith("/..")]
yr = [l for l in links(BASE + "Outside_User_Files/2026/") if "Appraisal" in l][-1]
print("appraisal folder:", yr)
files = links(yr)
print("\n".join(files))
tab = [f for f in files if f.lower().endswith("tab-delimited.zip")][0]
z = zipfile.ZipFile(io.BytesIO(get(tab)))
for info in z.infolist():
    print("\n=====", info.filename, info.file_size)
    with z.open(info) as fh:
        text = io.TextIOWrapper(fh, encoding="latin-1")
        for i, line in enumerate(text):
            if i < 4:
                print(line.rstrip()[:3000])
            n = i
        print("rows:", n)
tax = [l for l in links(BASE + "Outside_User_Files/2026/") if "Tax" in l][-1]
print("\n\ntax folder:", tax)
print("\n".join(links(tax)))
print("\n\nParcel_CSV 2025:", "\n".join(links(BASE + "Parcel_CSV/2025/")))
cur = links(BASE + "GIS_Shapefiles/CurrentExtracts/")
pp = [c for c in cur if "Parcel_Polygons" in c][0]
z = zipfile.ZipFile(io.BytesIO(get(pp)))
print("\n", pp, [i.filename for i in z.infolist()])
import shapefile
names = [n for n in z.namelist() if n.lower().endswith(".shp")]
for shp in names:
    stem = shp[:-4]
    prj = [n for n in z.namelist() if n.lower() == (stem + ".prj").lower()]
    if prj: print("PRJ", z.read(prj[0])[:400])
    r = shapefile.Reader(shp=io.BytesIO(z.read(shp)), dbf=io.BytesIO(z.read(stem + ".dbf")), shx=io.BytesIO(z.read(stem + ".shx")))
    print(shp, len(r), [f[0] for f in r.fields[1:]])
    for i in range(3):
        print(r.record(i).as_dict(), r.shape(i).points[:2])
