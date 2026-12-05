"""
JSK Price Atlas - apartment prices in Lebanon
MSBA 310 Term Project (AUB): John Naassan, Joy Khalil, Anthony Chamoun

Every number, table and plot in this app is read from r_outputs/, which is written by
section 8 of JSK_Project.R. To refresh the app, re-run the R script and copy r_outputs/ here.

Run:  streamlit run app.py
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="JSK Price Atlas", page_icon="▲", layout="wide", initial_sidebar_state="collapsed")

HERE = Path(__file__).parent


def find_folder(marker):
    """Folder that contains `marker`, wherever it was uploaded in the repository."""
    hits = sorted(HERE.rglob(marker), key=lambda p: len(p.parts))
    if marker == "zone_price.csv":   # if several r_outputs folders were uploaded, use the newest one
        hits = sorted(hits, key=lambda p: ("Predictors" not in (p.parent / "model_comparison.csv").read_text(errors="ignore")
                                           if (p.parent / "model_comparison.csv").exists() else True, len(p.parts)))
    if marker == "atlas.html":   # if several copies were uploaded, use the newest version of the map
        hits = sorted(hits, key=lambda p: ("price zones" not in p.read_text(errors="ignore"), len(p.parts)))
    if not hits:
        st.error(f"Could not find **{marker}** in the repository. Upload the `r_outputs` and `assets` folders "
                 f"(or their files) to GitHub.")
        st.stop()
    return hits[0].parent


R = find_folder("zone_price.csv")
A = find_folder("atlas.html")
NAVY, GOLD, MUTE, INK = "#14213D", "#C8963E", "#97A3B6", "#E8ECF2"
GREEN, RED, BLUE = "#3BA776", "#D0563F", "#2F6FB0"
ZONES = {"B01": "Downtown & Saifi", "B02": "Ras Beirut & Raouche", "B03": "Achrafieh, Hamra & Verdun",
         "B04": "Mar Elias & Tariq El Jdideh", "M01": "Dekwaneh, Jdeideh & Sin El Fil", "M02": "Antelias, Dbayeh & Naccache",
         "M03": "Broummana, Baabdat & Hazmieh", "M04": "Mansourieh & upper Metn", "S01": "Hadath, Ain El Remmaneh & Choueifat",
         "S02": "Aramoun, Bchamoun & Blaybel", "U01": "Aley & Bhamdoun", "K01": "Jounieh, Kaslik & Zouk",
         "K02": "Keserwan hills (Adma, Ghazir, Ballouneh)", "K03": "Upper Keserwan (Faytroun, Mayrouba)",
         "J01": "Jbeil coast (Jbeil, Halat, Blat)", "J02": "Upper Jbeil (Gherfine, Bchelli)", "N01": "Batroun",
         "N02": "Koura & Chekka"}
ZL = lambda z: f"{z} · {ZONES.get(z, z)}"
BINARY = [("sea_view", "Sea view"), ("pool", "Pool"), ("helper_room", "Helper room"), ("storage_unit", "Storage unit"),
          ("balcony", "Balcony"), ("mountain_view", "Mountain view")]          # binary predictors in MODEL 6
FURN = {"unfurnished": "Unfurnished", "unfinished": "Unfinished (off-plan / under construction)",
        "basic": "Furnished · basic", "standard": "Furnished · standard", "high-end": "Furnished · high-end"}
SUBTYPE = {"standard apartment": "Standard apartment", "duplex": "Duplex", "triplex": "Triplex", "penthouse": "Penthouse"}
LA, LAB, LT, LG = "log(indoor_area_m2)", "log(indoor_area_m2):beirut", "log(terrace_area_m2 + 1)", "log(garden_area_m2 + 1)"

st.markdown(f"""<style>
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stSidebarCollapsedControl"] {{display:none;}}
header[data-testid="stHeader"] {{height:0; background:transparent;}}
.block-container, [data-testid="stMainBlockContainer"] {{padding:0 0 2rem !important; max-width:100%;}}
[data-testid="stMain"] {{padding-top:0 !important;}} [data-testid="stVerticalBlock"] {{gap:0.6rem;}}
/* the atlas fills the whole browser window */
iframe[title="st.iframe"] {{height:100vh !important; width:100% !important; border:0; border-radius:0; display:block;}}
[data-testid="stAppViewContainer"] {{overflow-x:hidden;}}
/* phones: the map is a bit shorter than the screen, so you can still scroll down to the results;
   columns stack and padding shrinks */
