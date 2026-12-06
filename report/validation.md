# Validation report

Written by `pipeline/08_validate.py`; rerun it instead of editing this file.

## Tables

Every key is unique and filled, and every FIPS is one of the 3,142 counties.

| table | rows | null keys | duplicate keys | unknown fips |
|---|---|---|---|---|
| processed/counties.csv | 3,142 | 0 | 0 | 0 |
| processed/county_year_population.csv | 94,236 | 0 | 0 | 0 |
| processed/cpi_annual.csv | 30 | 0 | 0 | 0 |
| interim/county_year_damage.csv | 265,710 | 0 | 0 | 0 |
| interim/migration_flows.csv | 643,507 | 0 | 0 | 0 |
| processed/county_year_migration.csv | 40,640 | 0 | 0 | 0 |
| processed/county_risk.csv | 3,142 | 0 | 0 | 0 |
| processed/risk_matrix.csv | 325 | 0 | 0 | 0 |
| processed/tableau/damage_by_decade.csv | 9,426 | 0 | 0 | 0 |
| processed/tableau/hazard_by_year.csv | 7,640 | 0 | 0 | 0 |
| processed/tableau/disaster_migration.csv | 104 | 0 | 0 | 0 |

## Population and CPI

The jumps at 2000 and 2020 are where one Census file ends and the next begins (a stated limitation).

| year | population | counties changing over 5% from the year before |
|---|---|---|
| 1996 | 265,210,810 |  |
| 1997 | 267,765,942 | 51 |
| 1998 | 270,230,672 | 53 |
| 1999 | 272,673,828 | 44 |
| 2000 | 282,162,411 | 797 |
| 2001 | 284,968,955 | 45 |
| 2002 | 287,625,193 | 46 |
| 2003 | 290,107,933 | 34 |
| 2004 | 292,805,298 | 44 |
| 2005 | 295,516,599 | 58 |
| 2006 | 298,379,912 | 86 |
| 2007 | 301,231,207 | 46 |
| 2008 | 304,093,966 | 30 |
| 2009 | 306,771,529 | 30 |
| 2010 | 309,327,143 | 22 |
| 2011 | 311,583,481 | 19 |
| 2012 | 313,877,662 | 25 |
| 2013 | 316,059,947 | 19 |
| 2014 | 318,386,329 | 12 |
| 2015 | 320,738,994 | 15 |
| 2016 | 323,071,755 | 11 |
| 2017 | 325,122,128 | 14 |
| 2018 | 326,838,199 | 8 |
| 2019 | 328,329,953 | 21 |
| 2020 | 331,555,467 | 490 |
| 2021 | 332,077,352 | 40 |
| 2022 | 333,973,420 | 35 |
| 2023 | 336,732,026 | 24 |
| 2024 | 339,980,561 | 13 |
| 2025 | 341,761,532 | 9 |

CPI: the 2025 factor is 1.000. Years without 12 months: 2025 (11 months).

## Storm damage by year

Events are counted once even when a zone event is split across counties. "No damage given" means both damage fields are blank.

