"""
JSK Real Estate - Apartment Price Explorer
MSBA 310 Term Project: John Naassan, Joy Khalil, Anthony Chamoun

Run:  streamlit run app.py
"""
import json
import urllib.parse

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import streamlit as st
import pydeck as pdk
import folium
from folium.plugins import HeatMap
from streamlit_folium import st_folium

st.set_page_config(page_title="JSK Apartment Price Explorer", layout="wide")

# ---------------------------------------------------------------- constants
ESRI_IMAGERY = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
ESRI_LABELS = "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}"
ESRI_ATTR = "Tiles &copy; Esri, Maxar, Earthstar Geographics, and the GIS User Community"
REGION_NAMES = {"Beirut": "Beirut", "Baabda_Aley": "Baabda & Aley", "El Metn": "Metn",
                "Kesrouane": "Kesrouane", "Jbeil": "Jbeil", "North": "North"}
REGIONS = list(REGION_NAMES)
LOW, HIGH = -25, 34          # one residual standard error (0.289 in logs): exp(-0.289)-1, exp(0.289)-1
FEATURES = ["Terrace", "Garden", "Balcony", "Sea_View", "Pool", "Duplex", "Elevator", "Helper_Room"]
FORMULA = ("np.log(Price_USD) ~ np.log(Area_m2) * C(Region, Treatment('Beirut')) + Bedrooms + Bathrooms"
           " + Terrace + Garden + Balcony + Sea_View + Parking_Spaces + Pool + Duplex + Elevator + Helper_Room")

# satellite basemap for pydeck (raster style, no API key needed)
SAT_STYLE = {
    "version": 8,
    "sources": {"esri": {"type": "raster", "tiles": [ESRI_IMAGERY], "tileSize": 256, "attribution": ESRI_ATTR},
                "labels": {"type": "raster", "tiles": [ESRI_LABELS], "tileSize": 256}},
    "layers": [{"id": "esri", "type": "raster", "source": "esri"},
               {"id": "labels", "type": "raster", "source": "labels"}],
}


# Streamlit's map accepts a style URL, so the style is passed inline as a data: URL
SAT_STYLE_URL = "data:application/json;charset=utf-8," + urllib.parse.quote(json.dumps(SAT_STYLE))


# ---------------------------------------------------------------- data + model
@st.cache_data
def load_data():
    df = pd.read_csv("jsk_apartments.csv")
    df["Region_name"] = df["Region"].map(REGION_NAMES)
    df["Status"] = np.where(df["Gap_pct"] <= LOW, "Below model",
                            np.where(df["Gap_pct"] >= HIGH, "Above model", "In line"))
    return df


@st.cache_resource
def fit_model(df):
    """MODEL 6 from the R analysis, refitted on the same 70% training set."""
    train = df[df["Split"] == "train"].copy()
    return smf.ols(FORMULA, data=train).fit()


df = load_data()
model = fit_model(df)
val = df[df["Split"] == "validation"]
val_pred = np.exp(model.predict(val))
mape = np.mean(np.abs((val["Price_USD"] - val_pred) / val["Price_USD"])) * 100
mae = np.mean(np.abs(val["Price_USD"] - val_pred))

# ---------------------------------------------------------------- sidebar filters
st.sidebar.header("Filters")
regions = st.sidebar.multiselect("Region", REGIONS, default=REGIONS, format_func=REGION_NAMES.get)
pmin, pmax = int(df.Price_USD.min()), int(df.Price_USD.max())
price = st.sidebar.slider("Asking price (USD)", pmin, pmax, (pmin, pmax), step=10000, format="$%d")
area = st.sidebar.slider("Area (m²)", int(df.Area_m2.min()), int(df.Area_m2.max()),
                         (int(df.Area_m2.min()), int(df.Area_m2.max())))
beds = st.sidebar.multiselect("Bedrooms", sorted(df.Bedrooms.unique()), default=sorted(df.Bedrooms.unique()))
status = st.sidebar.multiselect("Price vs model", ["Below model", "In line", "Above model"],
                                default=["Below model", "In line", "Above model"])
sea = st.sidebar.checkbox("Sea view only")

