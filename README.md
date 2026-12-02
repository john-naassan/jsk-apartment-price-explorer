# JSK Price Atlas (Streamlit)

MSBA 310 term project, American University of Beirut: John Naassan, Joy Khalil, Anthony Chamoun.

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```

## Where the numbers come from
Every table, plot and prediction in the app is read from `r_outputs/`. That folder is written by section 8 of `JSK_Project.R`.

To refresh the app after changing the analysis:
1. Run `JSK_Project.R` in RStudio. Its working directory must contain `JSK_Apartments_For_Sale_Lebanon_v2.xlsx`.
2. Copy the new `r_outputs/` folder into this repository, replacing the old one.
3. Commit the change. Streamlit Cloud redeploys automatically.

## Files
- `app.py`: the Streamlit page. The atlas sits on top and the R results are in tabs below it.
- `assets/atlas.html`: the 3D map (deck.gl), satellite imagery from Esri World Imagery.
- `assets/lebanon_borders.json`: country outlines for the "Dark" basemap (Natural Earth).
- `assets/lebanon_governorates.geojson`: the 9 governorate boundaries (geoBoundaries LBN ADM1, gbOpen).
- 3D buildings: every building in Lebanon is loaded live from OpenFreeMap vector tiles (OpenStreetMap data, © OpenStreetMap contributors, ODbL; free, no API key) when you zoom into a town. Height = OSM render_height; colour = average JSK price per m² of nearby towns (display estimate, not a model output).
- `assets/beirut_buildings_osm.json`: offline fallback (1,354 Beirut buildings) used only if the vector tiles cannot be reached.
- `r_outputs/`: the CSV tables, PNG plots, text summaries and the R script, all exported from R.
- `.streamlit/config.toml`: the theme.
