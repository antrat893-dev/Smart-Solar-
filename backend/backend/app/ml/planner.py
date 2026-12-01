import math

from app.ml.subsidy import REALISTIC_COST_PER_KW_INR as COST_PER_KW

AREA_PER_KW_M2 = {"Monocrystalline": 5.5, "Polycrystalline": 6.5, "Thin-Film": 9.0}
PERFORMANCE_RATIO = 0.8
MIN_SYSTEM_KW = 1.0

# Time-of-day shading: midday sun is strongest, so it gets the biggest weight
SLOT_WEIGHTS = {"morning": 0.30, "midday": 0.45, "afternoon": 0.25}
CLASS_FACTOR = {0: 1.0, 1: 0.6, 2: 0.25}  # full sun / partial / heavy shade
DEFAULT_SHADE_CLASS = 1                    # empty slot is treated as partial shade

MIN_BUDGET_INR = min(COST_PER_KW.values()) * MIN_SYSTEM_KW       # 45,000
MIN_ROOF_AREA_M2 = min(AREA_PER_KW_M2.values()) * MIN_SYSTEM_KW  # 5.5

LIMIT_LABELS = {
    "consumption": "Electricity need",
    "minimum": "Minimum system size",
    "roof": "Usable roof area",
    "budget": "Budget",
}


def compute_shade_factor(slot_classes):
    # shade_factor = 0.30*morning + 0.45*midday + 0.25*afternoon
    total = 0.0
    for slot, weight in SLOT_WEIGHTS.items():
        c = slot_classes.get(slot)
        if c is None:
            c = DEFAULT_SHADE_CLASS
        total += weight * CLASS_FACTOR[c]
    return round(total, 4)


def factor_to_class(shade_factor):
    # the ML regressor still expects an integer class
    if shade_factor >= 0.85:
        return 0
    if shade_factor >= 0.45:
        return 1
    return 2


def confidence_level(photo_count):
    return {0: "low", 1: "low", 2: "medium"}.get(photo_count, "high")


def _floor2(x):
    return math.floor(x * 100 + 1e-9) / 100


def check_feasibility(budget, roof_area):
    """None if some panel type can reach the minimum system size, else {"reason", "message"}."""
    feasible = any(
        budget >= COST_PER_KW[p] * MIN_SYSTEM_KW and roof_area >= AREA_PER_KW_M2[p] * MIN_SYSTEM_KW
        for p in COST_PER_KW
    )
    if feasible:
        return None

    if budget < MIN_BUDGET_INR:
        return {
            "reason": "budget_too_low",
            "message": (f"Budget too low: the smallest installable system ({MIN_SYSTEM_KW:g} kW) "
                        f"needs at least Rs {MIN_BUDGET_INR:,.0f} upfront (Thin-Film)."),
        }
    if roof_area < MIN_ROOF_AREA_M2:
        return {
            "reason": "roof_too_small",
            "message": (f"Usable roof area too small: {MIN_SYSTEM_KW:g} kW needs at least "
                        f"{MIN_ROOF_AREA_M2:g} m2 (Monocrystalline)."),
        }
    return {
        "reason": "budget_and_roof_mismatch",
        "message": (f"No panel type can reach {MIN_SYSTEM_KW:g} kW with this budget and roof area. "
                    "Thin-Film needs Rs 45,000 and 9 m2, Polycrystalline Rs 55,000 and 6.5 m2, "
                    "Monocrystalline Rs 65,000 and 5.5 m2."),
    }


def plan_system(budget, roof_area, monthly_kwh, irradiance, shade_factor, ml_panel):
    problem = check_feasibility(budget, roof_area)
    if problem:
        return {"feasible": False, **problem}

    yield_per_kw = irradiance * 365 * PERFORMANCE_RATIO * shade_factor
    annual_need = monthly_kwh * 12
    need_kw = annual_need / yield_per_kw
    target_kw = max(need_kw, MIN_SYSTEM_KW)

    def kw_for(panel):
        return min(target_kw, roof_area / AREA_PER_KW_M2[panel], budget / COST_PER_KW[panel])

    # keep the ML pick if it can meet the target, otherwise choose the panel that gets closest
    if ml_panel in COST_PER_KW and kw_for(ml_panel) >= target_kw - 1e-9:
        panel = ml_panel
    else:
        panel = max(COST_PER_KW, key=lambda p: (round(kw_for(p), 6), p == ml_panel, -COST_PER_KW[p]))

    roof_cap = roof_area / AREA_PER_KW_M2[panel]
    budget_cap = budget / COST_PER_KW[panel]
    caps = [("consumption", target_kw), ("roof", roof_cap), ("budget", budget_cap)]
    limit = min(caps, key=lambda c: c[1])[0]

    capacity_kw = _floor2(min(target_kw, roof_cap, budget_cap))
    output_kwh = capacity_kw * yield_per_kw

    if limit == "consumption" and need_kw < MIN_SYSTEM_KW:
        limit = "minimum"
        text = (f"Your electricity use needs only {need_kw:.2f} kW, but the smallest "
                f"installable system is {MIN_SYSTEM_KW:g} kW.")
    elif limit == "consumption":
        text = f"System sized to cover your consumption of {monthly_kwh:g} kWh/month."
    elif limit == "roof":
        text = f"{roof_area:g} m2 of usable roof fits {capacity_kw:.2f} kW of {panel}."
    else:
        text = f"Rs {budget:,.0f} upfront buys {capacity_kw:.2f} kW of {panel}."

    return {
        "feasible": True,
        "panel_type": panel,
        "panel_source": "ml" if panel == ml_panel else "constraint",
        "capacity_kw": capacity_kw,
        "output_kwh": round(output_kwh, 1),
        "need_kw": round(need_kw, 2),
        "coverage_pct": round(output_kwh / annual_need * 100, 1),
        "upfront_cost": round(capacity_kw * COST_PER_KW[panel], 2),
        "yield_per_kw": round(yield_per_kw, 1),
        "shade_factor": shade_factor,
        "limited_by": limit,
        "limited_by_label": LIMIT_LABELS[limit],
        "limited_by_text": text,
    }