f = df[df.Region.isin(regions) & df.Price_USD.between(*price) & df.Area_m2.between(*area)
       & df.Bedrooms.isin(beds) & df.Status.isin(status)]
if sea:
    f = f[f.Sea_View == 1]

st.sidebar.caption(f"Below model: asking ≥ 25% under the prediction. Above model: ≥ 34% over. "
                   f"Both bands equal one residual standard error of the model (0.289 in logs).")

# ---------------------------------------------------------------- header
st.title("JSK apartment prices on satellite imagery")
st.caption("Apartments for sale listed by JSK Real Estate in Lebanon, with the price predicted by our "
           "hedonic regression (MODEL 6). Satellite imagery: Esri World Imagery.")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric(f"Listings shown (of {len(df):,})", f"{len(f):,}")
c2.metric("Median asking price", f"${f.Price_USD.median():,.0f}" if len(f) else "–")
c3.metric("Avg price per m²", f"${f.Price_m2.mean():,.0f}" if len(f) else "–")
c4.metric("Validation MAPE", f"{mape:.1f}%")
c5.metric("Adjusted R²", f"{model.rsquared_adj:.3f}")

if f.empty:
    st.warning("No listings match these filters. Widen the filters in the sidebar.")
    st.stop()

tab_map, tab_3d, tab_est, tab_list, tab_model = st.tabs(
    ["Satellite map", "3D price columns", "Price estimator", "Listings", "Model"])

# ---------------------------------------------------------------- tab 1: satellite map (folium)
with tab_map:
    layer = st.radio("Show", ["Listings coloured by price vs model", "Heat map of price per m²"], horizontal=True)
    m = folium.Map(location=[f.Latitude.mean(), f.Longitude.mean()], zoom_start=10, tiles=None, control_scale=True)
    folium.TileLayer(ESRI_IMAGERY, attr=ESRI_ATTR, name="Satellite").add_to(m)
    folium.TileLayer(ESRI_LABELS, attr=ESRI_ATTR, name="Place names", overlay=True).add_to(m)
    if layer.startswith("Listings"):
        colours = {"Below model": "#3fa7ff", "In line": "#f5f5f5", "Above model": "#ff5a36"}
        # jitter listings that share a town coordinate so they do not sit exactly on top of each other
        rng = np.random.default_rng(1)
        jit = rng.normal(0, 0.0025, size=(len(f), 2))
        for (_, r), (dy, dx) in zip(f.iterrows(), jit):
            popup = (f"<b>{r.Ref}</b> · {r.Town}<br>{r.Area_m2:.0f} m² · {r.Bedrooms} bd · {r.Bathrooms} ba<br>"
                     f"Asking <b>${r.Price_USD:,.0f}</b><br>Model ${r.Predicted:,.0f} "
                     f"({r.Gap_pct:+.0f}%)<br><a href='{r.Link}' target='_blank'>Open listing</a>")
            folium.CircleMarker([r.Latitude + dy, r.Longitude + dx], radius=5, weight=1, color="#111",
                                fill=True, fill_color=colours[r.Status], fill_opacity=0.9,
                                popup=folium.Popup(popup, max_width=240),
                                tooltip=f"{r.Town}: ${r.Price_USD:,.0f}").add_to(m)
        st.caption("Blue = asking well below the model · white = in line · red = well above. Click a dot for details.")
    else:
        w = (f.Price_m2 / f.Price_m2.max()).tolist()
        HeatMap(list(zip(f.Latitude, f.Longitude, w)), radius=18, blur=14, min_opacity=0.3).add_to(m)
    folium.LayerControl().add_to(m)
    st_folium(m, height=620, use_container_width=True, returned_objects=[])

