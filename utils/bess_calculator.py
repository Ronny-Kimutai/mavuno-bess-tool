"""
bess_calculator.py
Local BESS sizing calculations — no AI dependency.
"""


def estimate_scenario(
    scenario: str,
    avg_daily_surplus_kwh: float,
    backup_critical_load_kw: float,
    backup_autonomy_hrs: float,
    peak_demand_kva: float,
    tariff_peak: float,
    tariff_offpeak: float,
    demand_charge_kva: float,
    bess_cost_eur_kwh: float,
    exchange_rate_kes_eur: float,
    annual_tariff_escalation: float,
    project_lifetime_years: int,
) -> dict:
    """
    Analytical estimate for a given scenario.
    Scenarios: 'conservative', 'recommended', 'aggressive'
    """

    multipliers = {
        "conservative": {"power": 0.7, "capacity": 0.8, "shave": 0.05},
        "recommended":  {"power": 1.0, "capacity": 1.0, "shave": 0.10},
        "aggressive":   {"power": 1.3, "capacity": 1.3, "shave": 0.15},
    }
    m = multipliers[scenario]

    # Backup sizing
    backup_capacity_kwh = (backup_critical_load_kw * backup_autonomy_hrs) / 0.80

    # Surplus absorption sizing
    surplus_capacity_kwh = avg_daily_surplus_kwh / 0.90

    base_capacity_kwh = max(backup_capacity_kwh, surplus_capacity_kwh)

    capacity_kwh = round(base_capacity_kwh * m["capacity"] / 10) * 10
    power_kw = round((capacity_kwh / 2) * m["power"] / 5) * 5

    # Savings estimates
    annual_surplus_captured_kwh = min(avg_daily_surplus_kwh, capacity_kwh * 0.90) * 365
    pv_savings_kes = annual_surplus_captured_kwh * (tariff_peak - 5)

    demand_reduction_kva = peak_demand_kva * m["shave"]
    demand_savings_kes = demand_reduction_kva * demand_charge_kva * 12

    daily_arbitrage_kwh = min(capacity_kwh * 0.8, avg_daily_surplus_kwh)
    arbitrage_savings_kes = daily_arbitrage_kwh * (tariff_peak - tariff_offpeak) * 365 * 0.90

    total_annual_savings_kes = pv_savings_kes + demand_savings_kes + arbitrage_savings_kes

    # Cost & payback
    bess_cost_kes = capacity_kwh * bess_cost_eur_kwh * exchange_rate_kes_eur
    simple_payback_years = bess_cost_kes / total_annual_savings_kes if total_annual_savings_kes > 0 else 99

    r = annual_tariff_escalation
    n = project_lifetime_years
    if r != 0:
        npv_savings = total_annual_savings_kes * ((1 - (1 + r) ** -n) / r) * (1 + r)
    else:
        npv_savings = total_annual_savings_kes * n
    npv = npv_savings - bess_cost_kes

    return {
        "scenario": scenario.capitalize(),
        "power_kw": power_kw,
        "capacity_kwh": capacity_kwh,
        "bess_cost_kes": round(bess_cost_kes, 0),
        "bess_cost_kes_display": f"{bess_cost_kes/1_000_000:.2f}M",
        "pv_savings_kes": round(pv_savings_kes, 0),
        "demand_savings_kes": round(demand_savings_kes, 0),
        "arbitrage_savings_kes": round(arbitrage_savings_kes, 0),
        "total_annual_savings_kes": round(total_annual_savings_kes, 0),
        "total_annual_savings_display": f"{total_annual_savings_kes/1_000_000:.2f}M",
        "simple_payback_years": round(simple_payback_years, 1),
        "npv_kes": round(npv, 0),
        "npv_display": f"{npv/1_000_000:.2f}M",
        "backup_capacity_kwh": round(backup_capacity_kwh, 1),
        "pv_self_consumption_increase_pct": round(
            min(annual_surplus_captured_kwh / (avg_daily_surplus_kwh * 365 + 1e-9) * 100, 100), 1
        ),
        "peak_demand_reduction_kva": round(demand_reduction_kva, 1),
        "backup_autonomy_hrs": round(backup_autonomy_hrs, 1),
    }


def build_charge_discharge_strategy(hourly_df, capacity_kwh: float, power_kw: float) -> list[dict]:
    """
    Simulate a rule-based charge/discharge schedule over the 7-day week.
    """
    soc = capacity_kwh * 0.5
    schedule = []

    for _, row in hourly_df.iterrows():
        surplus = row["PVSurplus_kW"]
        is_peak = row["IsPeak"]
        load = row["Load_kW"]

        if surplus > 0 and soc < capacity_kwh * 0.95:
            charge = min(surplus, power_kw, (capacity_kwh * 0.95 - soc))
            soc = min(soc + charge * 0.90, capacity_kwh)
            action = "Charging (PV)"
        elif not is_peak and soc < capacity_kwh * 0.90:
            charge = min(power_kw * 0.5, (capacity_kwh * 0.90 - soc))
            soc = min(soc + charge * 0.90, capacity_kwh)
            action = "Charging (Grid)"
        elif is_peak and soc > capacity_kwh * 0.20 and load > 70:
            discharge = min(power_kw, soc - capacity_kwh * 0.20)
            soc = max(soc - discharge / 0.90, capacity_kwh * 0.20)
            action = "Discharging"
        else:
            action = "Idle"

        schedule.append({
            "label": f"Day {int(row['Day'])} {row['Time']}",
            "day": int(row["Day"]),
            "hour": int(row["Hour"]),
            "day_type": row["DayType"],
            "soc_pct": round((soc / capacity_kwh) * 100, 1),
            "action": action,
            "load_kw": row["Load_kW"],
            "pv_kw": row["PV_kW"],
        })

    return schedule
