# Archive progress log

Counts, places and roadblocks only (this repo is public; no records, names or customer data here).

| # | Dataset | Covered | Left | Roadblocks |
|---|---|---|---|---|
| 1 | Appeal rules | all 50 states + DC (85 records: 47 state-level, 38 county/city: Municipality of Anchorage AK, Maricopa County AZ, Los Angeles County CA, San Diego County CA, Orange County CA, District of Columbia DC, New Castle County DE, Miami-Dade County FL, Palm Beach County FL, Fulton County GA, City and County of Honolulu HI, Cook County IL, Jefferson County KY, Orleans Parish LA, Boston MA, Detroit MI, Hennepin County MN, Wake County NC, Santa Fe County NM, New York City NY, Franklin County OH, Cuyahoga County OH, Summit County OH, Stark County OH, Lucas County OH, Oklahoma County OK, Philadelphia PA, Allegheny County PA, Providence RI, Richland County SC, Harris County TX, Dallas County TX, Bexar County TX, Tarrant County TX, Travis County TX, Salt Lake County UT, King County WA, Laramie County WY); 971 facts, 488 marked "not published" | county/city records for the rest; fill "not published" gaps as pages turn up | some state and county pages give no deadlines or fees (left blank); Mecklenburg NC appeal page redirects to a portal with no rules |
| 2 | Customer outcomes | table built daily (one row per purchase, private); survey drafted in archive/outcomes/survey.md, not sent | first real sale; survey send waits for Will's yes | none (0 real purchases so far) |
| 3 | Verified sales (arm's-length) | STORED: Florida state sale files (all 67 counties, qualification codes), New Jersey SR1A deed sales 2020-2027 (1.45M sales, 40 fields, usability codes) + MOD IV assessment rolls 2021-2026 (all 21 counties, 75 fields, last sale per parcel), Connecticut 1.19M sales (non-use codes), NYC and Cook County sales tables (Cook 583k validated sales, NYC 450k rolling sales), Norfolk VA, Riverside CA and other open-data sales tables | Minnesota eCRV, New York State outside NYC, other states | Cook's archived 'experimental comparables' table (94M model pairs, not sales) left out: too big for one job; Minnesota: request sent to MN Revenue Dec 12 (waiting for reply); New York State outside NYC: sales files sit behind the state's municipal data portal login (officials only), no public download; a FOIL request would need Will |
| 4 | Assessment quality studies | STORED: published studies for TX (2021-2025), KS (2015-2025), NC, WV, AR, TN, MD, WA, ID, IN (2025 studies for 89 of 92 counties incl. Marion in parts; Hamilton and Lake parts plus 2021-2024 files read from county pages; St. Joseph 2025 not posted, 2026 for the 45 posted so far); combined table + within-state county ranking for Texas (111 districts, 2025) and New York (2025; no county sits above its stated level, so NY is ranked mainly for spread) | Minnesota (report server has no export link), parse PDF studies into the ranking | Ohio and Massachusetts publish no statewide ratio figures |
| 5 | Funnel data | built daily (private): every check and purchase with county, result shown, traffic source, search term, bought within 30 days | none | none |
| 6 | Source licence terms | STORED: about 1,100 sources' own licence / access notes (map layers and open-data tables), restricted ones flagged | state file sources (reviewed by hand) | none yet |

Earlier work: parcels for 40+ states (statewide layers + county layers), Census, FEMA flood, FHFA, building permits
(Chicago, Austin, Seattle, San Francisco, New York, Los Angeles, Montgomery County MD, New Orleans, plus a catalog search).

## Home condition, quality grade, remodel year (started Dec 16 2026)

Places where the packet sells come first. Counts are dwelling records stored.

| Place | Condition | Grade | Remodel year | Other |
|---|---|---|---|---|
| Franklin OH | yes | yes | yes | effective year; 307k building permits; Columbus city permits 693,920 (2010-) |
| Lorain OH | yes | yes | yes | 114,693 dwellings (county SQLite export) |
| Medina OH | yes | yes | yes | 66,566 dwellings |
| Clark OH | yes | yes | yes | 49,469 dwellings; effective year |
| Erie, Logan, Carroll, Ottawa, Muskingum OH | yes | yes | yes | vendor exports |
| Summit OH | yes (CDU) | yes | no | |
| Stark OH | yes | yes | no | effective year |
| Lucas OH | yes | yes | no | county database |
| Union OH | no | no | yes | |
| Cuyahoga OH | not published | not published | not published | roadblock: county map layer has no building condition; Cleveland city permits 204,171 (2015-) stored |
| Massachusetts towns on sale | not published in bulk | | | roadblock: per-town assessor sites only |
| Boston MA | yes | | yes | checker only |
| Minnesota | | | | effective year only (Ramsey, Moorhead, Red Wing) |

Audit of all stored tables (Dec 17): 2,574 tables, 658 with condition / grade / remodel / permit fields, across 33 states.
Street imagery: Google Street View cannot be stored or analysed under its terms, so only a link out per home.

## California (private archive only, Dec 18 2026)
Los Angeles parcels 2,433,845; Los Angeles assessor sales 75,854 (Aug 2022 to Jun 2024); San Diego SanGIS parcels 1,087,936;
San Francisco assessor rolls 3,934,467 rows (all years); Napa assessor parcels 50,938; San Bernardino property characteristics
914,759 rows plus secured rolls (raw). Roadblocks: San Bernardino blanks street addresses in every row (joined by parcel number);
Riverside assessor service answers 403 (human check); no free current sale prices found in any California county.

## Hand-delivered files (private archive only)
Cobb County GA parcels 266,753 (emailed by the county Dec 2026; county terms forbid redistribution, derivative works and
commercial use, so private only). Uploaded to the bucket by hand and tabled by the "uploaded" group.

## City building permits on ArcGIS Online (Dec 19 2026)
Columbus OH 693,920 (2010 on); Cleveland OH 204,171 (2015 on). Akron publishes none as open data.

## More county and city layers (Dec 24 2026)
Portland Metro taxlots (Multnomah, Washington, Clackamas OR) 657,272; Washoe County NV assessor layer 194,539; City of
Madison WI assessor layer 82,746.
