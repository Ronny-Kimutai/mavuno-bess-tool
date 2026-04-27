"""
app.py — Mavuno Foods BESS Sizing Tool
Pure calculation — no AI API required. No sidebar.
"""

import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import streamlit as st

from utils import (
    load_tool_inputs,
    load_hourly_data,
    load_monthly_billing,
    compute_summary_stats,
    estimate_scenario,
    build_charge_discharge_strategy,
)

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Mavuno BESS Sizing Tool",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    [data-testid="collapsedControl"] { display: none; }
    [data-testid="stSidebar"] { display: none; }
    .scenario-card {
        border-radius: 10px;
        padding: 20px;
        margin-bottom: 12px;
    }
    .conservative { background: #0d2137; border-left: 4px solid #4a9eff; }
    .recommended  { background: #0d2d1a; border-left: 4px solid #2ecc71; }
    .aggressive   { background: #2d1a0d; border-left: 4px solid #e67e22; }
    .stTabs [data-baseweb="tab-list"] { gap: 8px; }
    .stTabs [data-baseweb="tab"] { border-radius: 6px 6px 0 0; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Load data ─────────────────────────────────────────────────────────────────
@st.cache_data
def get_data():
    ti = load_tool_inputs()
    hourly = load_hourly_data()
    monthly = load_monthly_billing()
    stats = compute_summary_stats(hourly, monthly)
    return ti, hourly, monthly, stats

tool_inputs, hourly_df, monthly_df, summary_stats = get_data()

# ── Page header ───────────────────────────────────────────────────────────────
st.markdown("## ⚡ Mavuno Foods — BESS Sizing Tool")
st.caption("Nairobi Industrial Area, Kenya · KPLC SC5 Tariff · 200 kWp PV")
st.divider()

# ── Main tabs ─────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4 = st.tabs(
    ["📊 Data Overview", "⚡ BESS Analysis", "📈 Load & PV Profiles", "📅 Monthly Billing"]
)


# ────────────────────────────────────────────────────────────
# TAB 1: Data Overview
# ────────────────────────────────────────────────────────────
with tab1:
    st.header("Mavuno Foods — Site Summary")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Annual Electricity + Diesel", f"KES {summary_stats['annual_total_bill_kes']/1_000_000:.1f}M")
    c2.metric("Annual Diesel Cost", f"KES {summary_stats['annual_diesel_kes']/1_000_000:.2f}M")
    c3.metric("Avg Daily PV Surplus", f"{summary_stats['avg_daily_surplus_kwh']} kWh")
    c4.metric("Peak Recorded Demand", f"{summary_stats['peak_demand_kw']} kW")

    st.divider()
    col_l, col_r = st.columns(2)

    with col_l:
        st.subheader("🏭 Company Profile")
        st.markdown("""
| Parameter | Value |
|---|---|
| **Sector** | Food & Beverage Manufacturing |
| **Grid** | KPLC SC5 — 33kV / 415V |
| **Operating Hours** | 05:00–22:00 Mon–Sat |
| **Installed PV** | 200 kWp rooftop mono-PERC |
| **Grid Outages** | ~72 hrs/month (load-shedding) |
| **Diesel Backup** | 150 kVA genset @ 80 L/hr |
| **Diesel Price** | 145 KES/litre |
        """)

    with col_r:
        st.subheader("💡 Tariff Structure (KPLC SC5)")
        st.markdown("""
| Component | Rate |
|---|---|
| **Peak energy** (06:00–22:00) | 21.5 KES/kWh |
| **Off-peak energy** (22:00–06:00) | 10.2 KES/kWh |
| **Fuel Cost Adjustment** | 3.2 KES/kWh |
| **ERC Levy** | 0.3 KES/kWh |
| **All-in peak tariff** | **25.0 KES/kWh** |
| **All-in off-peak tariff** | **13.7 KES/kWh** |
| **Demand charge** | 850 KES/kVA/month |
| **Fixed (meter rent)** | 2,200 KES/month |
| **Tariff arbitrage spread** | **11.3 KES/kWh** |
        """)

    st.subheader("📋 Raw Tool Inputs")
    rows = [{"Parameter": k, "Value": v["value"], "Unit": v["unit"], "Description": v["description"]}
            for k, v in tool_inputs.items()]
    st.dataframe(pd.DataFrame(rows), use_container_width=True, height=300)


# ────────────────────────────────────────────────────────────
# TAB 2: BESS Analysis — inputs live here
# ────────────────────────────────────────────────────────────
with tab2:
    st.header("⚡ BESS Sizing Analysis")

    # ── Input panels ─────────────────────────────────────────
    st.subheader("🎛️ Parameters")

    with st.expander("📥 Load & Tariff", expanded=True):
        i1, i2, i3 = st.columns(3)
        with i1:
            avg_consumption = st.number_input(
                "Avg Monthly Consumption (kWh)",
                value=tool_inputs.get("avg_monthly_consumption_kwh", {}).get("value", 68900.0),
                step=100.0,
            )
            peak_demand_kva = st.number_input(
                "Avg Peak Demand (kVA)",
                value=tool_inputs.get("peak_demand_kva", {}).get("value", 100.0),
                step=1.0,
            )
        with i2:
            tariff_peak = st.number_input(
                "Peak Tariff (KES/kWh) 06:00–22:00",
                value=tool_inputs.get("tariff_peak_kesh_kwh", {}).get("value", 25.0),
                step=0.1,
            )
            tariff_offpeak = st.number_input(
                "Off-peak Tariff (KES/kWh) 22:00–06:00",
                value=tool_inputs.get("tariff_offpeak_kesh_kwh", {}).get("value", 13.7),
                step=0.1,
            )
        with i3:
            demand_charge = st.number_input(
                "Demand Charge (KES/kVA/month)",
                value=tool_inputs.get("demand_charge_kesh_kva", {}).get("value", 850.0),
                step=10.0,
            )

    with st.expander("☀️ PV System", expanded=True):
        j1, j2, j3, j4 = st.columns(4)
        with j1:
            pv_kwp = st.number_input(
                "Installed PV (kWp)",
                value=tool_inputs.get("pv_installed_kwp", {}).get("value", 200.0),
                step=10.0,
            )
        with j2:
            avg_daily_pv = st.number_input(
                "Avg Daily PV Generation (kWh)",
                value=tool_inputs.get("avg_daily_pv_generation_kwh", {}).get("value", 200.0),
                step=5.0,
            )
        with j3:
            avg_daily_surplus = st.number_input(
                "Avg Daily PV Surplus (kWh)",
                value=tool_inputs.get("avg_daily_surplus_kwh", {}).get("value", 70.0),
                step=5.0,
            )
        with j4:
            feed_in_tariff = st.number_input(
                "Feed-in Tariff (KES/kWh)",
                value=tool_inputs.get("feed_in_tariff_kesh", {}).get("value", 5.0),
                step=0.5,
            )

    with st.expander("🔋 Constraints & Costs", expanded=True):
        k1, k2, k3, k4 = st.columns(4)
        with k1:
            critical_load = st.number_input(
                "Critical Backup Load (kW)",
                value=tool_inputs.get("backup_critical_load_kw", {}).get("value", 45.0),
                step=1.0,
            )
            backup_hrs = st.number_input(
                "Backup Autonomy Target (hrs)",
                value=tool_inputs.get("backup_autonomy_target_hrs", {}).get("value", 2.0),
                step=0.5,
            )
        with k2:
            max_payback = st.number_input(
                "Max Acceptable Payback (years)",
                value=tool_inputs.get("max_payback_years", {}).get("value", 8.0),
                step=0.5,
            )
            bess_cost_eur = st.number_input(
                "BESS Installed Cost (EUR/kWh)",
                value=tool_inputs.get("bess_cost_reference_eur_kwh", {}).get("value", 180.0),
                step=5.0,
            )
        with k3:
            exchange_rate = st.number_input(
                "Exchange Rate (KES/EUR)",
                value=tool_inputs.get("exchange_rate_kes_eur", {}).get("value", 129.5),
                step=0.5,
            )
            project_lifetime = int(st.number_input(
                "Project Lifetime (years)",
                value=tool_inputs.get("project_lifetime_years", {}).get("value", 15.0),
                step=1.0,
            ))
        with k4:
            annual_escalation = st.number_input(
                "Annual Tariff Escalation (%)",
                value=tool_inputs.get("annual_tariff_escalation", {}).get("value", 0.06) * 100,
                step=0.5,
                format="%.1f",
            ) / 100

    st.divider()

    # ── Calculate scenarios ───────────────────────────────────
    calc_kwargs = dict(
        avg_daily_surplus_kwh=avg_daily_surplus,
        backup_critical_load_kw=critical_load,
        backup_autonomy_hrs=backup_hrs,
        peak_demand_kva=peak_demand_kva,
        tariff_peak=tariff_peak,
        tariff_offpeak=tariff_offpeak,
        demand_charge_kva=demand_charge,
        bess_cost_eur_kwh=bess_cost_eur,
        exchange_rate_kes_eur=exchange_rate,
        annual_tariff_escalation=annual_escalation,
        project_lifetime_years=project_lifetime,
    )

    est_c = estimate_scenario("conservative", **calc_kwargs)
    est_r = estimate_scenario("recommended", **calc_kwargs)
    est_a = estimate_scenario("aggressive", **calc_kwargs)

    # ── Scenario cards ────────────────────────────────────────
    def render_scenario_card(est: dict, css_class: str):
        icon = {"conservative": "🔵", "recommended": "🟢", "aggressive": "🟠"}[css_class]
        focus = {
            "Conservative": "Backup + minimal PV capture",
            "Recommended": "Balanced — best value",
            "Aggressive": "Maximum savings + arbitrage",
        }[est["scenario"]]

        st.markdown(f'<div class="scenario-card {css_class}">', unsafe_allow_html=True)

        col_h1, col_h2 = st.columns([2, 1])
        with col_h1:
            st.subheader(f"{icon} {est['scenario']} — {focus}")
        with col_h2:
            pb = est["simple_payback_years"]
            color = "green" if pb <= max_payback else "orange"
            st.markdown(
                f"<h3 style='color:{color};text-align:right'>⏱ {pb:.1f} yr payback</h3>",
                unsafe_allow_html=True,
            )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Power", f"{est['power_kw']} kW")
        c2.metric("Capacity", f"{est['capacity_kwh']} kWh")
        c3.metric("Annual Savings", f"KES {est['total_annual_savings_kes']/1_000_000:.2f}M")
        c4.metric("CAPEX", f"KES {est['bess_cost_kes']/1_000_000:.2f}M")

        c5, c6, c7, c8 = st.columns(4)
        c5.metric("Backup Autonomy", f"{est['backup_autonomy_hrs']:.1f} hrs")
        c6.metric("Peak Demand Cut", f"{est['peak_demand_reduction_kva']} kVA")
        c7.metric("NPV", f"KES {est['npv_kes']/1_000_000:.2f}M")
        c8.metric("PV Self-Use ↑", f"{est['pv_self_consumption_increase_pct']}%")

        st.markdown("**💰 Annual Savings Breakdown**")
        sb1, sb2, sb3 = st.columns(3)
        sb1.metric("PV Self-Consumption", f"KES {est['pv_savings_kes']/1_000:.0f}K")
        sb2.metric("Demand Charge Savings", f"KES {est['demand_savings_kes']/1_000:.0f}K")
        sb3.metric("Tariff Arbitrage", f"KES {est['arbitrage_savings_kes']/1_000:.0f}K")

        st.markdown("</div>", unsafe_allow_html=True)

    st.subheader("🔋 Three BESS Scenarios")
    for est, css in [(est_c, "conservative"), (est_r, "recommended"), (est_a, "aggressive")]:
        render_scenario_card(est, css)

    # ── Daily strategy ────────────────────────────────────────
    st.subheader("🔄 Daily Charge / Discharge Strategy")
    cols = st.columns(4)
    strategy = [
        ("🌙", "Off-peak (22:00–06:00)", "Charge from grid at low tariff (10.2 KES/kWh) to fill BESS for next day peak."),
        ("☀️", "PV Surplus (10:00–14:00)", f"Absorb up to {avg_daily_surplus:.0f} kWh surplus. Prioritise BESS over grid export."),
        ("⚡", "Evening Peak (18:00–22:00)", "Discharge BESS to shave peak demand and displace expensive grid energy (25.0 KES/kWh)."),
        ("🛡️", "Backup Reserve", f"Maintain ≥20% SOC at all times for {backup_hrs:.0f}-hr critical load backup ({critical_load:.0f} kW)."),
    ]
    for col, (icon, label, desc) in zip(cols, strategy):
        with col:
            st.markdown(f"**{icon} {label}**")
            st.write(desc)

    # ── Comparison table ──────────────────────────────────────
    st.subheader("📊 Scenario Comparison")
    comparison = []
    for est in [est_c, est_r, est_a]:
        comparison.append({
            "Scenario": est["scenario"],
            "Power (kW)": est["power_kw"],
            "Capacity (kWh)": est["capacity_kwh"],
            "CAPEX (KES)": f"{est['bess_cost_kes']/1_000_000:.2f}M",
            "Annual Savings (KES)": f"{est['total_annual_savings_kes']/1_000_000:.2f}M",
            "Simple Payback (yrs)": est["simple_payback_years"],
            "NPV (KES)": f"{est['npv_kes']/1_000_000:.2f}M",
            "Backup Autonomy (hrs)": est["backup_autonomy_hrs"],
        })
    st.dataframe(pd.DataFrame(comparison), use_container_width=True, hide_index=True)

    # ── SOC chart ─────────────────────────────────────────────
    st.subheader("🔋 Simulated Battery SOC — Recommended Scenario (7-day week)")
    schedule = build_charge_discharge_strategy(hourly_df, est_r["capacity_kwh"], est_r["power_kw"])
    sched_df = pd.DataFrame(schedule)

    colour_map = {
        "Charging (PV)": "#2ecc71",
        "Charging (Grid)": "#4a9eff",
        "Discharging": "#e74c3c",
        "Idle": "#7f8c8d",
    }
    fig_soc = go.Figure()
    for action, colour in colour_map.items():
        mask = sched_df["action"] == action
        fig_soc.add_trace(go.Scatter(
            x=sched_df.loc[mask, "label"],
            y=sched_df.loc[mask, "soc_pct"],
            mode="markers",
            name=action,
            marker=dict(color=colour, size=6),
        ))
    fig_soc.add_hline(y=20, line_dash="dot", line_color="red", annotation_text="Min SOC (20%)")
    fig_soc.add_hline(y=90, line_dash="dot", line_color="green", annotation_text="Max SOC (90%)")
    fig_soc.update_layout(
        template="plotly_dark",
        xaxis_title="Day / Hour",
        yaxis_title="State of Charge (%)",
        yaxis=dict(range=[0, 105]),
        height=380,
        margin=dict(t=20),
        xaxis=dict(tickangle=45, nticks=28),
    )
    st.plotly_chart(fig_soc, use_container_width=True)

    # ── Payback bar chart ─────────────────────────────────────
    st.subheader("⏱ Payback Period Comparison")
    fig_pb = go.Figure()
    scenarios = ["Conservative", "Recommended", "Aggressive"]
    paybacks = [est_c["simple_payback_years"], est_r["simple_payback_years"], est_a["simple_payback_years"]]
    colors = ["#4a9eff", "#2ecc71", "#e67e22"]
    fig_pb.add_trace(go.Bar(
        x=scenarios, y=paybacks, marker_color=colors,
        text=[f"{p:.1f} yrs" for p in paybacks], textposition="auto",
    ))
    fig_pb.add_hline(y=max_payback, line_dash="dot", line_color="red",
                     annotation_text=f"Max acceptable ({max_payback:.0f} yrs)")
    fig_pb.update_layout(template="plotly_dark", yaxis_title="Years", height=300, margin=dict(t=20))
    st.plotly_chart(fig_pb, use_container_width=True)


# ────────────────────────────────────────────────────────────
# TAB 3: Load & PV Profiles
# ────────────────────────────────────────────────────────────
with tab3:
    st.header("📈 Weekly Load & PV Generation Profile")

    day_filter = st.selectbox(
        "Filter by day",
        ["All Days"] + list(hourly_df["DayType"].unique()),
    )
    plot_df = hourly_df if day_filter == "All Days" else hourly_df[hourly_df["DayType"] == day_filter]

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["Load_kW"],
                              name="Load (kW)", line=dict(color="#e74c3c", width=2)))
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["PV_kW"],
                              name="PV Generation (kW)", line=dict(color="#f1c40f", width=2),
                              fill="tozeroy", fillcolor="rgba(241,196,15,0.15)"))
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["PVSurplus_kW"],
                              name="PV Surplus (kW)", line=dict(color="#2ecc71", width=1.5),
                              fill="tozeroy", fillcolor="rgba(46,204,113,0.20)"))
    fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df["GridImport_kW"],
                              name="Grid Import (kW)", line=dict(color="#4a9eff", width=1.5, dash="dot")))

    peak_rows = plot_df[plot_df["IsPeak"]]
    for idx in peak_rows.index:
        fig.add_vrect(x0=idx - 0.4, x1=idx + 0.4, fillcolor="rgba(255,100,0,0.04)", line_width=0)

    fig.update_layout(
        template="plotly_dark",
        height=420,
        xaxis_title="Hour Index",
        yaxis_title="Power (kW)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(t=40),
    )
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Average Daily Load Profile by Day Type")
    avg_by_day = hourly_df.groupby(["DayType", "Hour"])[["Load_kW", "PV_kW", "PVSurplus_kW"]].mean().reset_index()
    day_sel = st.selectbox("Select day type", hourly_df["DayType"].unique(), key="day_sel2")
    d = avg_by_day[avg_by_day["DayType"] == day_sel]

    fig2 = go.Figure()
    fig2.add_trace(go.Bar(x=d["Hour"], y=d["Load_kW"], name="Avg Load", marker_color="#e74c3c", opacity=0.8))
    fig2.add_trace(go.Bar(x=d["Hour"], y=d["PV_kW"], name="Avg PV", marker_color="#f1c40f", opacity=0.8))
    fig2.add_trace(go.Scatter(x=d["Hour"], y=d["PVSurplus_kW"],
                               name="Avg Surplus", line=dict(color="#2ecc71", width=2)))
    fig2.update_layout(
        template="plotly_dark",
        barmode="overlay",
        xaxis=dict(title="Hour of Day", dtick=1),
        yaxis_title="kW",
        height=350,
        margin=dict(t=20),
    )
    st.plotly_chart(fig2, use_container_width=True)

    st.subheader("Raw Hourly Data")
    st.dataframe(
        hourly_df[["Day", "DayType", "Hour", "Time", "Load_kW", "PV_kW",
                   "NetLoad_kW", "GridImport_kW", "PVSurplus_kW", "Notes"]],
        use_container_width=True, height=300,
    )


