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
    if marker == "atlas.html":   # if several copies were uploaded, use the newest version of the map
        hits = sorted(hits, key=lambda p: ("glowing coast" not in p.read_text(errors="ignore"), len(p.parts)))
    if not hits:
        st.error(f"Could not find **{marker}** in the repository. Upload the `r_outputs` and `assets` folders "
                 f"(or their files) to GitHub.")
        st.stop()
    return hits[0].parent


R = find_folder("apartments.csv")
A = find_folder("atlas.html")
NAVY, GOLD, MUTE, INK = "#14213D", "#C8963E", "#97A3B6", "#E8ECF2"
GREEN, RED, BLUE = "#3BA776", "#D0563F", "#2F6FB0"
REGION_NAMES = {"Beirut": "Beirut", "Baabda_Aley": "Baabda & Aley", "El Metn": "Metn",
                "Kesrouane": "Kesrouane", "Jbeil": "Jbeil", "North": "North"}
AMENITIES = ["Sea_View", "Pool", "Garden", "Terrace", "Helper_Room", "New_Building", "Balcony", "Elevator", "Duplex"]   # MODEL 6 features

st.markdown(f"""<style>
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stSidebarCollapsedControl"] {{display:none;}}
header[data-testid="stHeader"] {{height:0; background:transparent;}}
.block-container, [data-testid="stMainBlockContainer"] {{padding:0 0 2rem !important; max-width:100%;}}
[data-testid="stMain"] {{padding-top:0 !important;}} [data-testid="stVerticalBlock"] {{gap:0.6rem;}}
/* the atlas fills the whole browser window */
iframe[title="st.iframe"] {{height:100vh !important; width:100% !important; border:0; border-radius:0; display:block;}}
[data-testid="stAppViewContainer"] {{overflow-x:hidden;}}
.sec {{max-width:1280px; margin:26px auto 0;}}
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
    o["sumprice"] = pd.read_csv(R / "summary_price.csv")
    o["region"] = pd.read_csv(R / "region_price.csv")
    o["cor"] = pd.read_csv(R / "correlations.csv", index_col=0)
    o["vif4"] = pd.read_csv(R / "vif_model4.csv", index_col=0)
    o["vif5"] = pd.read_csv(R / "vif_model5.csv", index_col=0)
    o["anova"] = pd.read_csv(R / "anova_model5_model6.csv", index_col=0)
    o["elast"] = pd.read_csv(R / "elasticity.csv")
    o["summary6"] = (R / "summary_model6.txt").read_text()
    o["summary4"] = (R / "summary_model4.txt").read_text()
    o["rcode"] = (R / "JSK_Project.R").read_text()

    return o


o = load()
apt, coef, fit = o["apt"], o["coef"].set_index("Term"), o["fit"]
b = coef["Estimate"]
LOW, HIGH = (np.exp(-fit.sigma) - 1) * 100, (np.exp(fit.sigma) - 1) * 100   # one residual standard error
mape = o["comp"].loc["MODEL6", "MAPE"]


# ================================================================ 1. the atlas (layout A)
@st.cache_data
def atlas_html():
    cols = ["Ref", "Town", "Region", "Latitude", "Longitude", "Price_USD", "Area_m2", "Bedrooms", "Bathrooms",
            "Parking_Spaces", "Terrace", "Garden", "Balcony", "Sea_View", "Pool", "Duplex", "Elevator", "Helper_Room", "New_Building", "Penthouse",
            "Predicted", "Gap_pct", "Link", "Split"]
    d = apt[cols].copy()
    d["Latitude"], d["Longitude"] = d.Latitude.round(5), d.Longitude.round(5)
    d["Predicted"], d["Gap_pct"] = d.Predicted.round(0), d.Gap_pct.round(1)
    d["Link"] = d.Link.str.replace("https://www.jskre.com/properties/", "", regex=False)
    num = [c for c in cols if c not in ("Ref", "Town", "Region", "Link", "Split")]
    d[num] = d[num].astype(float)
    payload = {"rows": d.values.tolist(), "coef": b.to_dict(), "mape": float(mape), "adjr2": float(fit.Adj_R2),
               "low": float(LOW), "high": float(HIGH),
               "region": o["region"][["Region", "Price_m2"]].values.tolist(),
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
            reg = c1.selectbox("Region", list(REGION_NAMES), format_func=REGION_NAMES.get)
            sqm = c2.number_input("Area (m²)", 40, 1500, 200, step=10)
            nb = c1.number_input("Bedrooms", 1, 8, 3)
            nba = c2.number_input("Bathrooms", 1, 8, 3)
            park = c1.number_input("Parking spaces", 0, 6, 2)
            st.markdown("Features")
            fc = st.columns(4)
            feats = {f: int(fc[i % 4].checkbox(f.replace("_", " "), value=f in ("Balcony", "Elevator"), key="v_" + f))
                     for i, f in enumerate(AMENITIES)}
        # design vector in the same order as R's coefficients
        la = np.log(sqm)
        x = pd.Series(0.0, index=b.index)
        x["(Intercept)"], x["log(Area_m2)"] = 1, la
        x["Bedrooms"], x["Bathrooms"], x["Parking_Spaces"] = nb, nba, park
        for f, v in feats.items():
            x[f] = v
        if reg != "Beirut":
            x["Region" + reg], x["log(Area_m2):Region" + reg] = 1, la
        V = o["vcov"].loc[b.index, b.index].values
        yhat = float(x @ b)
        se_pred = np.sqrt(fit.sigma ** 2 + float(x.values @ V @ x.values))
        est, lo, hi = np.exp(yhat), np.exp(yhat - fit.t_crit * se_pred), np.exp(yhat + fit.t_crit * se_pred)
        base = yhat - sum(b[f] * v for f, v in feats.items())
        with right:
            pos = (yhat - np.log(lo)) / (np.log(hi) - np.log(lo)) * 100
            steps = "".join(f"<div><span>× {np.exp(b[f]):.3f} {f.replace('_', ' ')}</span><b>{pct(b[f]):+.1f}%</b></div>"
                            for f, v in feats.items() if v)
            st.markdown(f"""<div class="valbox"><div class="s">MODEL 6 estimate · {REGION_NAMES[reg]}, {sqm} m²</div>
              <div class="p">${est:,.0f}</div><div class="s">${est / sqm:,.0f} per m²</div>
              <div class="rng"><div class="dot" style="left:{pos:.0f}%"></div></div>
              <div class="rlab"><span>${lo:,.0f}</span><span>95% prediction interval</span><span>${hi:,.0f}</span></div>
              <div class="bd" style="margin-top:16px"><div><span>Size, rooms, parking & location</span><b>${np.exp(base):,.0f}</b></div>{steps}</div>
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
                    f'from {cl.Rows.iloc[0]:,} raw listings</span></div>', unsafe_allow_html=True)
        interp("Listings whose title says house, villa, land or building are not apartments and were removed. "
               "Rows with missing values were removed with <code>na.omit</code> (Topic 2), and outliers were removed "
               "with the 1.5×IQR rule on log(price per m²), because price per m² is right-skewed.")
        sp = o["sumprice"].set_index("Statistic")
        st.markdown("##### Asking price")
        st.image(str(R / "plot_hist.png"), use_container_width=True)
        interp(f"On average an apartment is listed at <b>${sp.loc['Mean', 'Price_USD']:,.0f}</b>, and prices typically "
               f"deviate by <b>${sp.loc['SD', 'Price_USD']:,.0f}</b> from the mean. 25% of apartments ask up to "
               f"${sp.loc['1st Qu.', 'Price_USD']:,.0f} and 25% ask more than ${sp.loc['3rd Qu.', 'Price_USD']:,.0f}. "
               f"The histogram of price is strongly right-skewed, while log(price) is close to bell-shaped. This is why "
               f"the models use log(price).")
        st.image(str(R / "plot_qq.png"), use_container_width=True)
        interp("The Q-Q plot of price bends away from the line at both tails, so price is not normal. "
               "log(price) follows the line closely, which confirms the log transformation.")
        st.markdown("##### Price per m² by region, furnishing and sea view")
        st.image(str(R / "plot_boxplots.png"), use_container_width=True)
        rg = o["region"].copy()
        rg["Region"] = rg.Region.map(REGION_NAMES)
        rg = rg.sort_values("Price_m2", ascending=False)
        interp(f"The region boxplots are clearly shifted, so price per m² is associated with region. Beirut averages "
               f"<b>${rg.Price_m2.iloc[0]:,.0f}</b> per m², against ${rg.Price_m2.iloc[1]:,.0f} in "
               f"{rg.Region.iloc[1]} and ${rg.Price_m2.iloc[-1]:,.0f} in {rg.Region.iloc[-1]}. The sea-view boxes are "
               f"also shifted up. The furnishing boxes are almost aligned, which is consistent with Furnished not being "
               f"significant in the regression.")
        st.dataframe(rg.rename(columns={"Price_m2": "Avg price per m² ($)"}), hide_index=True, use_container_width=True,
                     column_config={"Avg price per m² ($)": st.column_config.NumberColumn(format="localized")})
        st.markdown("##### Relationships between the numeric variables")
        st.image(str(R / "plot_scatter.png"), use_container_width=True)
        cr = o["cor"]
        st.dataframe(cr, use_container_width=True)
        interp(f"Price and area have a strong positive correlation (r = {cr.loc['Price_USD', 'Area_m2']:.3f}): larger "
               f"apartments ask more. Distance from Beirut is negatively correlated with price "
               f"(r = {cr.loc['Price_USD', 'Dist_Beirut_km']:.3f}), and price per m² falls as distance grows.")

    # ------------------------------------------------------------ model comparison
    with t_comp:
        cp = o["comp"].copy()
        names = {"MODEL1": "M1 Size only", "MODEL2": "M2 Linear, all predictors", "MODEL3": "M3 log(Price)",
                 "MODEL4": "M4 Log-log, all predictors", "MODEL5": "M5 Log-log, reduced",
                 "MODEL6": "M6 M5 + log(Area)×Region", "MODEL7": "M7 Regression tree"}
        cp.index = [names[i] for i in cp.index]
        a, bb = st.columns([1, 1], gap="large")
        with a:
            st.markdown(f"##### Validation errors (n = {int(o['part'].n_val)})")
            st.dataframe(cp, use_container_width=True,
                         column_config={"MAE": st.column_config.NumberColumn("MAE ($)", format="localized"),
                                        "RMSE": st.column_config.NumberColumn("RMSE ($)", format="localized")})
            st.caption(f"Training set: {int(o['part'].n_train)} apartments · validation set: {int(o['part'].n_val)} "
                       f"(set.seed(100), 70/30). Mean validation price: ${o['part'].mean_validation_price:,.0f}.")
        with bb:
            fig = go.Figure(go.Bar(x=cp.MAPE, y=cp.index, orientation="h",
                                   marker_color=[GOLD if i.startswith("M6") else "#51627E" for i in cp.index],
                                   text=[f"{v:.2f}%" for v in cp.MAPE], textposition="outside"))
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(range=[0, cp.MAPE.max() * 1.2], ticksuffix="%", title="MAPE (lower is better)")
            st.plotly_chart(dark(fig, 330), use_container_width=True)
        m4, m6 = cp.iloc[3], cp.iloc[5]
        interp(f"MODEL 6 has the lowest MAE (${m6.MAE:,.0f}) and RMSE (${m6.RMSE:,.0f}) of all seven models. MODEL 4 has a "
               f"slightly lower MAPE ({m4.MAPE:.2f}% vs {m6.MAPE:.2f}%), but it contains Dist_Beirut_km with GVIF above 10 "
               f"(multicollinearity, below), so its coefficients are not reliable. Among the models without multicollinearity, "
               f"MODEL 6 is best on all three measures, so it is selected. On average its predictions deviate from the actual "
               f"asking price by {m6.MAPE:.1f}%. Taking the log of price (M2 → M3) brings the largest improvement, and taking "
               f"the log of area (M3 → M4) improves it further. The regression tree performs worse than every log model.")
        st.markdown("##### Multicollinearity (Topic 6): why distance to Beirut was removed")
        a, bb = st.columns(2)
        a.markdown("**vif(lm.fit4)**: all predictors")
        a.dataframe(o["vif4"].round(3), use_container_width=True, height=420)
        bb.markdown("**vif(lm.fit5)**: reduced model, without distance")
        bb.dataframe(o["vif5"].round(3), use_container_width=True, height=420)
        v4 = o["vif4"]
        interp(f"In MODEL 4, Dist_Beirut_km has GVIF = <b>{v4.loc['Dist_Beirut_km', 'GVIF']:.2f}</b>, above the "
               f"threshold of 10. Distance and Region measure the same thing, because each region covers a fixed "
               f"distance band from Beirut. Region was kept because it explains more of the variation in price, and "
               f"distance was removed. Insignificant predictors (p > 0.05) were also removed. In MODEL 5 every GVIF is "
               f"below {o['vif5'].GVIF.max():.1f}, so multicollinearity is no longer a concern.")
        m4p = re.search(r"^Penthouse\s+\S+\s+\S+\s+\S+\s+([0-9.e-]+)", o["summary4"], re.M)
        n_pent = int(apt.Penthouse.sum())
        interp(f"<b>Penthouse</b> (1 = penthouse, 0 = not; {n_pent} penthouses in the data) is not significant in MODEL 4 "
               f"(p = {float(m4p.group(1)):.3f} > 0.05), so it is removed. Penthouses do ask more per m², but once size, region, "
               f"pool, terrace and sea view are held constant, being a penthouse adds nothing significant: their higher "
               f"prices are explained by those features.")
        st.markdown("##### Partial F-test: does the log(Area) × Region interaction help?")
        an = o["anova"].copy()
        an.index = ["MODEL 5", "MODEL 6"]
        st.dataframe(an, use_container_width=True)
        F_, p_ = an["F"].iloc[1], an["Pr(>F)"].iloc[1]
        interp(f"F = {F_:.2f} with p-value = {p_:.2e} < 0.05, so we reject H0: the interaction terms are jointly "
               f"significant. The price of an extra square metre differs by region, and MODEL 6 is preferred over MODEL 5.")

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
        rows = ["Pool", "Bathrooms", "Sea_View", "Garden", "Parking_Spaces", "Helper_Room", "New_Building", "Terrace",
                "Elevator", "Balcony", "Bedrooms", "Duplex"]
        e = pd.DataFrame({"Feature": [r.replace("_", " ") for r in rows],
                          "e": [pct(b[r]) for r in rows],
                          "lo": [(coef.loc[r, "2.5 %"] - 1) * 100 for r in rows],
                          "hi": [(coef.loc[r, "97.5 %"] - 1) * 100 for r in rows],
                          "p": [coef.loc[r, "Pr(>|t|)"] for r in rows]}).sort_values("e")
        fig = go.Figure(go.Bar(x=e.e, y=e.Feature, orientation="h", marker_color=[GREEN if v > 0 else RED for v in e.e],
                               error_x=dict(type="data", symmetric=False, array=e.hi - e.e, arrayminus=e.e - e.lo,
                                            color="#fff", thickness=1.2),
                               hovertemplate="%{y}: %{x:+.1f}%<extra></extra>"))
        fig.update_xaxes(ticksuffix="%")
        st.plotly_chart(dark(fig, 420), use_container_width=True)
        r = e.set_index("Feature")
        interp(f"Holding all other variables constant:<br>"
               f"• We are 95% confident that a <b>pool</b> raises the asking price by between {r.loc['Pool', 'lo']:.1f}% and {r.loc['Pool', 'hi']:.1f}%.<br>"
               f"• We are 95% confident that a <b>sea view</b> raises it by between {r.loc['Sea View', 'lo']:.1f}% and {r.loc['Sea View', 'hi']:.1f}%.<br>"
               f"• Each additional <b>bathroom</b> raises it by between {r.loc['Bathrooms', 'lo']:.1f}% and {r.loc['Bathrooms', 'hi']:.1f}%.<br>"
               f"• Each additional <b>bedroom</b> in the same area lowers it by between {-r.loc['Bedrooms', 'hi']:.1f}% and {-r.loc['Bedrooms', 'lo']:.1f}%, because the rooms get smaller.<br>"
               f"• Duplex, balcony and elevator have negative effects. These probably capture features that are not in "
               f"the data, such as older buildings, which is a limitation.")
        st.markdown("##### Size and location")
        el = o["elast"].copy()
        el["Region"] = el.Region.map(REGION_NAMES)
        regs = ["Baabda_Aley", "El Metn", "Kesrouane", "Jbeil", "North"]
        el200 = [0.0] + [pct(b["Region" + g] + b["log(Area_m2):Region" + g] * np.log(200)) for g in regs]
        el["Price vs Beirut at 200 m²"] = [f"{v:+.0f}%" if i else "reference" for i, v in enumerate(el200)]
        st.dataframe(el.round(3), hide_index=True, use_container_width=True)
        interp(f"In Beirut, a 1% increase in area raises the asking price by about {el.Elasticity.iloc[0]:.2f}% "
               f"(log(Area) coefficient). The interaction changes this slope by region: about "
               f"{el.set_index('Region').loc['Baabda & Aley', 'Elasticity']:.2f}% in Baabda & Aley and about "
               f"{el.set_index('Region').loc['North', 'Elasticity']:.2f}% in the North. For a typical 200 m² apartment, "
               f"every region asks roughly {min(-v for v in el200[1:]):.0f}–{max(-v for v in el200[1:]):.0f}% less than Beirut.")
        with st.expander("Full coefficient table (coefficients_model6.csv)"):
            st.dataframe(o["coef"].round(4), hide_index=True, use_container_width=True)

    # ------------------------------------------------------------ diagnostics
    with t_diag:
        st.markdown("##### plot(lm.fit6)")
        st.image(str(R / "plot_diagnostics.png"), use_container_width=True)
        interp("<b>Residuals vs Fitted:</b> the points are scattered randomly around 0 with a flat red line, so the "
               "linearity assumption holds.<br><b>Normal Q-Q:</b> the residuals follow the line closely, with small "
               "deviations at the tails, so normality is reasonable.<br><b>Scale-Location:</b> the spread is roughly "
               "constant across fitted values, so there is no strong heteroscedasticity. This is the benefit of the "
               "log transformation.<br><b>Residuals vs Leverage:</b> no point lies beyond Cook's distance, so no single "
               "apartment drives the results.")
        st.markdown("##### Pruned regression tree (MODEL 7)")
        st.image(str(R / "plot_tree.png"), use_container_width=True)
        interp("The tree was grown with cp = 0.001 and pruned at the cp with the minimum cross-validated error (xerror). "
               "Its first splits are on area and region, which confirms that size and location are the main drivers. "
               "It still has a higher validation MAPE than the log-log regressions.")

    # ------------------------------------------------------------ R code
    with t_code:
        st.download_button("Download JSK_Project.R", o["rcode"], "JSK_Project.R")
        st.code(o["rcode"], language="r")

st.markdown(f"""<div class="foot">MSBA 310 · American University of Beirut · John Naassan, Joy Khalil, Anthony Chamoun ·
Listings: JSK Real Estate (jskre.com) · Imagery: Esri World Imagery · Governorates: geoBoundaries · Buildings: © OpenStreetMap contributors · All model results produced in R (JSK_Project.R).
These are asking prices, not transaction prices. Floor, building age and condition are mostly missing.</div>""",
            unsafe_allow_html=True)
