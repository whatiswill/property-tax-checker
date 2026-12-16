"""Local tax rates for homes whose public file has no tax amount.

The site's "about $X a year" line is the gap above similar homes times the home's tax rate (tax / market value). Where a
county publishes each home's bill, that bill sets the rate. Elsewhere a rate from tax_rates.json stands in: the rate a
dollar of market value is taxed at in that town or county, from the official rate tables (sources inside the file).
Town rates come first, then the county's, then build_data's statewide stand-in.
"""
import json
import re
from pathlib import Path

RATES_FILE = Path(__file__).parent / "tax_rates.json"


def load() -> dict:
    return json.loads(RATES_FILE.read_text()) if RATES_FILE.exists() else {"county": {}, "town": {}}


def base(city: str) -> str:
    """'Boston (02127)' -> 'boston'; 'Fayetteville (28314)' -> 'fayetteville'."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", str(city or "")).strip().lower()


def rate_for(rates: dict, county_slug: str, city: str):
    """The rate for a home in this county and city, or None when the table has none."""
    town = rates.get("town", {}).get(county_slug, {})
    return town.get(base(city)) or rates.get("county", {}).get(county_slug)
