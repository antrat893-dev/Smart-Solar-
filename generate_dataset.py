

import numpy as np
import pandas as pd

np.random.seed(42)
N = 20000

irradiance = np.random.uniform(2.5, 7.5, N)

monthly_consumption = np.random.uniform(150, 3000, N)

roof_area = np.random.uniform(10, 500, N)

budget = np.random.uniform(1000, 80000, N)

shading_class = np.random.choice([0, 1, 2], size=N, p=[0.5, 0.35, 0.15])
shading_factor_map = {0: 1.00, 1: 0.85, 2: 0.65}
shading_factor = np.array([shading_factor_map[s] for s in shading_class])


performance_ratio = np.random.uniform(0.75, 0.85, N)

tariff = np.random.uniform(0.08, 0.35, N)

annual_consumption = monthly_consumption * 12
required_capacity_kw = annual_consumption / (irradiance * 365 * performance_ratio)


max_capacity_by_roof = roof_area / 6.5
recommended_capacity_kw = np.minimum(required_capacity_kw, max_capacity_by_roof)

panel_specs = {
    "Monocrystalline": {"eff_area_needed": 5.5, "cost_per_kw": 900},
    "Polycrystalline":  {"eff_area_needed": 6.5, "cost_per_kw": 700},
    "Thin-Film":        {"eff_area_needed": 9.0, "cost_per_kw": 500},
}

space_pressure = roof_area / np.clip(required_capacity_kw, 0.1, None)
budget_pressure = budget / np.clip(required_capacity_kw, 0.1, None)

SPACE_TIGHT = 6.0
SPACE_AMPLE = 9.0
BUDGET_LOW = 650

panel_type = []
for i in range(N):
    sp = space_pressure[i]
    bp = budget_pressure[i]
    shade = shading_class[i]

    if sp < SPACE_TIGHT:
        choice = "Monocrystalline"
    elif bp < BUDGET_LOW or (sp > SPACE_AMPLE and shade >= 1):
        choice = "Thin-Film"
    else:
        choice = "Polycrystalline"

    panel_type.append(choice)

panel_type = np.array(panel_type)
cost_per_kw = np.array([panel_specs[p]["cost_per_kw"] for p in panel_type])


max_capacity_by_budget = budget / cost_per_kw
recommended_capacity_kw = np.minimum(recommended_capacity_kw, max_capacity_by_budget)
recommended_capacity_kw = np.clip(recommended_capacity_kw, 0.5, None)


predicted_output_kwh = (
    recommended_capacity_kw * irradiance * 365 * performance_ratio * shading_factor
)


system_cost = recommended_capacity_kw * cost_per_kw
annual_savings = predicted_output_kwh * tariff
annual_savings = np.clip(annual_savings, 1, None) 
roi_years = system_cost / annual_savings
roi_years = np.clip(roi_years, 0.5, 40)  

df = pd.DataFrame({
    "irradiance_kwh_m2_day": irradiance,
    "monthly_consumption_kwh": monthly_consumption,
    "roof_area_m2": roof_area,
    "budget": budget,
    "shading_class": shading_class,         
    "performance_ratio": performance_ratio,
    "tariff_per_kwh": tariff,
    "panel_type": panel_type,                 # classifier target
    "recommended_capacity_kw": recommended_capacity_kw,  # regressor target
    "predicted_output_kwh": predicted_output_kwh,         # regressor target
    "roi_years": roi_years,                               # regressor target
})

df.to_csv("solar_dataset.csv", index=False)
print(df.head(10).to_string())
print("\nShape:", df.shape)
print("\nPanel type distribution:\n", df["panel_type"].value_counts())
print("\nTarget stats:\n", df[["recommended_capacity_kw", "predicted_output_kwh", "roi_years"]].describe())