@media (max-width:760px) {{
  html body iframe[title="st.iframe"] {{height:82svh !important;}}
  html body [data-testid="stElementContainer"]:has(iframe[title="st.iframe"]) {{height:82svh !important; flex:0 0 82svh !important;}}
  .sec, .foot {{padding:0 14px;}} .sec h2 {{font-size:23px;}}
  [data-testid="stMainBlockContainer"] {{padding-left:0 !important; padding-right:0 !important;}}
  [data-testid="stHorizontalBlock"] {{flex-wrap:wrap; gap:0.5rem;}}
  [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{min-width:100% !important; flex:1 1 100% !important;}}
  .valbox {{padding:16px;}} .valbox .p {{font-size:30px;}}
  .card b.v {{font-size:20px;}}
  .interp {{font-size:14px; padding:8px 12px;}}
  .stTabs [data-baseweb="tab-list"] {{overflow-x:auto; flex-wrap:nowrap;}}
  .stTabs [data-baseweb="tab"] {{padding:8px 10px; white-space:nowrap;}}
}}
/* the box around the map follows the window height too, so there is no gap (or overlap) under the map */
[data-testid="stElementContainer"]:has(> iframe[title="st.iframe"]), [data-testid="stElementContainer"]:has(iframe[title="st.iframe"]) {{height:100vh !important; flex:0 0 100vh !important; min-height:0 !important;}}
.sec {{max-width:1280px; margin:18px auto 0;}}
.sec h2 {{font-size:28px; margin:0 0 2px; color:#fff;}}
.sub {{color:{MUTE}; font-size:14.5px; margin-bottom:10px;}}
.card {{background:#13233A; border:1px solid rgba(255,255,255,.08); border-radius:12px; padding:16px 18px;}}
.card b.v {{display:block; font-size:26px; color:#fff;}}
.card span {{color:{MUTE}; font-size:13px;}}
.interp {{border-left:4px solid {GOLD}; padding:10px 16px; margin:8px 0 14px; background:#FBF3E4; border-radius:0 8px 8px 0; color:#111111 !important;}}
.interp b, .interp code {{color:#000000 !important;}}
.interp code {{background:#F1E6CF;}}
.valbox {{background:linear-gradient(135deg,{NAVY},#22345F); border:1px solid rgba(255,255,255,.1); border-radius:14px; padding:22px 24px; color:#fff;}}
.valbox .p {{font-size:40px; font-weight:700; line-height:1.05;}}
.valbox .s {{color:#C9D2E0; font-size:14px;}}
.rng {{position:relative; height:10px; background:#3A4A70; border-radius:5px; margin:22px 0 8px;}}
.rng .dot {{position:absolute; top:-5px; width:20px; height:20px; border-radius:50%; background:{GOLD}; border:3px solid #fff; transform:translateX(-50%);}}
.rlab {{display:flex; justify-content:space-between; font-size:13px; color:#C9D2E0;}}
.bd div {{display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px dashed rgba(255,255,255,.12); font-size:14px;}}
.stTabs [data-baseweb="tab"] {{font-weight:600; padding:10px 14px;}}
.foot {{max-width:1280px; margin:30px auto 0; border-top:1px solid rgba(255,255,255,.1); padding-top:14px; color:{MUTE}; font-size:13px;}}
</style>""", unsafe_allow_html=True)



# ================================================================ load R outputs
@st.cache_data
def load():
    o = {}
    o["apt"] = pd.read_csv(R / "apartments.csv")
    o["coef"] = pd.read_csv(R / "coefficients_model6.csv")
    o["fit"] = pd.read_csv(R / "fit_model6.csv").iloc[0]
    o["vcov"] = pd.read_csv(R / "vcov_model6.csv", index_col=0)
    o["comp"] = pd.read_csv(R / "model_comparison.csv", index_col=0)
    o["part"] = pd.read_csv(R / "partition.csv").iloc[0]
    o["clean"] = pd.read_csv(R / "cleaning.csv")
    o["nout"] = int(pd.read_csv(R / "outliers.csv").n_outliers.iloc[0])
    o["sumprice"] = pd.read_csv(R / "summary_price.csv")
    o["zone"] = pd.read_csv(R / "zone_price.csv")
    o["furn"] = pd.read_csv(R / "furnishing_price.csv")
    o["cor"] = pd.read_csv(R / "correlations.csv", index_col=0)
    o["vif4"] = pd.read_csv(R / "vif_model4.csv", index_col=0)
    o["vif5"] = pd.read_csv(R / "vif_model5.csv", index_col=0)
    o["anova"] = pd.read_csv(R / "anova_model5_model6.csv", index_col=0)
    o["elast"] = pd.read_csv(R / "elasticity.csv")
    o["summary6"] = (R / "summary_model6.txt").read_text()
    o["summary4"] = (R / "summary_model4.txt").read_text()
    o["rcode"] = (R / "JSK_Project.R").read_text()
    links = A / "listing_links.csv"   # page addresses on jskre.com (not used in the model)
    o["apt"]["link"] = o["apt"].ref.map(pd.read_csv(links).set_index("ref").link) if links.exists() else ""
    o["apt"]["link"] = o["apt"]["link"].fillna("")
    return o


o = load()
apt, coef, fit = o["apt"], o["coef"].set_index("Term"), o["fit"]
b = coef["Estimate"]
LOW, HIGH = (np.exp(-fit.sigma) - 1) * 100, (np.exp(fit.sigma) - 1) * 100   # one residual standard error
mape = o["comp"].loc["MODEL6", "MAPE"]


def zone_effect(z, area):
    """log difference vs B03 (central Beirut) at a given indoor area, from MODEL 6"""
    v = b.get("price_zone" + z, 0.0)
    if not z.startswith("B"):
        v -= b[LAB] * np.log(area)      # the Beirut slope term does not apply outside Beirut
    return v


# ================================================================ 1. the atlas
@st.cache_data
def atlas_html():
    cols = ["ref", "town", "price_zone", "latitude", "longitude", "price", "indoor_area_m2", "bedrooms", "bathrooms",
            "parking_spaces", "terrace_area_m2", "garden_area_m2", "balcony", "sea_view", "mountain_view", "pool",
            "helper_room", "storage_unit", "property_subtype", "furnishing", "beirut", "Predicted", "Gap_pct", "link", "Split"]
    d = apt[cols].copy()
    d["latitude"], d["longitude"] = d.latitude.round(5), d.longitude.round(5)
    d["Predicted"], d["Gap_pct"] = d.Predicted.round(0), d.Gap_pct.round(1)
    txt = ("ref", "town", "price_zone", "property_subtype", "furnishing", "link", "Split")
    num = [c for c in cols if c not in txt]
    d[num] = d[num].astype(float)
    payload = {"rows": d.values.tolist(), "coef": b.to_dict(), "mape": float(mape), "adjr2": float(fit.Adj_R2),
               "low": float(LOW), "high": float(HIGH), "zones": ZONES,
               "region": o["zone"][["price_zone", "price_m2"]].values.tolist(),
               "borders": json.loads((A / "lebanon_borders.json").read_text()),
               # governorate boundaries: geoBoundaries LBN ADM1 (gbOpen); buildings: (c) OpenStreetMap contributors (ODbL)
               "gov": json.loads((A / "lebanon_governorates.geojson").read_text()),
               "dist": json.loads((A / "lebanon_districts.geojson").read_text()),   # geoBoundaries LBN ADM2 (26 districts)
               "bld": json.loads((A / "beirut_buildings_osm.json").read_text())}
    return (A / "atlas.html").read_text().replace("__PAYLOAD__", json.dumps(payload, separators=(",", ":")))


components.html(atlas_html(), height=880, scrolling=False)


# ================================================================ helpers
def dark(fig, h=360):
    fig.update_layout(height=h, margin=dict(l=10, r=20, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color=INK, size=13), showlegend=False)
    fig.update_xaxes(gridcolor="rgba(255,255,255,.08)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.08)", zeroline=False)
    return fig


def interp(text):
    st.markdown(f'<div class="interp">{text}</div>', unsafe_allow_html=True)


def pct(x):
    return (np.exp(x) - 1) * 100



# ================================================================ 2. R results
st.markdown('<div class="sec"><h2>R results</h2><div class="sub">Everything below is read from the files written by '
            '<code>JSK_Project.R</code> (section 8). Nothing is re-estimated in Python.</div></div>', unsafe_allow_html=True)
_, mid, _ = st.columns([1, 30, 1])
with mid:
    t_val, t_data, t_comp, t_m6, t_diag, t_code = st.tabs(
        ["Value an apartment", "Data & exploration", "Model comparison", "Selected model (MODEL 6)",
         "Diagnostics & tree", "R code"])

    # ------------------------------------------------------------ valuation (R coefficients + R vcov)
    with t_val:
        left, right = st.columns([11, 9], gap="large")
        with left:
            c1, c2 = st.columns(2)
            # district -> town (neighbourhood) -> its price zone, as assigned in the data
            tz = apt.groupby(["district", "town"]).price_zone.first()
            nice = lambda t: t[:1].upper() + t[1:]
            dists = sorted(tz.index.get_level_values(0).unique())
            dist = c1.selectbox("District", dists, index=dists.index("Beirut"),
                                format_func=lambda d: {"El Metn": "Metn", "Kesrouane": "Keserwan"}.get(d, d))
            towns = sorted(tz.loc[dist].index, key=str.lower)
            town = c2.selectbox("Town / neighbourhood", towns, index=towns.index("Achrafieh") if "Achrafieh" in towns else 0,
                                format_func=nice)
            zone = tz.loc[(dist, town)]
            st.markdown(f'<div class="card" style="padding:10px 14px;margin:2px 0 8px"><span>Price zone used by the model</span>'
                        f'<b style="display:block;font-size:17px;color:#E9B866">{ZL(zone)}</b></div>', unsafe_allow_html=True)
            c1, c2 = st.columns(2)
            sqm = c1.number_input("Indoor area (m²)", 40, 1500, 200, step=10)
            nb = c2.number_input("Bedrooms", 1, 8, 3)
            nba = c1.number_input("Bathrooms", 1, 8, 3)
            park = c2.number_input("Parking spaces", 0, 7, 2)
            furn = c1.selectbox("Condition / furnishing", list(FURN), format_func=FURN.get)
            sub = c2.selectbox("Apartment type", list(SUBTYPE), format_func=SUBTYPE.get)
            ter = c1.number_input("Terrace (m², 0 = none)", 0, 600, 0, step=10)
            gar = c2.number_input("Garden (m², 0 = none)", 0, 2500, 0, step=10)
            st.markdown("Features")
            fc = st.columns(3)
            feats = {f: int(fc[i % 3].checkbox(n, value=f == "storage_unit", key="v_" + f)) for i, (f, n) in enumerate(BINARY)}
        # design vector in the same order as R's coefficients
        la = np.log(sqm)
        x = pd.Series(0.0, index=b.index)
        x["(Intercept)"], x[LA], x[LAB] = 1, la, la * zone.startswith("B")
        x["bedrooms"], x["bathrooms"], x["parking_spaces"] = nb, nba, park
        x[LT], x[LG] = np.log(ter + 1), np.log(gar + 1)
        if zone != "B03":
            x["price_zone" + zone] = 1
        if furn != "unfurnished":
            x["furnishing" + furn] = 1
        if sub != "standard apartment":
            x["property_subtype" + sub] = 1
        for f, v in feats.items():
            x[f] = v
        V = o["vcov"].loc[b.index, b.index].values
        yhat = float(x @ b)
        se_pred = np.sqrt(fit.sigma ** 2 + float(x.values @ V @ x.values))
        est, lo, hi = np.exp(yhat), np.exp(yhat - fit.t_crit * se_pred), np.exp(yhat + fit.t_crit * se_pred)
        extras = [(n, b[f]) for f, n in BINARY if feats[f]]
        if ter: extras.append((f"Terrace {ter} m²", b[LT] * np.log(ter + 1)))
        if gar: extras.append((f"Garden {gar} m²", b[LG] * np.log(gar + 1)))
        if furn != "unfurnished": extras.append((FURN[furn], b["furnishing" + furn]))
        if sub != "standard apartment": extras.append((SUBTYPE[sub], b["property_subtype" + sub]))
        base = yhat - sum(v for _, v in extras)
        with right:
            pos = (yhat - np.log(lo)) / (np.log(hi) - np.log(lo)) * 100
            steps = "".join(f"<div><span>× {np.exp(v):.3f} {n}</span><b>{pct(v):+.1f}%</b></div>" for n, v in extras)
            st.markdown(f"""<div class="valbox"><div class="s">MODEL 6 estimate · {nice(town)} ({zone}), {sqm} m²</div>
              <div class="p">${est:,.0f}</div><div class="s">${est / sqm:,.0f} per indoor m²</div>
              <div class="rng"><div class="dot" style="left:{pos:.0f}%"></div></div>
              <div class="rlab"><span>${lo:,.0f}</span><span>95% prediction interval</span><span>${hi:,.0f}</span></div>
              <div class="bd" style="margin-top:16px"><div><span>Size, rooms, parking & location (unfurnished, no extras)</span><b>${np.exp(base):,.0f}</b></div>{steps}</div>
              </div>""", unsafe_allow_html=True)
        interp(f"We are 95% confident that an apartment with these characteristics would be listed between "
               f"<b>${lo:,.0f}</b> and <b>${hi:,.0f}</b>. The interval uses R's coefficients, R's variance–covariance "
               f"matrix and t = {fit.t_crit:.3f} on {int(fit.df2)} degrees of freedom, so it matches "
               f"<code>predict(lm.fit6, newdata, interval=\"prediction\")</code>.")

    # ------------------------------------------------------------ data & exploration
    with t_data:
        cl = o["clean"]
        st.markdown("##### Cleaning steps")
        a, bb = st.columns([3, 2])
        a.dataframe(cl, hide_index=True, use_container_width=True)
        bb.markdown(f'<div class="card"><b class="v">{cl.Rows.iloc[-1]:,}</b><span>apartments used for modelling, '
                    f'from {cl.Rows.iloc[0]:,} listings collected</span></div>', unsafe_allow_html=True)
        interp(f"Every listing was audited against its live or saved JSK page (December 2026). 7 listings were removed because "
               f"their pages were unavailable, so price and room counts could not be verified, and 221 because at least one "
               f"field was blank or unknown. Price, bedrooms and bathrooms follow the advertised JSK summary, and "
               f"<code>indoor_area_m2</code> uses the stated indoor area, so terraces and gardens are measured separately. "
               f"The 1.5×IQR rule on log(price per m²) flags {o['nout']} listings, mostly in Downtown Beirut (B01) or large "
               f"high-end units. Because every one was verified, they are real asking prices and were kept; "
               f"<code>price_zone</code> captures the Downtown premium.")
        sp = o["sumprice"].set_index("Statistic")
        st.markdown("##### Asking price")
        st.image(str(R / "plot_hist.png"), use_container_width=True)
        interp(f"On average an apartment is listed at <b>${sp.loc['Mean', 'price']:,.0f}</b>, and prices typically "
               f"deviate by <b>${sp.loc['SD', 'price']:,.0f}</b> from the mean. 25% of apartments ask up to "
               f"${sp.loc['1st Qu.', 'price']:,.0f} and 25% ask more than ${sp.loc['3rd Qu.', 'price']:,.0f}. "
               f"The histogram of price is strongly right-skewed, while log(price) is close to bell-shaped. This is why "
               f"the models use log(price).")
        st.image(str(R / "plot_qq.png"), use_container_width=True)
        interp("The Q-Q plot of price bends away from the line at both tails, so price is not normal. "
               "log(price) follows the line closely, which confirms the log transformation.")
        st.markdown("##### Price per m² by price zone, furnishing and sea view")
        st.image(str(R / "plot_boxplots.png"), use_container_width=True)
        zg = o["zone"].copy().sort_values("price_m2", ascending=False)
        zg.insert(1, "Area", zg.price_zone.map(ZONES))
        fu = o["furn"].set_index("furnishing").price_m2
        interp(f"The zone boxplots are clearly shifted, so price per m² is associated with location. Downtown & Saifi (B01) "
               f"averages <b>${zg.price_m2.iloc[0]:,.0f}</b> per m², against ${zg.set_index('price_zone').loc['B03', 'price_m2']:,.0f} "
               f"in Achrafieh, Hamra & Verdun (B03) and ${zg.price_m2.iloc[-1]:,.0f} in {zg.Area.iloc[-1]} ({zg.price_zone.iloc[-1]}). "
               f"High-end furnished apartments ask ${fu['high-end']:,.0f} per m² on average, against ${fu['unfurnished']:,.0f} "
               f"for unfurnished ones. The sea-view boxes are also shifted up.")
        st.dataframe(zg.rename(columns={"price_zone": "Zone", "price_m2": "Avg price per m² ($)"}), hide_index=True,
                     use_container_width=True, column_config={"Avg price per m² ($)": st.column_config.NumberColumn(format="localized")})
        st.markdown("##### Relationships between the numeric variables")
        st.image(str(R / "plot_scatter.png"), use_container_width=True)
        cr = o["cor"]
        st.dataframe(cr, use_container_width=True)
        interp(f"Price and indoor area have a strong positive correlation (r = {cr.loc['price', 'indoor_area_m2']:.3f}): larger "
               f"apartments ask more. Distance from Beirut is negatively correlated with price "
               f"(r = {cr.loc['price', 'dist_to_beirut']:.3f}), and price per m² falls as distance grows. Terrace and garden "
               f"area are only weakly correlated with price on their own (r = {cr.loc['price', 'terrace_area_m2']:.3f} and "
               f"{cr.loc['price', 'garden_area_m2']:.3f}), because most apartments have neither.")

    # ------------------------------------------------------------ model comparison
    with t_comp:
        cp = o["comp"].copy()
        names = {"MODEL1": "M1 Size only", "MODEL2": "M2 Linear, all predictors", "MODEL3": "M3 Log-log (price, area)",
                 "MODEL4": "M4 M3 + log terrace & garden", "MODEL5": "M5 Log-log, reduced",
                 "MODEL6": "M6 M5 + log(Area)×Beirut", "MODEL7": "M7 Regression tree"}
        cp.index = [names[i] for i in cp.index]
        if "Predictors" in cp.columns:
            cp["Predictors"] = cp.Predictors.astype(int)
        else:
            st.warning("r_outputs/model_comparison.csv is an older version (no Predictors column). "
                       "Upload the new r_outputs folder from the zip.")
        a, bb = st.columns([1, 1], gap="large")
        with a:
            st.markdown(f"##### Validation errors (n = {int(o['part'].n_val)})")
            st.dataframe(cp, use_container_width=True,
                         column_config={"Predictors": st.column_config.NumberColumn("Predictors", format="%d"),
                                        "MAPE": st.column_config.NumberColumn("MAPE (%)", format="%.2f"),
                                        "MAE": st.column_config.NumberColumn("MAE ($)", format="localized"),
                                        "RMSE": st.column_config.NumberColumn("RMSE ($)", format="localized")})
            st.caption(f"Training set: {int(o['part'].n_train)} apartments · validation set: {int(o['part'].n_val)} "
                       f"(set.seed(100), 70/30). Mean validation price: ${o['part'].mean_validation_price:,.0f}. "
                       f"Predictors = number of variables in the model (a categorical variable such as price_zone counts once; "
                       f"the interaction counts as one). For the tree: variables used in its splits.")
        with bb:
            fig = go.Figure(go.Bar(x=cp.MAPE, y=cp.index, orientation="h",
                                   marker_color=[GOLD if i.startswith("M6") else "#51627E" for i in cp.index],
                                   text=[f"{v:.2f}%" for v in cp.MAPE], textposition="outside"))
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, cp.MAPE.max() * 1.2], ticksuffix="%", title="MAPE (lower is better)")
            st.plotly_chart(dark(fig, 330), use_container_width=True)
        m2, m3, m4, m5, m6 = cp.iloc[1], cp.iloc[2], cp.iloc[3], cp.iloc[4], cp.iloc[5]
        interp(f"Taking the log of price and of area (M2 → M3) brings by far the largest improvement: MAPE falls from "
               f"{m2.MAPE:.2f}% to {m3.MAPE:.2f}% and RMSE from ${m2.RMSE:,.0f} to ${m3.RMSE:,.0f}. Taking the log of terrace and "
               f"garden area (M4) raises adjusted R² and lowers RMSE slightly. MODEL 3 and MODEL 4 are within about $500 of MODEL 6 "
               f"on MAE and RMSE, but both contain dist_to_beirut with VIF above 10 (multicollinearity, below), so their "
               f"coefficients are not reliable. MODEL 6 has the lowest MAPE of all seven models ({m6.MAPE:.2f}%), and among the "
               f"models without multicollinearity (M5, M6) it is best on all three measures, using only "
               f"{int(m6.get('Predictors', 16))} predictors, so it is selected. On average its predictions deviate from the actual asking "
               f"price by {m6.MAPE:.1f}%. The regression tree performs worse than every log model.")

        def vif_table(v):
            """vif() prints GVIF for every variable: VIF for numeric ones (Df = 1), GVIF for categorical ones"""
            cat = v.Df > 1
            return pd.DataFrame({"Type": np.where(cat, "categorical", "numeric"),
                                 "VIF": np.where(cat, np.nan, v.GVIF),
                                 "GVIF": np.where(cat, v.GVIF, np.nan),
                                 "Df": v.Df,
                                 "GVIF^(1/(2·Df))": np.where(cat, v["GVIF^(1/(2*Df))"], np.nan)}, index=v.index
                                ).map(lambda z: "–" if isinstance(z, float) and np.isnan(z) else f"{z:.3f}" if isinstance(z, float) else z)
        st.markdown("##### Multicollinearity (Topic 6): why distance to Beirut was removed")
        a, bb = st.columns(2)
        a.markdown("**vif(lm.fit4)**: all predictors")
        a.dataframe(vif_table(o["vif4"]), use_container_width=True, height=420)
        bb.markdown("**vif(lm.fit5)**: reduced model, without distance")
        bb.dataframe(vif_table(o["vif5"]), use_container_width=True, height=420)
        v4, v5 = o["vif4"], o["vif5"]
        num5, cat5 = v5[v5.Df == 1], v5[v5.Df > 1]
        interp(f"For a numeric variable (Df = 1) R's GVIF is exactly the usual VIF, compared with 10. For a categorical "
               f"variable with several dummies, GVIF grows with the number of dummies, so it is adjusted to "
               f"GVIF^(1/(2·Df)) and compared with √10 ≈ 3.16 (the same rule as VIF = 10).<br>"
               f"In MODEL 4, dist_to_beirut has VIF = <b>{v4.loc['dist_to_beirut', 'GVIF']:.2f}</b>, above 10. price_zone has a "
               f"large raw GVIF ({v4.loc['price_zone', 'GVIF']:.1f}) only because it has 17 dummies; its adjusted value is "
               f"{v4.loc['price_zone', 'GVIF^(1/(2*Df))']:.2f}, below 3.16. Distance and price zone measure the same thing, "
               f"because each zone covers a fixed distance band from Beirut. price_zone was kept because it is finer (it "
               f"separates the coast from the mountains at the same distance), and distance was removed. In MODEL 5 every "
               f"VIF is below {num5.GVIF.max():.1f} and every adjusted GVIF is below {cat5['GVIF^(1/(2*Df))'].max():.2f}, so "
               f"multicollinearity is no longer a concern.")
        m4p = {t: float(m.group(1)) for t in ["new_building", "renovated", "reception"]
               if (m := re.search(rf"^{t}\s+\S+\s+\S+\s+\S+\s+([0-9.e-]+)", o["summary4"], re.M))}
        interp("Predictors that are not significant in MODEL 4 (p > 0.05) were also removed: "
               + ", ".join(f"<b>{t}</b> (p = {p:.3f})" for t, p in m4p.items())
               + ". Holding size, location and the other features constant, they add nothing significant. "
               "property_subtype and furnishing were kept because some of their levels are significant (duplex, basic, "
               "high-end and unfinished).")
        st.markdown("##### Partial F-test: does the log(Area) × Beirut interaction help?")
        an = o["anova"].copy()
        an.index = ["MODEL 5", "MODEL 6"]
        st.dataframe(an, use_container_width=True)
        F_, p_ = an["F"].iloc[1], an["Pr(>F)"].iloc[1]
        interp(f"F = {F_:.2f} with p-value = {p_:.2e} < 0.05, so we reject H0: the interaction is significant. "
               f"An extra square metre raises the asking price by a different percentage inside Beirut than outside, and "
               f"MODEL 6 is preferred over MODEL 5. An interaction with all 18 price zones was also tried; it adds 17 terms, "
               f"several zones have fewer than 15 training listings, and its validation RMSE was worse.")

    # ------------------------------------------------------------ MODEL 6
    with t_m6:
        k1, k2, k3, k4 = st.columns(4)
        for c, (v, l) in zip([k1, k2, k3, k4], [(f"{fit.Adj_R2:.4f}", "adjusted R²"), (f"{fit.F:.1f}", "F-statistic"),
                                                 ("< 2.2e-16", "p-value of the F-test"), (f"{fit.sigma:.3f}", "residual standard error (log)")]):
            c.markdown(f'<div class="card"><b class="v">{v}</b><span>{l}</span></div>', unsafe_allow_html=True)
        interp(f"Around <b>{fit.Adj_R2 * 100:.1f}%</b> of the variation in log asking price is explained by the "
               f"predictors (adjusted R²). The F-test p-value is below 0.05, so at least one predictor is significant "
               f"and the model is useful.")
        st.markdown("##### summary(lm.fit6)")
        st.code(o["summary6"], language="text")
        st.markdown("##### Effect of each feature on asking price · exp(coef) and exp(confint)")
        rows = {"pool": "Pool", "sea_view": "Sea view", "bathrooms": "Bathroom (+1)", "parking_spaces": "Parking space (+1)",
                "storage_unit": "Storage unit", "helper_room": "Helper room", "balcony": "Balcony", "mountain_view": "Mountain view",
                "bedrooms": "Bedroom (+1, same area)", "furnishinghigh-end": "Furnished · high-end", "furnishingstandard": "Furnished · standard",
                "furnishingbasic": "Furnished · basic", "furnishingunfinished": "Unfinished", "property_subtypeduplex": "Duplex",
                "property_subtypepenthouse": "Penthouse", "property_subtypetriplex": "Triplex"}
        e = pd.DataFrame({"Feature": list(rows.values()),
                          "e": [pct(b[r]) for r in rows],
                          "lo": [(coef.loc[r, "2.5 %"] - 1) * 100 for r in rows],
                          "hi": [(coef.loc[r, "97.5 %"] - 1) * 100 for r in rows],
                          "p": [coef.loc[r, "Pr(>|t|)"] for r in rows]}).sort_values("e")
        fig = go.Figure(go.Bar(x=e.e, y=e.Feature, orientation="h",
                               marker_color=[("#51627E" if p > 0.05 else GREEN if v > 0 else RED) for v, p in zip(e.e, e.p)],
                               error_x=dict(type="data", symmetric=False, array=e.hi - e.e, arrayminus=e.e - e.lo,
                                            color="#8A94A6", thickness=1.6, width=4),
                               hovertemplate="%{y}: %{x:+.1f}%<extra></extra>"))
        fig.update_xaxes(ticksuffix="%")
        st.plotly_chart(dark(fig, 520), use_container_width=True)
        st.caption("Grey bars are not significant (p > 0.05). Furnishing levels are compared with unfurnished, apartment types with a standard apartment.")
        r = e.set_index("Feature")
        ci = lambda n: f"between {r.loc[n, 'lo']:.1f}% and {r.loc[n, 'hi']:.1f}%"
        interp(f"Holding all other variables constant:<br>"
               f"• We are 95% confident that a <b>pool</b> raises the asking price by {ci('Pool')}.<br>"
               f"• We are 95% confident that a <b>sea view</b> raises it by {ci('Sea view')}.<br>"
               f"• Each additional <b>bathroom</b> raises it by {ci('Bathroom (+1)')}, and each <b>parking space</b> by {ci('Parking space (+1)')}.<br>"
               f"• A <b>high-end furnished</b> apartment asks {ci('Furnished · high-end')} more than an unfurnished one, while "
               f"a <b>basic</b> one asks {-r.loc['Furnished · basic', 'hi']:.1f}% to {-r.loc['Furnished · basic', 'lo']:.1f}% less; "
               f"standard furnishing makes no significant difference.<br>"
               f"• <b>Unfinished</b> (off-plan / under-construction) apartments ask {ci('Unfinished')} more than unfurnished "
               f"finished ones, which probably reflects that they are in brand-new projects.<br>"
               f"• Each additional <b>bedroom</b> in the same area lowers the price by {-r.loc['Bedroom (+1, same area)', 'hi']:.1f}% to "
               f"{-r.loc['Bedroom (+1, same area)', 'lo']:.1f}%, because the rooms get smaller.<br>"
               f"• Duplex, balcony and mountain view have negative effects. These probably capture features that are not in "
               f"the data, such as older or mountain buildings, which is a limitation.")
        tl, gl = b[LT], b[LG]
        interp(f"<b>Terrace and garden</b> enter as log(m² + 1). A terrace of 50 m² raises the asking price by about "
               f"{pct(tl * np.log(51)):.1f}% and one of 100 m² by about {pct(tl * np.log(101)):.1f}%. A garden of 50 m² raises it by "
               f"about {pct(gl * np.log(51)):.1f}% and one of 200 m² by about {pct(gl * np.log(201)):.1f}%. Outdoor space is worth far "
               f"less per m² than indoor space.")
        st.markdown("##### Size and location")
        el = o["elast"]
        sz = [100, 200, 300]
        zt = pd.DataFrame({"Zone": [ZL(z) for z in ZONES]} |
                          {f"vs B03 at {a} m²": [("reference" if z == "B03" else f"{pct(zone_effect(z, a)):+.0f}%") for z in ZONES] for a in sz})
        st.dataframe(el.round(3), hide_index=True, use_container_width=True)
        interp(f"Outside Beirut, a 1% increase in indoor area raises the asking price by about <b>{el.Elasticity.iloc[0]:.2f}%</b>. "
               f"Inside Beirut it raises it by about <b>{el.Elasticity.iloc[1]:.2f}%</b> (log(area) coefficient + interaction), "
               f"so extra space is worth relatively more in Beirut, and the gap between Beirut and the rest of the country "
               f"grows with apartment size.")
        st.dataframe(zt, hide_index=True, use_container_width=True)
        z200 = {z: pct(zone_effect(z, 200)) for z in ZONES if z != "B03"}
        interp(f"Compared with an otherwise identical 200 m² apartment in Achrafieh, Hamra & Verdun (B03), Downtown & Saifi "
               f"asks {z200['B01']:+.0f}%, Antelias, Dbayeh & Naccache {z200['M02']:+.0f}%, Jounieh, Kaslik & Zouk "
               f"{z200['K01']:+.0f}% and Koura & Chekka {z200['N02']:+.0f}%.")
        with st.expander("Full coefficient table (coefficients_model6.csv)"):
            st.dataframe(o["coef"].round(4), hide_index=True, use_container_width=True)

    # ------------------------------------------------------------ diagnostics
    with t_diag:
        st.markdown("##### plot(lm.fit6)")
        st.image(str(R / "plot_diagnostics.png"), use_container_width=True)
        interp("<b>Residuals vs Fitted:</b> the points are scattered randomly around 0 with a flat red line, so the "
               "linearity assumption holds.<br><b>Normal Q-Q:</b> the residuals follow the line closely, with some "
               "deviation at the tails, so normality is reasonable.<br><b>Scale-Location:</b> the spread is roughly "
               "constant across fitted values, so there is no strong heteroscedasticity. This is the benefit of the "
               "log transformation.<br><b>Residuals vs Leverage:</b> no point lies beyond Cook's distance, so no single "
               "apartment drives the results.")
        st.markdown("##### Pruned regression tree (MODEL 7)")
        st.image(str(R / "plot_tree.png"), use_container_width=True)
        interp("The tree was grown with cp = 0.001 and pruned at the cp with the minimum cross-validated error (xerror). "
               "Its first splits are on indoor area and price zone, which confirms that size and location are the main drivers. "
               "It still has a higher validation MAPE than the log-log regressions.")

    # ------------------------------------------------------------ R code
    with t_code:
        st.download_button("Download JSK_Project.R", o["rcode"], "JSK_Project.R")
        st.code(o["rcode"], language="r")

st.markdown(f"""<div class="foot">MSBA 310 · American University of Beirut · John Naassan, Joy Khalil, Anthony Chamoun ·
Listings: JSK Real Estate (jskre.com), audited December 2026 · Imagery: Esri World Imagery · Boundaries: geoBoundaries · Buildings: © OpenStreetMap contributors · All model results produced in R (JSK_Project.R).
These are asking prices, not transaction prices. Floor and building age are not in the data.</div>""",
            unsafe_allow_html=True)