| year | events kept | no damage given | damage, 2025 $bn | zone events | zone events with no county | their share of damage | matched with another year's zone file |
|---|---|---|---|---|---|---|---|
| 1996 | 48,346 | 74.5% | 15.91 | 20,942 | 52 | 0.0% | 29 |
| 1997 | 41,612 | 67.6% | 19.80 | 16,879 | 158 | 0.3% | 33 |
| 1998 | 50,340 | 62.2% | 26.34 | 16,398 | 390 | 5.2% | 63 |
| 1999 | 45,598 | 66.8% | 23.11 | 18,976 | 511 | 1.3% | 116 |
| 2000 | 51,494 | 69.0% | 16.71 | 21,442 | 273 | 0.1% | 13 |
| 2001 | 48,519 | 69.5% | 21.08 | 17,627 | 28 | 0.0% | 21 |
| 2002 | 49,407 | 67.8% | 9.27 | 18,439 | 17 | 0.0% | 9 |
| 2003 | 50,902 | 66.9% | 19.68 | 17,313 | 3 | 0.0% | 20 |
| 2004 | 50,395 | 69.6% | 45.18 | 17,357 | 17 | 0.0% | 23 |
| 2005 | 51,989 | 70.3% | 165.89 | 19,663 | 0 | 0.0% | 48 |
| 2006 | 54,681 | 59.8% | 17.03 | 17,282 | 0 | 0.0% | 77 |
| 2007 | 57,456 | 6.5% | 19.00 | 23,202 | 0 | 0.0% | 144 |
| 2008 | 69,409 | 9.2% | 45.29 | 24,315 | 0 | 0.0% | 26 |
| 2009 | 55,845 | 12.9% | 11.03 | 19,784 | 0 | 0.0% | 243 |
| 2010 | 61,027 | 14.2% | 17.22 | 23,916 | 3 | 0.0% | 588 |
| 2011 | 76,868 | 14.2% | 33.88 | 26,795 | 12 | 0.0% | 194 |
| 2012 | 62,193 | 16.7% | 54.44 | 26,361 | 5 | 0.0% | 269 |
| 2013 | 58,042 | 13.1% | 18.14 | 24,388 | 1 | 0.0% | 275 |
| 2014 | 57,478 | 14.3% | 10.46 | 25,103 | 1 | 0.0% | 262 |
| 2015 | 55,570 | 14.4% | 6.74 | 20,565 | 0 | 0.0% | 255 |
| 2016 | 53,289 | 17.7% | 24.76 | 19,478 | 2 | 0.0% | 138 |
| 2017 | 54,286 | 15.9% | 83.11 | 17,552 | 2 | 0.0% | 126 |
| 2018 | 60,157 | 17.2% | 52.11 | 24,507 | 5 | 0.0% | 78 |
| 2019 | 64,810 | 17.3% | 9.61 | 24,280 | 3 | 0.0% | 754 |
| 2020 | 57,643 | 17.7% | 33.91 | 21,242 | 1 | 0.0% | 424 |
| 2021 | 58,053 | 16.9% | 23.63 | 26,054 | 1 | 0.0% | 466 |
| 2022 | 66,466 | 20.3% | 23.98 | 33,898 | 4 | 0.0% | 625 |
| 2023 | 72,190 | 21.3% | 14.47 | 29,991 | 12 | 0.0% | 369 |
| 2024 | 66,353 | 19.1% | 18.46 | 27,228 | 1 | 0.0% | 102 |
| 2025 | 70,488 | 20.0% | 4.88 | 28,710 | 6 | 0.0% | 1 |

## Zone records of $1bn or more spread over several counties

75 zone records carry $1bn or more; 69 cover a single county, so the population split does not move their damage. The 6 below ($25.00bn) are split across their zone's counties by population, even when the damage happened mostly in one county (decided 2026-12-03: keep the split, state it as a limitation).

| event id | year | type | zone | damage $bn (nominal) | counties | largest shares |
|---|---|---|---|---|---|---|
| 554395 | 2014 | Drought | 06019 | 1.50 | 5 | San Joaquin, CA $0.78bn, Stanislaus, CA $0.58bn, Tuolumne, CA $0.06bn |
| 774715 | 2018 | Wildfire | 06015 | 1.50 | 2 | Shasta, CA $1.11bn, Tehama, CA $0.39bn |
| 788675 | 2018 | Wildfire | 06066 | 17.00 | 3 | Butte, CA $8.26bn, Shasta, CA $6.45bn, Tehama, CA $2.29bn |
| 922952 | 2020 | High Wind | 41010 | 2.00 | 4 | Multnomah, OR $0.95bn, Clackamas, OR $0.49bn, Marion, OR $0.40bn |
| 922953 | 2020 | High Wind | 41011 | 1.00 | 5 | Multnomah, OR $0.47bn, Clackamas, OR $0.24bn, Marion, OR $0.20bn |
| 992562 | 2021 | Wildfire | 08039 | 2.00 | 3 | Jefferson, CO $1.18bn, Boulder, CO $0.67bn, Broomfield, CO $0.15bn |

## Offices that rarely enter damage

An office counts as low-reporting when fewer than 3.0% of its 2016-2025 events carry any damage. Some always entered little; others (a high 1996-2005 share) stopped. Decided 2026-12-03: no data change, state it as a limitation.

