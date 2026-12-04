"""PhonePe Pulse – Digital Payments Dashboard (Streamlit)"""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from data_loader import STATE_COORDS, load_all
from metrics import (cagr, inr, insights, kpis, latest_users, pct, period_series,
                     short, state_table, yoy)

PURPLE = "#5F259F"
SEQ = px.colors.sequential.Purples
st.set_page_config(page_title="PhonePe Pulse Dashboard", page_icon="💜", layout="wide")


@st.cache_data(show_spinner="Loading data…")
def get_data():
    return load_all("data")


D = get_data()
AT, AU = D["aggregated_transaction"], D["aggregated_user"]
MT, MU = D["map_transaction"], D["map_user"]
TT, TU = D["top_transaction"], D["top_user"]

# ───────────────────────── Sidebar: 10+ dropdown filters ─────────────────────────
st.sidebar.title("💜 Filters")
years = sorted(AT.Year.unique())
sel_years = st.sidebar.multiselect("1. Year", years, default=years)
sel_quarters = st.sidebar.multiselect("2. Quarter", [1, 2, 3, 4], default=[1, 2, 3, 4])
sel_states = st.sidebar.multiselect("3. State", sorted(AT.State.unique()), placeholder="All states")
types = sorted(AT["Transaction Type"].unique())
sel_types = st.sidebar.multiselect("4. Transaction type", types, default=types)
brands = sorted(AU.Brand.unique())
sel_brands = st.sidebar.multiselect("5. Device brand", brands, placeholder="All brands")
metric = st.sidebar.selectbox("6. Map / ranking metric",
                              ["Amount", "Transaction Count", "Registered Users", "Avg Transaction Value"])
top_n = st.sidebar.selectbox("7. Top N", [5, 10, 15, 20], index=1)
sort_order = st.sidebar.selectbox("8. Ranking order", ["Highest first", "Lowest first"])
map_style = st.sidebar.selectbox("9. Map style", ["open-street-map", "carto-positron", "carto-darkmatter"])
dist_state = st.sidebar.selectbox("10. District focus (State)", ["All India"] + sorted(AT.State.unique()))
palette = st.sidebar.selectbox("11. Colour palette", ["Purples", "Viridis", "Blues", "Oranges"])
SEQ = getattr(px.colors.sequential, palette)

if not sel_years or not sel_quarters:
    st.warning("Select at least one Year and one Quarter.")
    st.stop()


def f(df, types=None, brands=None, states=None):
    m = df.Year.isin(sel_years) & df.Quarter.isin(sel_quarters)
    states = states if states is not None else sel_states
    if states:
        m &= df.State.isin(states)
    if types is not None and "Transaction Type" in df:
        m &= df["Transaction Type"].isin(types)
    if brands and "Brand" in df:
        m &= df.Brand.isin(brands)
    return df[m]


txn, mt = f(AT, sel_types), f(MT)
mu, au = f(MU), f(AU, brands=sel_brands)
tt, tu = f(TT), f(TU)
asc = sort_order == "Lowest first"

# yearly series ignoring the year filter (needed for YoY / CAGR)
base = AT[AT.Quarter.isin(sel_quarters) & AT["Transaction Type"].isin(sel_types)]
if sel_states:
    base = base[base.State.isin(sel_states)]
yearly = base.groupby("Year").Amount.sum()
y1, y2 = min(sel_years), max(sel_years)

st.title("PhonePe Pulse — Digital Payments in India")
st.caption(f"{len(sel_states) or 36} state(s) · {y1}–{y2} · Source: PhonePe Pulse data")

tab_ov, tab_tx, tab_us, tab_gr, tab_dr, tab_in, tab_pp = st.tabs(
    ["🏠 Overview", "💳 Transactions", "👥 Users", "📈 Growth", "🔎 State drill-down", "💡 Insights & data", "🧹 Preprocessing"])

