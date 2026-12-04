"""KPI / growth maths (the Python equivalent of the DAX measures)."""
import pandas as pd


def latest_users(mu: pd.DataFrame) -> int:
    """Registered users are cumulative: take the latest quarter in the selection, never sum quarters."""
    if mu.empty:
        return 0
    return int(mu.loc[mu.PeriodKey == mu.PeriodKey.max(), "Registered Users"].sum())


def safe_div(a, b):
    return a / b if b else float("nan")


def kpis(txn: pd.DataFrame, mu: pd.DataFrame) -> dict:
    count, amount = int(txn["Transaction Count"].sum()), float(txn["Amount"].sum())
    users = latest_users(mu)
    return {
        "count": count, "amount": amount, "avg_value": safe_div(amount, count),
        "users": users, "txn_per_user": safe_div(count, users), "amount_per_user": safe_div(amount, users),
    }


def yoy(yearly: pd.Series, year: int):
    """yearly: Series indexed by Year. YoY of `year` vs year-1."""
    if year in yearly.index and (year - 1) in yearly.index and yearly[year - 1]:
        return yearly[year] / yearly[year - 1] - 1
    return float("nan")


def cagr(yearly: pd.Series, y1: int, y2: int):
    if y2 > y1 and y1 in yearly.index and y2 in yearly.index and yearly[y1] > 0:
        return (yearly[y2] / yearly[y1]) ** (1 / (y2 - y1)) - 1
    return float("nan")


def period_series(txn: pd.DataFrame) -> pd.DataFrame:
    p = (txn.groupby(["PeriodKey", "Period"], as_index=False)[["Transaction Count", "Amount"]].sum()
         .sort_values("PeriodKey"))
    p["QoQ Amount %"] = p["Amount"].pct_change()
    p["YoY Amount %"] = p["Amount"].pct_change(4)
    p["QoQ Count %"] = p["Transaction Count"].pct_change()
    p["Cumulative Amount"] = p["Amount"].cumsum()
    return p


def state_table(txn: pd.DataFrame, mu: pd.DataFrame) -> pd.DataFrame:
    t = txn.groupby("State", as_index=False)[["Transaction Count", "Amount"]].sum()
    if mu.empty:
        u = pd.DataFrame(columns=["State", "Registered Users"])
    else:
        last = mu.groupby("State")["PeriodKey"].transform("max")
        u = mu[mu.PeriodKey == last].groupby("State", as_index=False)["Registered Users"].sum()
    s = t.merge(u, on="State", how="left")
    s["Avg Transaction Value"] = s["Amount"] / s["Transaction Count"]
    s["Txns per User"] = s["Transaction Count"] / s["Registered Users"]
    s["Amount per User"] = s["Amount"] / s["Registered Users"]
    s["Amount Share %"] = s["Amount"] / s["Amount"].sum()
    return s


def inr(x: float) -> str:
    """Indian-style short number: Cr / Lakh Cr."""
    if x != x:
        return "–"
    if abs(x) >= 1e12:
        return f"₹{x / 1e12:,.2f} Lakh Cr"
    if abs(x) >= 1e7:
        return f"₹{x / 1e7:,.1f} Cr"
    if abs(x) >= 1e5:
        return f"₹{x / 1e5:,.1f} L"
    return f"₹{x:,.0f}"


def short(x: float) -> str:
    if x != x:
        return "–"
    for div, suf in ((1e9, " B"), (1e6, " M"), (1e3, " K")):
        if abs(x) >= div:
            return f"{x / div:,.2f}{suf}"
    return f"{x:,.0f}"


def pct(x: float) -> str:
    return "–" if x != x else f"{x:+.1%}"


def insights(txn, mu, au, map_txn, yearly, y1, y2) -> list:
    out = []
    st = txn.groupby("State")["Amount"].sum().sort_values(ascending=False)
    if not st.empty:
        top3 = st.head(3)
        out.append(f"Top 3 states by transaction amount: {', '.join(top3.index)} — together {top3.sum() / st.sum():.0%} of the total.")
    dist = map_txn.groupby(["State", "District"])["Amount"].sum().sort_values(ascending=False)
    if not dist.empty:
        (s, d), v = next(iter(dist.items()))
        out.append(f"Top district: {d} ({s}) with {inr(v)} in transactions.")
    ty = txn.groupby("Transaction Type")["Transaction Count"].sum().sort_values(ascending=False)
    if not ty.empty:
        out.append(f"{ty.index[0]} dominate by volume ({ty.iloc[0] / ty.sum():.0%} of transactions).")
    ps = period_series(txn)
    q = ps.dropna(subset=["QoQ Amount %"])
    if not q.empty:
        b = q.loc[q["QoQ Amount %"].idxmax()]
        out.append(f"Biggest quarter-on-quarter jump in amount: {b['Period']} ({b['QoQ Amount %']:+.0%}).")
    c = cagr(yearly, y1, y2)
    if c == c:
        out.append(f"Transaction amount CAGR {y1}–{y2}: {c:.1%}.")
    if not au.empty:
        latest = au[au.PeriodKey == au.PeriodKey.max()].groupby("Brand")["User Count"].sum().sort_values(ascending=False)
        if not latest.empty:
            out.append(f"Leading device brand in the latest quarter: {latest.index[0]} ({latest.iloc[0] / latest.sum():.0%} share).")
    s = state_table(txn, mu).dropna(subset=["Txns per User"])
    if not s.empty:
        lo = s.nsmallest(1, "Txns per User").iloc[0]
        out.append(f"Lowest engagement (transactions per registered user): {lo['State']} — a growth opportunity.")
    return out
