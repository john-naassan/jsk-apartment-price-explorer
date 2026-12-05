# JSK Price Atlas (Streamlit)

MSBA 310 term project, American University of Beirut: John Naassan, Joy Khalil, Anthony Chamoun.

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```

## Where the numbers come from
Every table, plot and prediction in the app is read from `r_outputs/`, written by section 8 of `JSK_Project.R`.
The data is the audited workbook `JSK_Apartments_For_Sale_Lebanon.xlsx`, sheet `Model Data` (2,217 listings).

To refresh: run `JSK_Project.R` in RStudio (working directory must contain the workbook), copy the new
`r_outputs/` folder here, commit. Streamlit Cloud redeploys automatically.

## Files
- `app.py`: the Streamlit page (atlas on top, R results in tabs below).
- `assets/atlas.html`: the 3D map (deck.gl). Version line: "map version 2026-12-05 · price zones".
- `assets/listing_links.csv`: jskre.com page address of each listing (only for the "Open listing" link, not used in the model).
- `assets/lebanon_*.json / .geojson`: country, governorate (ADM1) and district (ADM2) boundaries (Natural Earth, geoBoundaries).
- `assets/beirut_buildings_osm.json`: offline fallback for 3D buildings (© OpenStreetMap contributors).
- `r_outputs/`: CSV tables, PNG plots, text summaries and the R script, all exported from R.