| office | 1996-2005 events | 1996-2005 with damage | 2016-2025 events | 2016-2025 with damage |
|---|---|---|---|---|
| CAR | 1,259 | 0.4% | 2,306 | 0.2% |
| BYZ | 2,708 | 2.1% | 3,470 | 0.2% |
| GGW | 2,593 | 8.3% | 3,468 | 0.5% |
| CYS | 2,778 | 16.1% | 9,193 | 0.5% |
| TOP | 5,984 | 13.8% | 3,589 | 0.6% |
| PUB | 3,748 | 4.6% | 5,152 | 0.7% |
| MFR | 1,969 | 1.5% | 1,817 | 0.7% |
| TFX | 2,518 | 4.5% | 5,098 | 0.8% |
| DDC | 7,990 | 4.7% | 5,357 | 1.0% |
| UNR | 4,660 | 6.5% | 8,272 | 1.4% |
| ABR | 4,008 | 0.8% | 6,903 | 1.4% |
| LOX | 1,037 | 2.1% | 1,005 | 1.5% |
| SJT | 3,088 | 23.3% | 3,430 | 1.7% |
| EAX | 6,447 | 8.9% | 5,434 | 1.8% |
| REV | 1,841 | 11.4% | 2,627 | 1.8% |
| PHI | 14,887 | 8.7% | 13,420 | 2.2% |
| OAX | 6,538 | 8.0% | 5,763 | 2.2% |
| BMX | 6,391 | 66.9% | 4,148 | 2.2% |
| MHX | 1,782 | 20.3% | 1,766 | 2.2% |
| HFO | 3,786 | 1.1% | 5,441 | 2.4% |
| DVN | 6,504 | 25.0% | 5,737 | 2.5% |
| LOT | 3,162 | 3.8% | 7,033 | 2.7% |
| AFG | 1,292 | 5.1% | 803 | 2.7% |
| BOU | 4,320 | 3.0% | 5,253 | 2.7% |
| FGZ | 1,016 | 5.5% | 1,714 | 3.0% |

A county's office is the one that entered most of its county-type events in 2016-2025. Share of counties at each risk level:

| risk level | counties of low-reporting offices (492) | other counties (2621) |
|---|---|---|
| 1 | 23.0% | 19.5% |
| 2 | 24.6% | 19.1% |
| 3 | 26.4% | 18.8% |
| 4 | 14.0% | 21.1% |
| 5 | 12.0% | 21.5% |

185 counties average $0.05 or less of damage per person a year in 2016-2025 (175 outside Alaska). Most common states: KS 24, AL 23, MT 18, CO 15, MO 12. 134 are served mainly by a low-reporting office. 1.7% of their 2016-2025 county-type events carry damage, against 31.2% in other counties. Their risk levels 1 to 5: 25, 62, 57, 31, 0.

Birmingham, AL (BMX), share of events with damage by year: 1996 75.6%, 1997 84.5%, 1998 63.9%, 1999 47.9%, 2000 65.4%, 2001 64.5%, 2002 57.5%, 2003 60.8%, 2004 76.1%, 2005 72.1%, 2006 37.4%, 2007 26.4%, 2008 43.9%, 2009 71.3%, 2010 54.4%, 2011 53.1%, 2012 0.3%, 2013 0.5%, 2014 1.7%, 2015 0.0%, 2016 0.0%, 2017 0.6%, 2018 0.8%, 2019 0.3%, 2020 2.4%, 2021 0.7%, 2022 0.3%, 2023 3.2%, 2024 8.8%, 2025 2.3%. EF2 or stronger tornadoes from BMX in 2012-2025: 94, of which 0 carry damage; 49 direct deaths.

## Migration by year pair

"Against neighbor pairs" divides a year pair's total by the mean of the pairs before and after it; the state range does the same per state. Decided 2026-12-03: flag 2014-15 and 2016-17 and keep them in the averages.