# ───────────────────────── Overview ─────────────────────────
with tab_ov:
    k = kpis(txn, mu)
    c = st.columns(6)
    c[0].metric("Total transactions", short(k["count"]))
    c[1].metric("Total amount", inr(k["amount"]), pct(yoy(yearly, y2)) + " YoY")
    c[2].metric("Avg transaction value", f"₹{k['avg_value']:,.0f}")
    c[3].metric("Registered users", short(k["users"]))
    c[4].metric("Txns per user", f"{k['txn_per_user']:,.0f}")
    c[5].metric("CAGR (amount)", pct(cagr(yearly, y1, y2)).lstrip("+"))

    s = state_table(txn, mu)
    s["Lat"] = s.State.map(lambda x: STATE_COORDS[x][0])
    s["Lon"] = s.State.map(lambda x: STATE_COORDS[x][1])
    s = s.dropna(subset=[metric]).copy()
    s["Size"] = s[metric].clip(lower=0) + 1
    left, right = st.columns([3, 2])
    with left:
        st.subheader(f"State map — {metric}")
        fig = px.scatter_map(s, lat="Lat", lon="Lon", size="Size", color=metric, size_max=45, zoom=3.2,
                             center={"lat": 22.5, "lon": 80}, hover_name="State",
                             hover_data={"Lat": False, "Lon": False, "Size": False, metric: ":,.0f",
                                         "Amount Share %": ":.1%"},
                             color_continuous_scale=SEQ, map_style=map_style, height=520)
        fig.update_layout(margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)
    with right:
        st.subheader(f"Top {top_n} states — {metric}")
        r = s.sort_values(metric, ascending=asc).head(top_n).sort_values(metric, ascending=not asc)
        fig = px.bar(r, x=metric, y="State", orientation="h", color=metric, color_continuous_scale=SEQ, height=520)
        fig.update_layout(coloraxis_showscale=False, margin=dict(l=0, r=0, t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)

    ps = period_series(txn)
    st.subheader("Quarterly trend")
    fig = px.line(ps, x="Period", y=["Amount"], markers=True, color_discrete_sequence=[PURPLE])
    fig.update_layout(height=300, yaxis_title="Amount (₹)", legend_title=None)
    st.plotly_chart(fig, use_container_width=True)

# ───────────────────────── Transactions ─────────────────────────
with tab_tx:
    a, b = st.columns(2)
    with a:
        st.subheader("Share by transaction type")
        g = txn.groupby("Transaction Type", as_index=False)[["Transaction Count", "Amount"]].sum()
        st.plotly_chart(px.pie(g, names="Transaction Type", values="Transaction Count", hole=.5,
                               color_discrete_sequence=SEQ[::-1][:5]), use_container_width=True)
    with b:
        st.subheader("Amount & average value by type")
        g["Avg Value"] = g.Amount / g["Transaction Count"]
        fig = px.bar(g, x="Transaction Type", y="Amount", color="Avg Value", color_continuous_scale=SEQ)
        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Transaction mix over time")
    g2 = txn.groupby(["PeriodKey", "Period", "Transaction Type"], as_index=False)["Transaction Count"].sum().sort_values("PeriodKey")
    st.plotly_chart(px.area(g2, x="Period", y="Transaction Count", color="Transaction Type"), use_container_width=True)

    a, b = st.columns(2)
    with a:
        st.subheader(f"Top {top_n} districts by amount")
        d = mt.groupby(["State", "District"], as_index=False)["Amount"].sum()
        d = d.sort_values("Amount", ascending=asc).head(top_n)
        d["Label"] = d.District + " (" + d.State + ")"
        st.plotly_chart(px.bar(d.iloc[::-1], x="Amount", y="Label", orientation="h", color="Amount",
                               color_continuous_scale=SEQ).update_layout(coloraxis_showscale=False),
                        use_container_width=True)
    with b:
        st.subheader(f"Top {top_n} districts by transaction count")
        d = mt.groupby(["State", "District"], as_index=False)["Transaction Count"].sum()
        d = d.sort_values("Transaction Count", ascending=asc).head(top_n)
        d["Label"] = d.District + " (" + d.State + ")"
        st.plotly_chart(px.bar(d.iloc[::-1], x="Transaction Count", y="Label", orientation="h",
                               color="Transaction Count", color_continuous_scale=SEQ).update_layout(coloraxis_showscale=False),
                        use_container_width=True)

    st.subheader("Top-10 districts per state/quarter (PhonePe 'Top' table)")
    st.dataframe(tt.sort_values("Amount", ascending=False).head(200)[
        ["State", "Period", "District", "Transaction Count", "Amount"]], use_container_width=True, hide_index=True)

# ───────────────────────── Users ─────────────────────────
with tab_us:
    k = kpis(txn, mu)
    c = st.columns(4)
    c[0].metric("Registered users (latest qtr)", short(k["users"]))
    c[1].metric("Txns per user", f"{k['txn_per_user']:,.0f}")
    c[2].metric("Amount per user", inr(k["amount_per_user"]))
    uy = MU[MU.Quarter.isin(sel_quarters)]
    if sel_states:
        uy = uy[uy.State.isin(sel_states)]
    uyear = uy[uy.PeriodKey.isin(uy.groupby("Year").PeriodKey.max())].groupby("Year")["Registered Users"].sum()
    c[3].metric("Users CAGR", pct(cagr(uyear, y1, y2)).lstrip("+"))

    a, b = st.columns(2)
    with a:
        st.subheader("Registered users over time")
        u = mu.groupby(["PeriodKey", "Period"], as_index=False)["Registered Users"].sum().sort_values("PeriodKey")
        st.plotly_chart(px.area(u, x="Period", y="Registered Users", color_discrete_sequence=[PURPLE]), use_container_width=True)
    with b:
        st.subheader("Device brand share (latest quarter in selection)")
        if not au.empty:
            lb = au[au.PeriodKey == au.PeriodKey.max()].groupby("Brand", as_index=False)["User Count"].sum()
            st.plotly_chart(px.treemap(lb, path=["Brand"], values="User Count", color="User Count",
                                       color_continuous_scale=SEQ), use_container_width=True)

    st.subheader(f"Top {top_n} districts by registered users")
    du = mu[mu.PeriodKey == mu.PeriodKey.max()].groupby(["State", "District"], as_index=False)["Registered Users"].sum()
    du = du.sort_values("Registered Users", ascending=asc).head(top_n)
    du["Label"] = du.District + " (" + du.State + ")"
    st.plotly_chart(px.bar(du.iloc[::-1], x="Registered Users", y="Label", orientation="h", color="Registered Users",
                           color_continuous_scale=SEQ).update_layout(coloraxis_showscale=False), use_container_width=True)

    st.subheader("Users vs usage by state")
    s = state_table(txn, mu).dropna(subset=["Registered Users"])
    st.plotly_chart(px.scatter(s, x="Registered Users", y="Txns per User", size="Amount", color="Amount per User",
                               hover_name="State", color_continuous_scale=SEQ, size_max=45), use_container_width=True)

# ───────────────────────── Growth ─────────────────────────
with tab_gr:
    ps = period_series(txn)
    c = st.columns(3)
    c[0].metric(f"YoY amount ({y2})", pct(yoy(yearly, y2)))
    c[1].metric(f"CAGR {y1}–{y2}", pct(cagr(yearly, y1, y2)).lstrip("+"))
    last = ps.dropna(subset=["QoQ Amount %"]).tail(1)
    c[2].metric("Latest QoQ amount", pct(last["QoQ Amount %"].iloc[0]) if not last.empty else "–")

    a, b = st.columns(2)
    with a:
        st.subheader("Amount by year")
        yy = txn.groupby("Year", as_index=False).Amount.sum()
        st.plotly_chart(px.bar(yy, x="Year", y="Amount", color_discrete_sequence=[PURPLE]), use_container_width=True)
    with b:
        st.subheader("Cumulative amount")
        st.plotly_chart(px.area(ps, x="Period", y="Cumulative Amount", color_discrete_sequence=[PURPLE]), use_container_width=True)

    st.subheader("QoQ and YoY growth")
    gdf = ps.melt(id_vars="Period", value_vars=["QoQ Amount %", "YoY Amount %"], var_name="Measure", value_name="Growth")
    fig = px.line(gdf.dropna(), x="Period", y="Growth", color="Measure", markers=True)
    fig.update_yaxes(tickformat=".0%")
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("State × Year heatmap (amount)")
    hm = txn.pivot_table(index="State", columns="Year", values="Amount", aggfunc="sum")
    st.plotly_chart(px.imshow(hm, aspect="auto", color_continuous_scale=SEQ, height=800), use_container_width=True)

# ───────────────────────── State drill-down ─────────────────────────
with tab_dr:
    ds = dist_state if dist_state != "All India" else None
    if ds is None:
        st.info("Pick a state in the sidebar (filter 10) to drill into its districts.")
    else:
        dtx = f(AT, sel_types, states=[ds])
        dmt, dmu = f(MT, states=[ds]), f(MU, states=[ds])
        k = kpis(dtx, dmu)
        c = st.columns(4)
        c[0].metric("Transactions", short(k["count"]))
        c[1].metric("Amount", inr(k["amount"]))
        c[2].metric("Registered users", short(k["users"]))
        c[3].metric("Txns per user", f"{k['txn_per_user']:,.0f}")
        a, b = st.columns(2)
        with a:
            st.subheader(f"{ds}: districts by amount")
            d = dmt.groupby("District", as_index=False).Amount.sum().sort_values("Amount", ascending=False).head(top_n)
            st.plotly_chart(px.bar(d.iloc[::-1], x="Amount", y="District", orientation="h", color="Amount",
                                   color_continuous_scale=SEQ).update_layout(coloraxis_showscale=False), use_container_width=True)
        with b:
            st.subheader(f"{ds}: trend")
            p = period_series(dtx)
            st.plotly_chart(px.line(p, x="Period", y="Amount", markers=True, color_discrete_sequence=[PURPLE]), use_container_width=True)
        g = dtx.groupby("Transaction Type", as_index=False)["Transaction Count"].sum()
        st.plotly_chart(px.pie(g, names="Transaction Type", values="Transaction Count", hole=.5), use_container_width=True)

# ───────────────────────── Insights & data ─────────────────────────
with tab_in:
    st.subheader("Auto-generated insights (for the current filters)")
    for line in insights(txn, mu, au, mt, yearly, y1, y2):
        st.markdown(f"- {line}")
    st.subheader("State summary table")
    tbl = state_table(txn, mu).sort_values("Amount", ascending=False)
    st.dataframe(tbl, use_container_width=True, hide_index=True)
    st.download_button("⬇️ Download state summary (CSV)", tbl.to_csv(index=False).encode(), "state_summary.csv", "text/csv")

# ───────────────────────── Preprocessing report ─────────────────────────
with tab_pp:
    st.subheader("Data preprocessing steps")
    st.markdown("""
1. **Load** the six raw PhonePe Pulse CSVs (`data/*.csv`).
2. **Drop** the unnamed index column and **rename** columns (`states` → State, `trans_counts` → Transaction Count, …).
3. **Standardise states**: `jammu-&-kashmir` → *Jammu and Kashmir* (replace `-`/`&`, title-case, keep "and" lowercase).
4. **Standardise districts**: remove the ` district` suffix, title-case, add `StateDistrict` key.
5. **Fix data types** (Year/Quarter/counts → integer, Amount → float) and **remove** nulls and duplicates.
6. **Create keys**: `PeriodKey = Year×10 + Quarter` and `Period` label (e.g. *2022 Q3*).
7. **Validate**: no negatives, 36 states, 20 quarters, aggregated vs map totals reconcile.
8. **Save** cleaned files to `data/cleaned/` (`python preprocess.py`).
""")
    rp = Path("data/cleaned/preprocessing_report.json")
    if rp.exists():
        rep = json.loads(rp.read_text())
        rec = rep.pop("_reconciliation")
        st.dataframe(pd.DataFrame(rep).T.astype(str), use_container_width=True)
        st.success(f"Aggregated vs map amount difference: {rec['aggregated_vs_map_amount_diff_pct']}% · "
                   f"all 20 quarters present: {rec['periods_complete']} · states consistent: {rec['states_match_map_user']}")
    else:
        st.info("Run `python preprocess.py` to generate the cleaned files and this report.")
    st.subheader("Cleaned data preview")
    pick = st.selectbox("Table", list(D))
    st.dataframe(D[pick].head(200), use_container_width=True, hide_index=True)
