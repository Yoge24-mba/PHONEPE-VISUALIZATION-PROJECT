"""Loading + preprocessing of the PhonePe Pulse CSVs (mirrors the Power Query steps)."""
from pathlib import Path
import pandas as pd

# Approximate state / UT centroids (used for the bubble map, so no GeoJSON download is needed)
STATE_COORDS = {
    "Andaman and Nicobar Islands": (11.7, 92.7), "Andhra Pradesh": (15.9, 79.7),
    "Arunachal Pradesh": (28.2, 94.7), "Assam": (26.2, 92.9), "Bihar": (25.1, 85.3),
    "Chandigarh": (30.73, 76.78), "Chhattisgarh": (21.3, 81.9),
    "Dadra and Nagar Haveli and Daman and Diu": (20.4, 72.9), "Delhi": (28.7, 77.1),
    "Goa": (15.3, 74.1), "Gujarat": (22.3, 71.2), "Haryana": (29.1, 76.1),
    "Himachal Pradesh": (31.9, 77.2), "Jammu and Kashmir": (33.3, 75.3),
    "Jharkhand": (23.6, 85.3), "Karnataka": (15.3, 75.7), "Kerala": (10.5, 76.3),
    "Ladakh": (34.2, 77.6), "Lakshadweep": (10.6, 72.6), "Madhya Pradesh": (23.5, 78.0),
    "Maharashtra": (19.7, 75.7), "Manipur": (24.7, 93.9), "Meghalaya": (25.5, 91.4),
    "Mizoram": (23.2, 92.8), "Nagaland": (26.2, 94.5), "Odisha": (20.5, 84.4),
    "Puducherry": (11.9, 79.8), "Punjab": (31.1, 75.3), "Rajasthan": (27.0, 74.2),
    "Sikkim": (27.6, 88.5), "Tamil Nadu": (11.1, 78.4), "Telangana": (17.9, 79.1),
    "Tripura": (23.9, 91.7), "Uttar Pradesh": (26.8, 80.9), "Uttarakhand": (30.1, 79.3),
    "West Bengal": (23.0, 87.9),
}


def clean_state(s: str) -> str:
    s = str(s).replace("-", " ").replace("&", "and").strip().title()
    return s.replace(" And ", " and ")


def clean_district(s: str) -> str:
    s = str(s).strip().lower()
    if s.endswith(" district"):
        s = s[: -len(" district")]
    return s.replace("-", " ").strip().title().replace(" And ", " and ")


RENAMES = {
    "aggregated_transaction": {"trans_type": "Transaction Type", "trans_counts": "Transaction Count", "amount": "Amount"},
    "aggregated_user": {"brand": "Brand", "user_counts": "User Count", "percentage": "Percentage"},
    "map_transaction": {"district": "District", "trans_counts": "Transaction Count", "amount": "Amount"},
    "map_user": {"district": "District", "registered_user_counts": "Registered Users"},
    "top_transaction": {"district": "District", "trans_counts": "Transaction Count", "amount": "Amount"},
    "top_user": {"district": "District", "registered_user_counts": "Registered Users"},
}


def load_table(data_dir, name: str) -> pd.DataFrame:
    df = pd.read_csv(Path(data_dir) / f"{name}.csv")
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]          # drop index column
    df = df.rename(columns={"states": "State", "year": "Year", "quarter": "Quarter", **RENAMES[name]})
    df["State"] = df["State"].map(clean_state)
    if "District" in df.columns:
        df["District"] = df["District"].map(clean_district)
        df["StateDistrict"] = df["State"] + " | " + df["District"]
    df = df.dropna().drop_duplicates()
    df["Year"] = df["Year"].astype(int)
    df["Quarter"] = df["Quarter"].astype(int)
    df["PeriodKey"] = df["Year"] * 10 + df["Quarter"]
    df["Period"] = df["Year"].astype(str) + " Q" + df["Quarter"].astype(str)
    return df


def load_all(data_dir="data") -> dict:
    """Use data/cleaned/ (made by preprocess.py) if present, otherwise clean the raw CSVs on the fly."""
    cdir = Path(data_dir) / "cleaned"
    if all((cdir / f"{n}.csv").exists() for n in RENAMES):
        return {n: pd.read_csv(cdir / f"{n}.csv") for n in RENAMES}
    return {n: load_table(data_dir, n) for n in RENAMES}
