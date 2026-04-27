"""
data_loader.py
Loads and parses the Mavuno Foods BESS challenge Excel workbook.
"""

import pandas as pd
from pathlib import Path

DATA_PATH = Path(__file__).parent.parent / "data" / "mavuno_foods_bess_challenge.xlsx"


def load_tool_inputs() -> dict:
    """Return the Tool Inputs sheet as a clean dictionary."""
    df = pd.read_excel(DATA_PATH, sheet_name="Tool Inputs", header=None)

    inputs = {}
    for _, row in df.iterrows():
        key = row.iloc[0]
        value = row.iloc[1]
        unit = row.iloc[2] if len(row) > 2 else None
        desc = row.iloc[3] if len(row) > 3 else None

        if pd.isna(key) or not isinstance(key, str):
            continue
        if pd.isna(value) or not isinstance(value, (int, float)):
            continue

        inputs[key] = {
            "value": float(value),
            "unit": str(unit) if pd.notna(unit) else "",
            "description": str(desc) if pd.notna(desc) else "",
        }

    return inputs


def load_hourly_data() -> pd.DataFrame:
    """Return the Hourly Data sheet as a DataFrame with computed columns."""
    df = pd.read_excel(DATA_PATH, sheet_name="Hourly Data", usecols=[0, 1, 2, 3, 4, 5, 9])
    df.columns = ["Day", "DayType", "Hour", "Time", "Load_kW", "PV_kW", "Notes"]

    df["NetLoad_kW"] = df["Load_kW"] - df["PV_kW"]
    df["GridImport_kW"] = df["NetLoad_kW"].clip(lower=0)
    df["PVSurplus_kW"] = (-df["NetLoad_kW"]).clip(lower=0)
    df["IsPeak"] = df["Notes"].str.contains("Peak", na=False) & ~df["Notes"].str.fullmatch(
        "Off-peak", na=False
    )

    return df


def load_monthly_billing() -> pd.DataFrame:
    """Return monthly billing data (excludes the TOTAL row)."""
    df = pd.read_excel(DATA_PATH, sheet_name="Monthly Billing", usecols=[0, 1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12])
    df.columns = [
        "Month", "Days", "TotalConsumption_kWh", "Peak_kWh", "OffPeak_kWh",
        "PVGen_kWh", "PVSelfUse_kWh", "PeakDemand_kVA",
        "EnergyBill_KES", "DemandBill_KES", "Fixed_KES", "Diesel_KES",
    ]
    df = df[df["Month"].apply(lambda x: isinstance(x, str) and x.strip() not in ["", "TOTAL / AVG"])]
    df = df.dropna(subset=["Month"])
    df["TotalBill_KES"] = df["EnergyBill_KES"] + df["DemandBill_KES"] + df["Fixed_KES"] + df["Diesel_KES"]
    return df.reset_index(drop=True)


def compute_summary_stats(hourly: pd.DataFrame, monthly: pd.DataFrame) -> dict:
    """Derive key stats used for UI metrics."""
    avg_daily_surplus = hourly["PVSurplus_kW"].sum() / 7
    peak_demand_kw = hourly["Load_kW"].max()
    avg_peak_load = hourly.loc[hourly["IsPeak"], "Load_kW"].mean()
    avg_offpeak_load = hourly.loc[~hourly["IsPeak"], "Load_kW"].mean()

    avg_monthly_bill = monthly["TotalBill_KES"].mean()
    avg_diesel = monthly["Diesel_KES"].mean()
    annual_diesel = monthly["Diesel_KES"].sum()
    annual_total_bill = monthly["TotalBill_KES"].sum()

    return {
        "avg_daily_surplus_kwh": round(avg_daily_surplus, 1),
        "peak_demand_kw": round(peak_demand_kw, 1),
        "avg_peak_load_kw": round(avg_peak_load, 1),
        "avg_offpeak_load_kw": round(avg_offpeak_load, 1),
        "avg_monthly_bill_kes": round(avg_monthly_bill, 0),
        "avg_monthly_diesel_kes": round(avg_diesel, 0),
        "annual_diesel_kes": round(annual_diesel, 0),
        "annual_total_bill_kes": round(annual_total_bill, 0),
    }
