# Tableau

Dashboard (Tableau Public):
https://public.tableau.com/app/profile/mason.spikula/viz/AvgYearlyStormDamage/Stormdamagedashboard

## Charts

### Damage per person by decade (issue #1)
- Three county maps of average yearly storm damage per person (2025 dollars): 1996-2005, 2006-2015 and 2016-2025.
- Data: `data/processed/tableau/damage_by_decade.csv`, related to `data/processed/counties.csv` on `fips`. Both `fips` columns are loaded as text.
- Color: one shared legend with 6 bins (under $5, $5-20, $20-50, $50-150, $150-500, $500+). The breaks are close to the sixths of all values pooled across the three decades. Missing values are gray `#8c8c8c` (Alaska, 1996-2005).
- Tooltip: county, state, decade and damage per person.

### Damage by hazard and year (issue #2)
- Heatmap with the 7 hazard types as rows, sorted by total damage (hurricane, flood, severe storm, wildfire, heat, winter, other), and the years 1996-2025 as columns.
- Data: `data/processed/tableau/hazard_by_year.csv`, summed over states (total $885B in 2025 dollars).
- Color: binned (under $10M, $10-100M, $100M-1B, $1-5B, $5-20B, $20B+) on a light-to-dark orange scale, so the 2005 hurricane year ($157B) doesn't wash out the rest. The bins use `SUM`, so they still work if a state filter is added.
- Tooltip: hazard, year, damage (in millions of 2025 dollars) and number of events.
- Caption notes that damage was often left blank before 2007 and that some offices stopped entering damage in recent years.

### Storm damage dashboard (issue #4)
- From top to bottom: the decade maps, the hazard heatmap, and the disaster migration charts. Fixed at 1200 x 1480.
- Dashboard action: clicking a county on the maps filters the heatmap to that county's state (`State Abbr` in `counties.csv` mapped to `State Abbr` in `hazard_by_year.csv`). Clicking it again clears the filter.
- Source line under the dashboard title: NOAA Storm Events, IRS SOI migration data, U.S. Census population estimates, BLS CPI-U (FRED), plus the notes on missing damage and on zone damage being split across counties by population. The migration chart's caption with the IRS notes is shown on the dashboard too.

### Migration after disasters (issue #3)
- Four small line charts, one per disaster county, each with its state: Bay, FL (Hurricane Michael, 2018-19), Butte, CA (Camp Fire, 2018-19), Harris, TX (Hurricane Harvey, 2017-18) and Lee, FL (Hurricane Ian, 2022-23).
- Data: `data/processed/tableau/disaster_migration.csv`, made by `pipeline/09_disaster_migration.py`. State rate = sum of `net_people` over the state's counties / their population in the pair's first year x 1,000.
- The disaster's year pair is labeled on the county line. Year pairs with IRS caveats have a `*` on the axis, and the caption lists what each one means (same notes as `year_pair_notes` in `web/data/meta.json`).
- Tooltip: county or state, year pair, rate, and the IRS note if there is one.
- Texas is missing 4-5 small counties in the IRS files from 2018-19 on, so the Texas state line leaves them out for those years.