# ---------------------------------------------------------------- tab 2: 3D columns (pydeck)
with tab_3d:
    metric = st.radio("Column colour", ["Average price per m²", "Median gap vs model"], horizontal=True)
    towns = (f.groupby(["Town", "Region_name"])
               .agg(lat=("Latitude", "first"), lon=("Longitude", "first"), n=("Ref", "count"),
                    ppm=("Price_m2", "mean"), med_price=("Price_USD", "median"), gap=("Gap_pct", "median"))
               .reset_index())
    if metric.startswith("Average"):
        t = ((towns.ppm - 700) / 3800).clip(0, 1)
        towns["color"] = [[int(250 - 120 * v), int(230 - 200 * v), int(120 - 100 * v), 230] for v in t]
    else:
        t = ((towns.gap + 30) / 60).clip(0, 1)
        towns["color"] = [[int(40 + 215 * v), int(140 - 40 * abs(v - .5) * 2), int(255 - 215 * v), 230] for v in t]
    towns["ppm_txt"] = towns.ppm.map("${:,.0f}".format)
    towns["price_txt"] = towns.med_price.map("${:,.0f}".format)
    towns["gap_txt"] = towns.gap.map("{:+.0f}%".format)
    deck = pdk.Deck(
        map_provider="carto", map_style=SAT_STYLE_URL,
        initial_view_state=pdk.ViewState(latitude=33.93, longitude=35.62, zoom=9.2, pitch=50, bearing=-15),
        layers=[pdk.Layer("ColumnLayer", data=towns, get_position=["lon", "lat"], get_elevation="ppm",
                          elevation_scale=5, radius=550, get_fill_color="color", pickable=True,
                          extruded=True, auto_highlight=True)],
        tooltip={"html": "<b>{Town}</b> ({Region_name})<br>{n} listings<br>Avg {ppm_txt}/m²<br>"
                         "Median price {price_txt}<br>Median gap vs model {gap_txt}"})
    st.pydeck_chart(deck, height=620)
    st.caption("Column height = average asking price per m² in the town. Drag with the right mouse button "
               "(or Ctrl + drag) to tilt and rotate.")

# ---------------------------------------------------------------- tab 3: price estimator
with tab_est:
    st.subheader("Estimate an apartment's asking price")
    a, b = st.columns([1, 1])
    with a:
        reg = st.selectbox("Region", REGIONS, format_func=REGION_NAMES.get)
        town = st.selectbox("Town (for the map only)", sorted(df[df.Region == reg].Town.unique()))
        sqm = st.number_input("Area (m²)", 40, 1500, 200, step=10)
        nb = st.number_input("Bedrooms", 1, 8, 3)
        nba = st.number_input("Bathrooms", 1, 8, 3)
        park = st.number_input("Parking spaces", 0, 6, 2)
        feats = {k: int(st.checkbox(k.replace("_", " "), value=k in ("Elevator", "Balcony"))) for k in FEATURES}
    x = pd.DataFrame([{"Area_m2": sqm, "Region": reg, "Bedrooms": nb, "Bathrooms": nba,
                       "Parking_Spaces": park, **feats, "Price_USD": 1}])
    pr = model.get_prediction(x).summary_frame(alpha=0.05)
    fit, lo, hi = np.exp(pr["mean"].iloc[0]), np.exp(pr["obs_ci_lower"].iloc[0]), np.exp(pr["obs_ci_upper"].iloc[0])
    with b:
        st.metric("Predicted asking price", f"${fit:,.0f}")
        st.write(f"That is **${fit / sqm:,.0f} per m²**.")
        st.write(f"95% prediction interval: **${lo:,.0f} – ${hi:,.0f}**")
        st.caption("We are 95% confident that a listing with these characteristics would be advertised "
                   "within this range. The range is wide because the model explains about 82% of the "
                   "variation in log price; floor, view quality and condition are not in the data.")
        comps = df[(df.Region == reg) & df.Area_m2.between(sqm * 0.8, sqm * 1.2)].copy()
        comps["d"] = (comps.Area_m2 - sqm).abs() + 30 * (comps.Bedrooms - nb).abs()
        comps = comps.nsmallest(6, "d")
        if len(comps):
            st.write("**Comparable JSK listings** (same region, area within ±20%)")
            st.dataframe(comps[["Ref", "Town", "Area_m2", "Bedrooms", "Price_USD", "Link"]],
                         hide_index=True, use_container_width=True,
                         column_config={"Price_USD": st.column_config.NumberColumn("Asking", format="$%d"),
                                        "Area_m2": "m²", "Link": st.column_config.LinkColumn("Listing", display_text="open")})
        tl = df[df.Town == town][["Latitude", "Longitude"]].iloc[0]
        mm = folium.Map(location=[tl.Latitude, tl.Longitude], zoom_start=14, tiles=None)
        folium.TileLayer(ESRI_IMAGERY, attr=ESRI_ATTR).add_to(mm)
        folium.TileLayer(ESRI_LABELS, attr=ESRI_ATTR, overlay=True).add_to(mm)
        folium.Marker([tl.Latitude, tl.Longitude], tooltip=town).add_to(mm)
        st_folium(mm, height=300, use_container_width=True, returned_objects=[], key="estmap")

