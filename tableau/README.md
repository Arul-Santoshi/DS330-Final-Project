# Tableau

Published workbook (Tableau Public):
https://public.tableau.com/app/profile/mason.spikula/viz/AvgYearlyStormDamage/Sheet1

Only one person should edit the workbook at a time. Ask Mason before changing it.

## Charts

### Damage per person by decade (issue #1)
- Three county maps of average yearly storm damage per person (2025 dollars): 1996-2005, 2006-2015 and 2016-2025.
- Data: `data/processed/tableau/damage_by_decade.csv`, related to `data/processed/counties.csv` on `fips`. Both `fips` columns are loaded as text.
- Color: one shared legend with 6 bins (under $5, $5-20, $20-50, $50-150, $150-500, $500+). The breaks are close to the sixths of all values pooled across the three decades. Missing values are gray `#8c8c8c` (Alaska, 1996-2005).
- Tooltip: county, state, decade and damage per person.

### Still to do
- Heatmap of damage by hazard and year (issue #2)
- Migration before and after the four disasters (issue #3, optional)
- Dashboard with a filter action (issue #4)