# ────────────────────────────────────────────────────────────
# TAB 4: Monthly Billing
# ────────────────────────────────────────────────────────────
with tab4:
    st.header("📅 Monthly Billing Analysis")

    c1, c2, c3 = st.columns(3)
    c1.metric("Annual Total Spend", f"KES {monthly_df['TotalBill_KES'].sum()/1_000_000:.2f}M")
    c2.metric("Annual Diesel Spend", f"KES {monthly_df['Diesel_KES'].sum()/1_000_000:.2f}M")
    c3.metric("Annual PV Self-Use", f"{monthly_df['PVSelfUse_kWh'].sum():,.0f} kWh")

    fig3 = go.Figure()
    months = monthly_df["Month"]
    fig3.add_trace(go.Bar(x=months, y=monthly_df["EnergyBill_KES"]/1000, name="Energy (KKES)", marker_color="#4a9eff"))
    fig3.add_trace(go.Bar(x=months, y=monthly_df["DemandBill_KES"]/1000, name="Demand (KKES)", marker_color="#e74c3c"))
    fig3.add_trace(go.Bar(x=months, y=monthly_df["Diesel_KES"]/1000, name="Diesel (KKES)", marker_color="#e67e22"))
    fig3.add_trace(go.Bar(x=months, y=monthly_df["Fixed_KES"]/1000, name="Fixed (KKES)", marker_color="#7f8c8d"))
    fig3.update_layout(
        template="plotly_dark",
        barmode="stack",
        yaxis_title="Cost (KES '000)",
        height=380,
        margin=dict(t=20),
    )
    st.plotly_chart(fig3, use_container_width=True)

    col_pv, col_dem = st.columns(2)
    with col_pv:
        st.subheader("PV Generation vs Self-Use")
        fig4 = go.Figure()
        fig4.add_trace(go.Bar(x=months, y=monthly_df["PVGen_kWh"], name="PV Generated",
                               marker_color="#f1c40f", opacity=0.7))
        fig4.add_trace(go.Bar(x=months, y=monthly_df["PVSelfUse_kWh"], name="PV Self-Used",
                               marker_color="#2ecc71"))
        fig4.update_layout(template="plotly_dark", barmode="overlay", height=300, margin=dict(t=20))
        st.plotly_chart(fig4, use_container_width=True)

    with col_dem:
        st.subheader("Monthly Peak Demand")
        fig5 = px.line(monthly_df, x="Month", y="PeakDemand_kVA",
                        markers=True, template="plotly_dark",
                        color_discrete_sequence=["#e74c3c"])
        fig5.add_hline(y=100, line_dash="dot", annotation_text="Avg 100 kVA")
        fig5.update_layout(height=300, margin=dict(t=20))
        st.plotly_chart(fig5, use_container_width=True)

    st.subheader("Monthly Billing Table")
    display_df = monthly_df.copy()
    for col in ["EnergyBill_KES", "DemandBill_KES", "Diesel_KES", "TotalBill_KES"]:
        display_df[col] = display_df[col].apply(lambda x: f"KES {x:,.0f}")
    st.dataframe(display_df, use_container_width=True)