| year pair | households moved in | against neighbor pairs | state range | flows of 20+ | median size of net rate per 1,000 |
|---|---|---|---|---|---|
| 2011-12 | 7,898,427 | 0.99 | 0.92 to 1.09 | 47,488 | 4.69 |
| 2012-13 | 7,982,651 | 1.04 | 1.00 to 1.07 | 48,165 | 4.49 |
| 2013-14 | 7,500,750 | 1.08 | 1.04 to 1.13 | 45,398 | 4.42 |
| 2014-15 | 5,856,039 | 0.77 | 0.70 to 0.87 | 35,951 | 3.50 |
| 2015-16 | 7,784,264 | 0.96 | 0.93 to 1.01 | 46,889 | 5.06 |
| 2016-17 | 10,306,562 | 1.29 | 1.18 to 1.37 | 60,137 | 8.20 |
| 2017-18 | 8,256,452 | 0.90 | 0.87 to 0.93 | 49,058 | 5.34 |
| 2018-19 | 8,042,638 | 0.95 | 0.90 to 1.00 | 47,974 | 4.86 |
| 2019-20 | 8,723,870 | 1.02 | 0.99 to 1.08 | 51,445 | 6.59 |
| 2020-21 | 9,077,967 | 1.03 | 0.94 to 1.06 | 53,715 | 7.20 |
| 2021-22 | 8,941,432 | 1.00 | 0.98 to 1.03 | 53,481 | 6.42 |
| 2022-23 | 8,769,230 | 1.00 | 0.97 to 1.06 | 52,603 | 4.95 |
| 2023-24 | 8,548,403 | 0.97 | 0.94 to 1.02 | 51,203 | 4.87 |

Leaving 2014-15 and 2016-17 out of the mean net rate would move 109 of 3,109 counties between losing and gaining people on the bivariate map.

## Risk levels, bivariate classes and the matrix

29 counties have no risk level (Alaska).

| risk level | counties | highest damage change ($ per person a year) |
|---|---|---|
| 1 | 623 | -125.60 |
| 2 | 622 | -30.51 |
| 3 | 623 | -5.20 |
| 4 | 622 | 12.27 |
| 5 | 623 | 16956.65 |

33 counties have no bivariate class (no damage change or no IRS migration totals).

| class | counties |
|---|---|
| 1-1 | 519 |
| 1-2 | 517 |
| 2-1 | 435 |
| 2-2 | 601 |
| 3-1 | 415 |
| 3-2 | 622 |

Moves between counties with a risk level, by direction:

| year pair | households | to a higher level | to a lower level | within the same level |
|---|---|---|---|---|
| 2011-12 | 5,632,705 | 31.2% | 31.0% | 37.8% |
| 2012-13 | 5,679,487 | 31.2% | 31.0% | 37.8% |
| 2013-14 | 5,311,686 | 31.0% | 30.8% | 38.2% |
| 2014-15 | 4,067,015 | 30.4% | 30.5% | 39.1% |
| 2015-16 | 5,621,881 | 30.8% | 31.2% | 38.0% |
| 2016-17 | 7,700,990 | 31.0% | 31.8% | 37.3% |
| 2017-18 | 6,014,988 | 30.6% | 31.4% | 38.0% |
| 2018-19 | 5,891,418 | 30.6% | 31.3% | 38.1% |
| 2019-20 | 6,449,564 | 30.4% | 31.7% | 37.9% |
| 2020-21 | 6,718,323 | 30.4% | 32.0% | 37.6% |
| 2021-22 | 6,536,284 | 31.3% | 32.2% | 36.5% |
| 2022-23 | 6,371,091 | 31.5% | 31.9% | 36.6% |
| 2023-24 | 6,207,857 | 31.5% | 31.8% | 36.7% |

## Disaster spot checks

NOAA damage for each county in its disaster year, all hazards. Published totals are not compared yet.

| disaster | county | year | damage $bn (nominal) | damage $bn (2025) | largest hazard | risk level |
|---|---|---|---|---|---|---|
| Harvey | Harris, TX | 2017 | 10.00 | 13.14 | flood | 5 |
| Michael | Bay, FL | 2018 | 7.05 | 9.04 | hurricane | 5 |
| Camp Fire | Butte, CA | 2018 | 8.26 | 10.59 | wildfire | 5 |
| Ian | Lee, FL | 2022 | 7.01 | 7.71 | hurricane | 5 |
| Katrina | Orleans, LA | 2005 | 21.48 | 35.41 | hurricane | 1 |
| Katrina | Harrison, MS | 2005 | 8.57 | 14.13 | hurricane | 1 |

## Web files

county_summary.json has all 3,142 counties and matches county_risk.csv; risk_matrix.json matches risk_matrix.csv; meta.json cutoffs recompute; 3,142 flow files.