# ---------------------------------------------------------------- tab 4: listings
with tab_list:
    st.subheader("Listings and their gap to the model")
    order = st.selectbox("Sort by", ["Most below model", "Most above model", "Price (high to low)"])
    s = f.sort_values("Gap_pct", ascending=order == "Most below model") if order != "Price (high to low)" \
        else f.sort_values("Price_USD", ascending=False)
    cols = ["Ref", "Town", "Region_name", "Area_m2", "Bedrooms", "Bathrooms", "Price_USD", "Predicted",
            "Gap_pct", "Status", "Split", "Link"]
    st.dataframe(s[cols], hide_index=True, use_container_width=True, height=520,
                 column_config={"Region_name": "Region", "Area_m2": "m²",
                                "Price_USD": st.column_config.NumberColumn("Asking", format="$%d"),
                                "Predicted": st.column_config.NumberColumn("Model", format="$%d"),
                                "Gap_pct": st.column_config.NumberColumn("Gap", format="%+.0f%%"),
                                "Link": st.column_config.LinkColumn("Listing", display_text="open")})
    st.download_button("Download these listings (CSV)", s[cols].to_csv(index=False), "jsk_filtered.csv", "text/csv")
    st.caption("Split = whether the listing was in the training (70%) or validation (30%) set. "
               "Gaps for training listings are in-sample.")

# ---------------------------------------------------------------- tab 5: model
with tab_model:
    st.subheader("Model comparison on the validation set (677 apartments)")
    comp = pd.DataFrame({
        "Model": ["M1 size only", "M2 full linear", "M3 log(Price)", "M4 log-log, all predictors",
                  "M5 log-log, reduced", "M6 M5 + log(Area)×Region (selected)", "M7 regression tree"],
        "MAPE (%)": [41.67, 37.76, 24.77, 22.90, 23.34, 22.86, 29.47],
        "MAE ($)": [151131, 124708, 122244, 92728, 94075, 91948, 111838],
        "RMSE ($)": [236746, 183227, 534292, 148377, 150623, 145781, 195876]})
    st.dataframe(comp, hide_index=True, use_container_width=True,
                 column_config={"MAE ($)": st.column_config.NumberColumn(format="$%d"),
                                "RMSE ($)": st.column_config.NumberColumn(format="$%d")})

    st.subheader("Effect of each feature on asking price (MODEL 6)")
    ci = model.conf_int()
    rows = [c for c in model.params.index if c in FEATURES + ["Bedrooms", "Bathrooms", "Parking_Spaces"]]
    eff = pd.DataFrame({"Feature": [r.replace("_", " ") for r in rows],
                        "Effect (%)": [(np.exp(model.params[r]) - 1) * 100 for r in rows],
                        "95% CI low (%)": [(np.exp(ci.loc[r, 0]) - 1) * 100 for r in rows],
                        "95% CI high (%)": [(np.exp(ci.loc[r, 1]) - 1) * 100 for r in rows],
                        "p-value": ["<0.001" if model.pvalues[r] < 0.001 else f"{model.pvalues[r]:.3f}" for r in rows]}).sort_values("Effect (%)", ascending=False)
    st.dataframe(eff.round(1), hide_index=True, use_container_width=True)
    st.caption("Read as: holding everything else constant, a pool raises the asking price by the effect shown; "
               "we are 95% confident the true effect lies between the two CI bounds.")

    st.subheader("Actual vs predicted price, validation set")
    st.scatter_chart(pd.DataFrame({"Predicted": val_pred, "Actual": val.Price_USD}), x="Predicted", y="Actual", height=420)
