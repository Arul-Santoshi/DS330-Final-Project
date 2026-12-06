# Tableau

Dashboard (Tableau Public):
https://public.tableau.com/app/profile/mason.spikula/viz/AvgYearlyStormDamage/Stormdamagedashboard

Only one person should edit the workbook at a time. Ask Mason before changing it.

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
- The decade maps on top and the hazard heatmap below, fixed at 1200 x 1100.
- Dashboard action: clicking a county on the maps filters the heatmap to that county's state (`State Abbr` in `counties.csv` mapped to `State Abbr` in `hazard_by_year.csv`). Clicking it again clears the filter.
- Source line: NOAA Storm Events, IRS SOI migration data, U.S. Census population estimates, BLS CPI-U (FRED), plus the notes on missing damage and on zone damage being split across counties by population.

### Still to do
- Migration before and after the four disasters (issue #3, optional)
