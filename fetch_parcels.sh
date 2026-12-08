#!/usr/bin/env bash
# Download the Metro Regional Parcel Dataset (GeoPackage) from the Minnesota Geospatial Commons.
# Tries the known download paths in order; prints what it finds so a failed run says why.
set -uo pipefail
out=${1:-parcels.gpkg}
urls=(
  "${PARCELS_URL:-}"
  https://resources.gisdata.mn.gov/pub/gdrs/data/pub/us_mn_state_metrogis/plan_regional_parcels/gpkg_plan_regional_parcels.zip
  https://resources.gisdata.mn.gov/pub/gdrs/data/pub/us_mn_state_metrogis/plan_regional_parcels_2025/gpkg_plan_regional_parcels_2025.zip
  https://resources.gisdata.mn.gov/pub/gdrs/data/pub/us_mn_state_metrogis/plan_regional_parcels_2024/gpkg_plan_regional_parcels_2024.zip
)
for u in "${urls[@]}"; do
  [ -z "$u" ] && continue
  echo "Trying $u"
  if curl -fsSL --retry 3 -m 900 -o parcels.zip "$u"; then
    unzip -o -q parcels.zip -d parcels_unzipped && f=$(find parcels_unzipped -name '*.gpkg' | head -1)
    if [ -n "${f:-}" ]; then mv "$f" "$out"; echo "Got $(du -h "$out" | cut -f1) from $u"; exit 0; fi
  fi
done
echo "No download worked. Datasets the Commons lists for 'regional parcel':"
curl -fsSL -m 60 "https://gis.data.mn.gov/api/search/v1/collections/all/items?q=regional%20parcel&limit=20" \
  | python3 -c "import sys,json;[print(f['properties'].get('title'),'|',f['properties'].get('url')) for f in json.load(sys.stdin).get('features',[])]" || true
exit 1
