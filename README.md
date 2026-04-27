# ⚡ Mavuno Foods — BESS Sizing Tool

A Battery Energy Storage System (BESS) sizing tool built with **Streamlit**.
Designed for the Mavuno Foods BESS Challenge — Nairobi Industrial Area, Kenya.

**No API key. No AI. No virtual environment complexity.**

---

## 🚀 Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
streamlit run app.py
```

The app opens at **http://localhost:8501**

---

## 📁 Project Structure

```
mavuno-bess-tool/
├── app.py                  # Main Streamlit application
├── requirements.txt        # Python dependencies (4 packages only)
├── README.md
├── data/
│   └── mavuno_foods_bess_challenge.xlsx
└── utils/
    ├── __init__.py
    ├── data_loader.py       # Excel parsing & stats
    └── bess_calculator.py  # BESS sizing calculations
```

---

## 🖥️ App Features

| Tab | What it shows |
|-----|--------------|
| **📊 Data Overview** | Company profile, tariff structure, raw inputs |
| **⚡ BESS Analysis** | 3 BESS scenarios + SOC simulation + payback chart |
| **📈 Load & PV Profiles** | Weekly hourly load vs PV generation charts |
| **📅 Monthly Billing** | 12-month cost breakdown with stacked bar charts |

## 🔋 BESS Scenarios

- 🔵 **Conservative** — backup focus, minimal capital
- 🟢 **Recommended** — balanced value (default pick)
- 🟠 **Aggressive** — maximum savings + tariff arbitrage

All calculations are done locally — adjust any sidebar parameter and results update instantly.
