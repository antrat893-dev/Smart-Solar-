REALISTIC_COST_PER_KW_INR = {
    "Monocrystalline": 65000,
    "Polycrystalline": 55000,
    "Thin-Film": 45000,
}

ASSUMED_TARIFF_PER_KWH_INR = 7.0  # varies by state/DISCOM

# PM Surya Ghar slabs
SUBSIDY_SLAB_1_RATE = 30000  # Rs per kW, first 2 kW
SUBSIDY_SLAB_1_CAP_KW = 2
SUBSIDY_SLAB_2_RATE = 18000  # Rs per kW, next 1 kW (2-3 kW)
SUBSIDY_SLAB_2_CAP_KW = 1
SUBSIDY_MAX_INR = 78000      # nothing beyond 3 kW


def calculate_pm_surya_ghar_subsidy(capacity_kw: float) -> float:
    capacity_kw = max(capacity_kw, 0)

    if capacity_kw <= SUBSIDY_SLAB_1_CAP_KW:
        subsidy = capacity_kw * SUBSIDY_SLAB_1_RATE
    else:
        slab1 = SUBSIDY_SLAB_1_CAP_KW * SUBSIDY_SLAB_1_RATE
        remaining_kw = min(capacity_kw - SUBSIDY_SLAB_1_CAP_KW, SUBSIDY_SLAB_2_CAP_KW)
        slab2 = remaining_kw * SUBSIDY_SLAB_2_RATE
        subsidy = slab1 + slab2

    return round(min(subsidy, SUBSIDY_MAX_INR), 2)


def compute_realistic_financials(capacity_kw: float, panel_type: str, predicted_output_kwh: float) -> dict:
    cost_per_kw = REALISTIC_COST_PER_KW_INR.get(panel_type, REALISTIC_COST_PER_KW_INR["Polycrystalline"])

    estimated_cost_inr = round(capacity_kw * cost_per_kw, 2)
    subsidy_inr = calculate_pm_surya_ghar_subsidy(capacity_kw)
    net_cost_inr = round(estimated_cost_inr - subsidy_inr, 2)

    annual_savings_inr = round(predicted_output_kwh * ASSUMED_TARIFF_PER_KWH_INR, 2)
    payback_years = round(net_cost_inr / annual_savings_inr, 2) if annual_savings_inr > 0 else None

    return {
        "estimated_cost_inr": estimated_cost_inr,
        "subsidy_inr": subsidy_inr,
        "net_cost_inr": net_cost_inr,
        "assumed_tariff_per_kwh_inr": ASSUMED_TARIFF_PER_KWH_INR,
        "annual_savings_inr": annual_savings_inr,
        "payback_years_after_subsidy": payback_years,
        "subsidy_scheme": "PM Surya Ghar: Muft Bijli Yojana (MNRE, 2026 rates)",
        "note": "Realistic India market estimate, distinct from the model's internal relative ROI figure.",
    }
