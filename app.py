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
    if marker == "atlas.html":   # if several copies were uploaded, use the one with the newest "map version" date
        def version(p):
            m = re.search(r"map version (\d{4}-\d{2}-\d{2})", p.read_text(errors="ignore"))
            return m.group(1) if m else "0000-00-00"
        hits = sorted(hits, key=lambda p: (version(p), -len(p.parts)), reverse=True)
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
.interp {{font-size:15.5px; line-height:1.6;}} .interp .ih {{font-weight:700; font-size:16px; margin-bottom:4px; color:#000;}}
.interp ul {{margin:4px 0 2px 0; padding-left:20px;}} .interp li {{margin:3px 0;}}
.steps td, .steps th {{padding:7px 10px; border-bottom:1px solid rgba(255,255,255,.1); vertical-align:top; font-size:14px;}}
.steps th {{text-align:left; color:#C9D2E0;}} .steps {{border-collapse:collapse; width:100%; margin:6px 0 12px;}}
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
def files_signature(*folders):
    """Changes whenever any file in these folders changes, so the cached data and map are rebuilt after an upload."""
    return tuple(sorted((str(p), p.stat().st_size, int(p.stat().st_mtime)) for f in folders for p in Path(f).rglob("*") if p.is_file()))


@st.cache_data
def load(signature):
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


o = load(files_signature(R, A))
apt, coef, fit = o["apt"], o["coef"].set_index("Term"), o["fit"]
b = coef["Estimate"]
LOW, HIGH = (np.exp(-fit.sigma) - 1) * 100, (np.exp(fit.sigma) - 1) * 100   # one residual standard error
mape = o["comp"].loc["MODEL6", "MAPE"]
rmse = o["comp"].loc["MODEL6", "RMSE"]


def zone_effect(z, area):
    """log difference vs B03 (central Beirut) at a given indoor area, from MODEL 6"""
    v = b.get("price_zone" + z, 0.0)
    if not z.startswith("B"):
        v -= b[LAB] * np.log(area)      # the Beirut slope term does not apply outside Beirut
    return v


# ================================================================ 1. the atlas
@st.cache_data
def atlas_html(signature):
    cols = ["ref", "town", "price_zone", "latitude", "longitude", "price", "indoor_area_m2", "bedrooms", "bathrooms",
            "parking_spaces", "terrace_area_m2", "garden_area_m2", "balcony", "sea_view", "mountain_view", "pool",
            "helper_room", "storage_unit", "property_subtype", "furnishing", "beirut", "Predicted", "Gap_pct", "link", "Split"]
    d = apt[cols].copy()
    d["latitude"], d["longitude"] = d.latitude.round(5), d.longitude.round(5)
    d["Predicted"], d["Gap_pct"] = d.Predicted.round(0), d.Gap_pct.round(1)
    txt = ("ref", "town", "price_zone", "property_subtype", "furnishing", "link", "Split")
    num = [c for c in cols if c not in txt]
    d[num] = d[num].astype(float)
    payload = {"rows": d.values.tolist(), "coef": b.to_dict(), "mape": float(mape), "rmse": float(rmse), "adjr2": float(fit.Adj_R2),
               "low": float(LOW), "high": float(HIGH), "zones": ZONES,
               "region": o["zone"][["price_zone", "price_m2"]].values.tolist(),
               "borders": json.loads((A / "lebanon_borders.json").read_text()),
               # governorate boundaries: geoBoundaries LBN ADM1 (gbOpen); buildings: (c) OpenStreetMap contributors (ODbL)
               "gov": json.loads((A / "lebanon_governorates.geojson").read_text()),
               "dist": json.loads((A / "lebanon_districts.geojson").read_text()),   # geoBoundaries LBN ADM2 (26 districts)
               "bld": json.loads((A / "beirut_buildings_osm.json").read_text())}
    return (A / "atlas.html").read_text().replace("__PAYLOAD__", json.dumps(payload, separators=(",", ":")))


components.html(atlas_html(files_signature(R, A)), height=880, scrolling=False)


# ================================================================ helpers
def dark(fig, h=360):
    fig.update_layout(height=h, margin=dict(l=10, r=20, t=30, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(color=INK, size=13), showlegend=False)
    fig.update_xaxes(gridcolor="rgba(255,255,255,.08)", zeroline=False)
    fig.update_yaxes(gridcolor="rgba(255,255,255,.08)", zeroline=False)
    return fig


def interp(text, title=None):
    head = f'<div class="ih">{title}</div>' if title else ""
    st.markdown(f'<div class="interp">{head}{text}</div>', unsafe_allow_html=True)


def pct(x):
    return (np.exp(x) - 1) * 100



# ================================================================ 2. R results
st.markdown('<div class="sec"><h2>R results</h2></div>', unsafe_allow_html=True)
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
            st.caption(f"Price zone: **{zone}**")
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
        interp(f"<ul><li>We are 95% confident that an apartment with these characteristics would be listed between "
               f"<b>${lo:,.0f}</b> and <b>${hi:,.0f}</b>.</li><li>The middle value, <b>${est:,.0f}</b>, is the model's best "
               f"estimate; the breakdown on the right shows how each feature moves it.</li>"
               f"<li>The range is wide because the model cannot see floor, building age or condition: the agent adjusts within it.</li></ul>",
               "Reading the estimate")

    # ------------------------------------------------------------ data & exploration
    with t_data:
        cl = o["clean"]
        st.markdown("##### Cleaning steps")
        a, bb = st.columns([3, 2])
        a.dataframe(cl, hide_index=True, use_container_width=True)
        bb.markdown(f'<div class="card"><b class="v">{cl.Rows.iloc[-1]:,}</b><span>apartments used for modelling, '
                    f'from {cl.Rows.iloc[0]:,} listings collected</span></div>', unsafe_allow_html=True)
        interp(f"<ul><li>Every listing was checked against its JSK page (December 2026).</li>"
               f"<li>7 listings were removed because their pages were unavailable, and 221 because at least one field was blank "
               f"or unknown.</li><li>Indoor area excludes terraces and gardens, which are measured separately in m².</li>"
               f"<li>{o['nout']} listings look extreme (1.5×IQR rule on price per m²), mostly in Downtown Beirut. They were verified "
               f"on the JSK site, so they are real prices and were kept.</li></ul>", "How the data were cleaned")
        sp = o["sumprice"].set_index("Statistic")
        st.markdown("##### Asking price")
        st.image(str(R / "plot_hist.png"), use_container_width=True)
        interp(f"<ul><li>The average apartment asks <b>${sp.loc['Mean', 'price']:,.0f}</b>; prices typically deviate by "
               f"<b>${sp.loc['SD', 'price']:,.0f}</b> from that average.</li>"
               f"<li>A quarter of apartments ask less than ${sp.loc['1st Qu.', 'price']:,.0f}, and a quarter more than "
               f"${sp.loc['3rd Qu.', 'price']:,.0f}.</li>"
               f"<li>Price is strongly right-skewed (a few very expensive apartments), while log(price) is bell-shaped. "
               f"<b>This is why the models use log(price).</b></li></ul>", "Asking price")
        st.image(str(R / "plot_qq.png"), use_container_width=True)
        interp("<ul><li>Price bends away from the line at both ends, so it is not normal.</li>"
               "<li>log(price) follows the line closely, which confirms the log transformation.</li></ul>", "Q-Q plots")
        st.markdown("##### Price per m² by price zone, furnishing and sea view")
        st.image(str(R / "plot_boxplots.png"), use_container_width=True)
        zg = o["zone"].copy().sort_values("price_m2", ascending=False)
        zg.insert(1, "Area", zg.price_zone.map(ZONES))
        fu = o["furn"].set_index("furnishing").price_m2
        interp(f"<ul><li><b>Location:</b> Downtown & Saifi (B01) averages <b>${zg.price_m2.iloc[0]:,.0f}</b> per m², "
               f"Achrafieh, Hamra & Verdun (B03) ${zg.set_index('price_zone').loc['B03', 'price_m2']:,.0f}, and "
               f"{zg.Area.iloc[-1]} ({zg.price_zone.iloc[-1]}) only ${zg.price_m2.iloc[-1]:,.0f}.</li>"
               f"<li><b>Furnishing:</b> high-end furnished apartments ask ${fu['high-end']:,.0f} per m², against "
               f"${fu['unfurnished']:,.0f} for unfurnished ones.</li>"
               f"<li><b>Sea view:</b> no difference at first sight, because most sea-view apartments are in cheaper Keserwan and "
               f"Jbeil. Once location is held constant in the regression, a sea view adds about 12%.</li></ul>", "What the boxplots show")
        st.dataframe(zg.rename(columns={"price_zone": "Zone", "price_m2": "Avg price per m² ($)"}), hide_index=True,
                     use_container_width=True, column_config={"Avg price per m² ($)": st.column_config.NumberColumn(format="localized")})
        st.markdown("##### Relationships between the numeric variables")
        st.image(str(R / "plot_scatter.png"), use_container_width=True)
        cr = o["cor"]
        st.dataframe(cr, use_container_width=True)
        interp(f"<ul><li><b>Area:</b> strong positive correlation with price (r = {cr.loc['price', 'indoor_area_m2']:.3f}): "
               f"bigger apartments ask more.</li><li><b>Distance from Beirut:</b> negative (r = {cr.loc['price', 'dist_to_beirut']:.3f}): "
               f"prices fall farther from Beirut.</li><li><b>Terrace and garden area:</b> weak on their own "
               f"(r = {cr.loc['price', 'terrace_area_m2']:.3f} and {cr.loc['price', 'garden_area_m2']:.3f}), because most apartments "
               f"have neither.</li></ul>", "Correlations")

    # ------------------------------------------------------------ model comparison
    with t_comp:
        cp = o["comp"].copy()
        names = {"MODEL1": "M1 Size only", "MODEL2": "M2 Linear, all predictors", "MODEL3": "M3 Log-log (price, area)",
                 "MODEL4": "M4 M3 + log terrace & garden", "MODEL5": "M5 Log-log, reduced",
                 "MODEL6": "M6 M5 + log(Area)×Beirut", "MODEL7": "M7 Regression tree"}
        cp.index = [names[i] for i in cp.index]
        if "Predictors" in cp.columns:
            cp["Predictors"] = cp.Predictors.astype(int)
            cp = cp[["Predictors", "RMSE", "MAE", "MAPE"]]
        else:
            st.warning("r_outputs/model_comparison.csv is an older version (no Predictors column). "
                       "Upload the new r_outputs folder from the zip.")
        m1, m2, m3, m4, m5, m6, m7 = (cp.iloc[i] for i in range(7))
        npart = o["part"]

        # 1. how models are judged
        st.markdown("##### How we judge the models: RMSE")
        interp(f"<ul><li>The data were split at random (<code>set.seed(100)</code>): <b>{int(npart.n_train)}</b> apartments "
               f"(70%) to build each model and <b>{int(npart.n_val)}</b> (30%) kept aside to test it, like new listings the "
               f"model has never seen.</li>"
               f"<li>Each model predicts the price of the {int(npart.n_val)} test apartments, and we measure how far the "
               f"predictions are from the real asking prices.</li>"
               f"<li><b>RMSE</b> (root mean squared error) is our main measure. It is the typical error in dollars, and because "
               f"errors are squared, big mistakes count much more than small ones. For JSK the big mistakes are the costly "
               f"ones: mispricing a $2M apartment by 20% loses far more than the same mistake on a $150k flat.</li>"
               f"<li><b>MAE</b> (average error in $) and <b>MAPE</b> (average error in %) are shown alongside it.</li>"
               f"<li>Lower is better for all three. The average test apartment asks ${npart.mean_validation_price:,.0f}.</li></ul>",
               "Step 1 · How the models are compared")

        # 2. how models were built
        st.markdown("##### How we built the models, step by step")
        steps = [
            ("M1", "Indoor area and room counts", "How well does the baseline model predict price?",
             f"RMSE ${m1.RMSE:,.0f}. Size matters, but leaves most of the price unexplained."),
            ("M2", "+ all 16 other predictors (location, type, furnishing, outdoor space, amenities)", "Price depends on much more than size.",
             f"RMSE ${m2.RMSE:,.0f}. Better, but price is very right-skewed ($48k to $7.3M) and the errors grow with the price."),
            ("M3", "Price → log(price), area → log(area)", "Logs make the skewed price bell-shaped, keep errors even across cheap and expensive "
             "apartments, and turn effects into percentages.",
             f"RMSE ${m3.RMSE:,.0f}: the biggest improvement of all."),
            ("M4", "Terrace m² and garden m² → log(m² + 1)", "They are also skewed and mostly 0; +1 keeps log(0+1) = 0 for apartments without one.",
             f"RMSE ${m4.RMSE:,.0f}, adjusted R² up slightly. But distance to Beirut has VIF 31 (> 10): it overlaps with price zone."),
            ("M5", "Removed distance to Beirut; removed new building, renovated, reception", "Distance duplicates price zone (each zone sits at a "
             "fixed distance from Beirut). The other three were not significant (p > 0.05).",
             f"RMSE ${m5.RMSE:,.0f}: almost unchanged, so nothing useful was lost, and all VIFs are now below 4."),
            ("M6", "+ interaction log(area) × Beirut", "Is an extra m² worth more in Beirut than elsewhere? Partial F-test: "
             f"F = {o['anova']['F'].iloc[1]:.1f}, p < 0.001, so yes.",
             f"RMSE ${m6.RMSE:,.0f}: better than M5, with the lowest MAPE of all."),
            ("M7", "Regression tree (all 19 predictors)", "A different method, to check whether splitting apartments into groups beats "
             "the regression.",
             f"RMSE ${m7.RMSE:,.0f}: clearly worse, so the regression is kept.")]
        rows = "".join(f"<tr><td><b>{m}</b></td><td>{c}</td><td>{w}</td><td>{r}</td></tr>" for m, c, w, r in steps)
        st.markdown(f'<table class="steps"><tr><th>Model</th><th>What changed</th><th>Why</th><th>Result</th></tr>{rows}</table>',
                    unsafe_allow_html=True)

        # 3. results
        st.markdown(f"##### Validation errors (n = {int(npart.n_val)})")
        a, bb = st.columns([1, 1], gap="large")
        with a:
            st.dataframe(cp, use_container_width=True,
                         column_config={"Predictors": st.column_config.NumberColumn("Predictors", format="%d"),
                                        "MAPE": st.column_config.NumberColumn("MAPE (%)", format="%.2f"),
                                        "MAE": st.column_config.NumberColumn("MAE ($)", format="localized"),
                                        "RMSE": st.column_config.NumberColumn("RMSE ($)", format="localized")})
            st.caption("Predictors = number of variables in the model (a categorical variable such as price_zone counts once; "
                       "the interaction counts as one). For the tree: variables used in its splits.")
        with bb:
            fig = go.Figure(go.Bar(x=cp.RMSE, y=cp.index, orientation="h",
                                   marker_color=[GOLD if i.startswith("M6") else "#51627E" for i in cp.index],
                                   text=[f"${v:,.0f}" for v in cp.RMSE], textposition="outside"))
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, cp.RMSE.max() * 1.25], tickprefix="$", title="RMSE on the test set (lower is better)")
            st.plotly_chart(dark(fig, 330), use_container_width=True)
        interp(f"<ul><li><b>MODEL 6 is selected.</b></li>"
               f"<li>Model 4 achieved the lowest RMSE (${m4.RMSE:,.0f}), about ${m6.RMSE - m4.RMSE:,.0f} lower than Model 6 "
               f"(${m6.RMSE:,.0f}). However, distance to Beirut had a VIF above 10 in Model 4, so its coefficient should be "
               f"interpreted cautiously. Given the small difference in prediction error, Model 6 is preferable for interpretation "
               f"since it resolves the multicollinearity concern.</li>"
               f"<li>Among the models without this problem, MODEL 6 has the lowest RMSE (${m6.RMSE:,.0f} vs ${m5.RMSE:,.0f} for "
               f"MODEL 5), and also the lowest MAE and MAPE.</li>"
               f"<li>In plain words: on apartments it has never seen, MODEL 6 is typically off by about ${m6.MAE / 1000:,.0f}k, or "
               f"{m6.MAPE:.0f}% of the price.</li></ul>", "Which model wins and why")

        def vif_table(v):
            """vif() prints GVIF for every variable: VIF for numeric ones (Df = 1), GVIF for categorical ones"""
            cat = v.Df > 1
            return pd.DataFrame({"Type": np.where(cat, "categorical", "numeric"),
                                 "VIF": np.where(cat, np.nan, v.GVIF),
                                 "GVIF": np.where(cat, v.GVIF, np.nan),
                                 "Df": v.Df,
                                 "GVIF^(1/(2·Df))": np.where(cat, v["GVIF^(1/(2*Df))"], np.nan)}, index=v.index
                                ).map(lambda z: "–" if isinstance(z, float) and np.isnan(z) else f"{z:.3f}" if isinstance(z, float) else z)
        st.markdown("##### Multicollinearity: why distance to Beirut was removed")
        a, bb = st.columns(2)
        a.markdown("**vif(lm.fit4)**: all predictors")
        a.dataframe(vif_table(o["vif4"]), use_container_width=True, height=420)
        bb.markdown("**vif(lm.fit5)**: reduced model, without distance")
        bb.dataframe(vif_table(o["vif5"]), use_container_width=True, height=420)
        v4, v5 = o["vif4"], o["vif5"]
        num5, cat5 = v5[v5.Df == 1], v5[v5.Df > 1]
        interp(f"<ul><li><b>Rule:</b> a numeric variable is a problem when its VIF is above 10. A categorical variable is judged "
               f"with GVIF^(1/(2·Df)) above √10 ≈ 3.16, because its raw GVIF grows with the number of categories.</li>"
               f"<li><b>dist_to_beirut: VIF = {v4.loc['dist_to_beirut', 'GVIF']:.1f}</b>, far above 10. Distance and price zone "
               f"carry the same information, since each zone sits at a fixed distance from Beirut.</li>"
               f"<li>price_zone's raw GVIF ({v4.loc['price_zone', 'GVIF']:.1f}) is high only because it has 17 categories; its "
               f"adjusted value is {v4.loc['price_zone', 'GVIF^(1/(2*Df))']:.2f}, which is fine.</li>"
               f"<li>We kept price zone: it is finer (coast vs mountain at the same distance) and the zones were set with a "
               f"real-estate expert. After removing distance (MODEL 5), every VIF is below {num5.GVIF.max():.1f}.</li></ul>",
               "Reading the VIF tables")
        m4p = {t: float(m.group(1)) for t in ["new_building", "renovated", "reception"]
               if (m := re.search(rf"^{t}\s+\S+\s+\S+\s+\S+\s+([0-9.e-]+)", o["summary4"], re.M))}
        interp("<ul><li>These predictors are not significant in MODEL 4 (p > 0.05), so they were removed: "
               + ", ".join(f"<b>{t}</b> (p = {p:.2f})" for t, p in m4p.items()) + ".</li>"
               "<li>Once size, location and the other features are known, they add nothing to the price.</li>"
               "<li>Apartment type and furnishing were kept because some of their categories are significant (duplex; basic, "
               "high-end, unfinished).</li></ul>", "Removing predictors that do not matter")
        st.markdown("##### Partial F-test: does the log(Area) × Beirut interaction help?")
        an = o["anova"].copy()
        an.index = ["MODEL 5", "MODEL 6"]
        st.dataframe(an, use_container_width=True)
        F_, p_ = an["F"].iloc[1], an["Pr(>F)"].iloc[1]
        interp(f"<ul><li>H0: the interaction adds nothing (MODEL 5 is enough). H1: it improves the model.</li>"
               f"<li>F = {F_:.2f}, p-value = {p_:.1e} < 0.05, so we <b>reject H0</b>: the interaction is significant.</li>"
               f"<li>Meaning: an extra square metre raises the price by a different % in Beirut than elsewhere, so MODEL 6 is "
               f"preferred to MODEL 5.</li>"
               f"<li>An interaction with all 18 zones was also tried: 17 extra terms, some zones with fewer than 15 apartments, "
               f"and a worse RMSE, so the simpler Beirut version was kept.</li></ul>", "Reading the F-test")

    # ------------------------------------------------------------ MODEL 6
    with t_m6:
        k1, k2, k3, k4 = st.columns(4)
        for c, (v, l) in zip([k1, k2, k3, k4], [(f"{fit.Adj_R2:.4f}", "adjusted R²"), (f"{fit.F:.1f}", "F-statistic"),
                                                 ("< 2.2e-16", "p-value of the F-test"), (f"{fit.sigma:.3f}", "residual standard error (log)")]):
            c.markdown(f'<div class="card"><b class="v">{v}</b><span>{l}</span></div>', unsafe_allow_html=True)
        interp(f"<ul><li>Around <b>{fit.Adj_R2 * 100:.1f}%</b> of the variation in log asking price is explained by the "
               f"predictors (adjusted R²).</li><li>The F-test p-value is below 0.05, so at least one predictor is significant "
               f"and the model is useful.</li></ul>", "Overall fit")

        # marginal effects table
        st.markdown("##### Marginal effect of each predictor (holding all other predictors constant)")
        interp("<ul><li>The model predicts <b>log(price)</b>, so every effect is a <b>% change in the asking price</b>.</li>"
               "<li><b>Numeric predictor in units</b> (bedrooms, bathrooms, parking) and <b>yes/no predictor</b>: "
               "+1 unit, or having the feature, changes the price by (e<sup>β</sup> − 1) × 100%.</li>"
               "<li><b>Category</b> (zone, furnishing, apartment type): the % difference from the reference category "
               "(B03 Achrafieh–Hamra–Verdun, unfurnished, standard apartment), again (e<sup>β</sup> − 1) × 100%.</li>"
               "<li><b>Logged predictor</b> (indoor area, terrace, garden): a <b>1% increase</b> in the predictor changes the "
               "price by about <b>β%</b> (an elasticity), not per m².</li></ul>", "How to read the effects")
        def ci(t):
            return f"{(coef.loc[t, '2.5 %'] - 1) * 100:+.1f}% to {(coef.loc[t, '97.5 %'] - 1) * 100:+.1f}%"
        def sig(t):
            return "yes" if coef.loc[t, "Pr(>|t|)"] < 0.05 else "no"
        bL, bI = b[LA], b[LAB]
        def ci_el(t):   # confidence interval of an elasticity, in % per 1%
            return f"{np.log(coef.loc[t, '2.5 %']):+.3f}% to {np.log(coef.loc[t, '97.5 %']):+.3f}%"
        me = [("Indoor area", "1% more m²", f"{bL:+.2f}% outside Beirut, {bL + bI:+.2f}% in Beirut", ci_el(LA) + " (outside Beirut)", sig(LA)),
              ("Terrace area", "1% more terrace m²", f"{b[LT]:+.3f}% (e.g. a 50 m² terrace ≈ {pct(b[LT] * np.log(51)):+.1f}%)", ci_el(LT), sig(LT)),
              ("Garden area", "1% more garden m²", f"{b[LG]:+.3f}% (e.g. a 50 m² garden ≈ {pct(b[LG] * np.log(51)):+.1f}%)", ci_el(LG), sig(LG)),
              ("Bedrooms", "+1 bedroom, same area", f"{pct(b['bedrooms']):+.1f}%", ci("bedrooms"), sig("bedrooms")),
              ("Bathrooms", "+1 bathroom", f"{pct(b['bathrooms']):+.1f}%", ci("bathrooms"), sig("bathrooms")),
              ("Parking spaces", "+1 space", f"{pct(b['parking_spaces']):+.1f}%", ci("parking_spaces"), sig("parking_spaces")),
              ("Pool", "yes vs no", f"{pct(b['pool']):+.1f}%", ci("pool"), sig("pool")),
              ("Sea view", "yes vs no", f"{pct(b['sea_view']):+.1f}%", ci("sea_view"), sig("sea_view")),
              ("Storage unit", "yes vs no", f"{pct(b['storage_unit']):+.1f}%", ci("storage_unit"), sig("storage_unit")),
              ("Helper's room", "yes vs no", f"{pct(b['helper_room']):+.1f}%", ci("helper_room"), sig("helper_room")),
              ("Balcony", "yes vs no", f"{pct(b['balcony']):+.1f}%", ci("balcony"), sig("balcony")),
              ("Mountain view", "yes vs no", f"{pct(b['mountain_view']):+.1f}%", ci("mountain_view"), sig("mountain_view"))]
        for t, n in [("furnishinghigh-end", "Furnished, high-end"), ("furnishingstandard", "Furnished, standard"),
                     ("furnishingbasic", "Furnished, basic"), ("furnishingunfinished", "Unfinished (off-plan)")]:
            me.append((n, "vs unfurnished", f"{pct(b[t]):+.1f}%", ci(t), sig(t)))
        for t, n in [("property_subtypeduplex", "Duplex"), ("property_subtypetriplex", "Triplex"), ("property_subtypepenthouse", "Penthouse")]:
            me.append((n, "vs standard apartment", f"{pct(b[t]):+.1f}%", ci(t), sig(t)))
        me.append(("Price zone", "vs B03, same 200 m² apartment", "see the zone table below", "", "mostly yes"))
        st.dataframe(pd.DataFrame(me, columns=["Predictor", "Change", "Effect on asking price", "95% confidence interval", "Significant (p<0.05)"]),
                     hide_index=True, use_container_width=True, height=36 * (len(me) + 1) + 4)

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
        st.caption("Bars = effect, lines = 95% confidence interval. Grey bars are not significant (the interval crosses 0%).")
        r = e.set_index("Feature")
        cil = lambda n: f"between {r.loc[n, 'lo']:.1f}% and {r.loc[n, 'hi']:.1f}%"
        interp(f"Holding all other predictors constant, we are 95% confident that:<ul>"
               f"<li>a <b>pool</b> raises the asking price by {cil('Pool')};</li>"
               f"<li>a <b>sea view</b> raises it by {cil('Sea view')};</li>"
               f"<li>each extra <b>bathroom</b> raises it by {cil('Bathroom (+1)')}, and each <b>parking space</b> by {cil('Parking space (+1)')};</li>"
               f"<li><b>high-end furniture</b> raises it by {cil('Furnished · high-end')} compared with unfurnished; standard furniture "
               f"makes no significant difference;</li>"
               f"<li><b>unfinished</b> (off-plan) apartments ask {cil('Unfinished')} more, probably because they are in new projects;</li>"
               f"<li>an extra <b>bedroom</b> in the same area lowers the price, because the rooms get smaller.</li></ul>"
               f"<b>Negative effects</b> (duplex, balcony, mountain view, basic furniture) are not causes: they stand in for things "
               f"the listings do not report, such as an older building or a more remote location.", "Reading the chart")

        st.markdown("##### Size and location")
        el = o["elast"]
        sz = [100, 200, 300]
        zt = pd.DataFrame({"Zone": [ZL(z) for z in ZONES]} |
                          {f"vs B03 at {a} m²": [("reference" if z == "B03" else f"{pct(zone_effect(z, a)):+.0f}%") for z in ZONES] for a in sz})
        st.dataframe(el.round(3), hide_index=True, use_container_width=True)
        interp(f"<ul><li>Outside Beirut, a <b>1% increase in indoor area</b> raises the asking price by about "
               f"<b>{el.Elasticity.iloc[0]:.2f}%</b>.</li><li>In Beirut it raises it by about <b>{el.Elasticity.iloc[1]:.2f}%</b> "
               f"(log-area coefficient + interaction).</li><li>So extra space is worth relatively more in Beirut, and the price gap "
               f"between Beirut and the rest of the country grows with apartment size.</li></ul>", "Size")
        st.dataframe(zt, hide_index=True, use_container_width=True)
        z200 = {z: pct(zone_effect(z, 200)) for z in ZONES if z != "B03"}
        interp(f"Compared with the same 200 m² apartment in Achrafieh, Hamra & Verdun (B03):<ul>"
               f"<li>Downtown & Saifi (B01): <b>{z200['B01']:+.0f}%</b></li>"
               f"<li>Antelias, Dbayeh & Naccache (M02): <b>{z200['M02']:+.0f}%</b></li>"
               f"<li>Jounieh, Kaslik & Zouk (K01): <b>{z200['K01']:+.0f}%</b></li>"
               f"<li>Koura & Chekka (N02): <b>{z200['N02']:+.0f}%</b></li></ul>"
               f"Zone differences change with size because of the Beirut interaction, so the table shows three sizes.", "Location")
        with st.expander("Full coefficient table (coefficients_model6.csv)"):
            st.dataframe(o["coef"].round(4), hide_index=True, use_container_width=True)

    # ------------------------------------------------------------ diagnostics
    with t_diag:
        st.markdown("##### plot(lm.fit6)")
        st.image(str(R / "plot_diagnostics.png"), use_container_width=True)
        interp("<ul><li><b>Residuals vs Fitted:</b> points scattered randomly around 0 with a flat line, so the linearity "
               "assumption holds.</li><li><b>Normal Q-Q:</b> residuals follow the line except at the tails, so normality is "
               "reasonable.</li><li><b>Scale-Location:</b> the spread is roughly constant, so no strong heteroscedasticity "
               "(thanks to the log transformation).</li><li><b>Residuals vs Leverage:</b> no point beyond Cook's distance, so no "
               "single apartment drives the results.</li></ul>", "Checking the regression assumptions")
        st.markdown("##### Pruned regression tree (MODEL 7)")
        svg = R / "plot_tree.svg"
        if svg.exists():   # vector version: stays sharp at any zoom; scroll sideways to follow the branches
            import base64
            uri = "data:image/svg+xml;base64," + base64.b64encode(svg.read_bytes()).decode()
            zoom = st.select_slider("Tree size", ["Fit to page", "Large", "Extra large"], value="Large")
            width = {"Fit to page": "100%", "Large": "2400px", "Extra large": "3400px"}[zoom]
            st.markdown(f'<div style="overflow-x:auto;background:#fff;border-radius:10px;padding:8px">'
                        f'<img src="{uri}" style="width:{width};max-width:none;display:block"></div>', unsafe_allow_html=True)
            st.caption("Scroll sideways to follow the branches. The tree is a vector image, so it stays sharp when you zoom the page.")
            st.download_button("Download the tree (high-resolution PNG)", (R / "plot_tree.png").read_bytes(), "plot_tree.png", "image/png")
        else:
            st.image(str(R / "plot_tree.png"), use_container_width=True)
        interp("<ul><li>Grown with cp = 0.001, then pruned at the cp with the lowest cross-validated error (xerror).</li>"
               "<li>Each box shows the predicted price (the average of its apartments) and how many training apartments fall in it.</li>"
               "<li>Its first splits are on indoor area and price zone, confirming that size and location matter most.</li>"
               "<li>Its RMSE on the test set is much higher than the regressions', so the regression is preferred.</li></ul>",
               "Reading the tree")

    # ------------------------------------------------------------ R code
    with t_code:
        st.download_button("Download JSK_Project.R", o["rcode"], "JSK_Project.R")
        st.code(o["rcode"], language="r")

st.markdown(f"""<div class="foot">MSBA 310 · American University of Beirut · John Naassan, Joy Khalil, Anthony Chamoun ·
Listings: JSK Real Estate (jskre.com), audited December 2026 · Imagery: Esri World Imagery · Boundaries: geoBoundaries · Buildings: © OpenStreetMap contributors · All model results produced in R (JSK_Project.R).
These are asking prices, not transaction prices. Floor and building age are not in the data.</div>""",
            unsafe_allow_html=True)
