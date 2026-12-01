"""
Explain the RandomForestRegressor's predictions using SHAP.

Instead of just outputting "capacity = 5.2 kW", this shows WHICH input
(irradiance, consumption, roof area, budget, shading) pushed the prediction
up or down and by how much -- builds user trust and helps debug the model.

Usage:
    python explain_regressor.py
"""

import joblib
import pandas as pd
import numpy as np
import shap

reg_bundle = joblib.load("solar_regressor.pkl")
model = reg_bundle["model"]
feature_cols = reg_bundle["feature_cols"]
target_cols = reg_bundle["target_cols"]  # [capacity, output, roi]

# Background dataset for SHAP (a small sample of realistic rows keeps this fast)
df = pd.read_csv("solar_dataset.csv")
background = df[feature_cols].sample(200, random_state=42)

explainer = shap.TreeExplainer(model, background)

# --- Example: explain one specific prediction ------------------------------
sample = pd.DataFrame([{
    "irradiance_kwh_m2_day": 5.2,
    "monthly_consumption_kwh": 600,
    "roof_area_m2": 80,
    "budget": 12000,
    "shading_class": 1,
}])

shap_values = explainer.shap_values(sample)
# Actual shape for this multi-output RandomForestRegressor + this SHAP version
# is (n_samples, n_features, n_targets) -- NOT (n_targets, n_samples, n_features).
# Always print sv.shape and check before assuming a layout; it varies by
# SHAP version and model type.
prediction = model.predict(sample)[0]

print("=== Prediction ===")
for i, t in enumerate(target_cols):
    print(f"  {t}: {prediction[i]:.2f}")

print("\n=== Why (SHAP contribution per feature) ===")
for t_idx, target in enumerate(target_cols):
    print(f"\n-- {target} --")
    contributions = shap_values[0, :, t_idx]  # sample 0, all features, this target
    base_value = explainer.expected_value[t_idx]
    print(f"  Baseline (avg over dataset): {base_value:.2f}")
    # Sort features by absolute impact, most influential first
    order = np.argsort(-np.abs(contributions))
    for idx in order:
        feat = feature_cols[idx]
        val = sample.iloc[0][feat]
        contrib = contributions[idx]
        direction = "increased" if contrib > 0 else "decreased"
        print(f"  {feat:26s} = {val:<10} {direction} it by {abs(contrib):.2f}")

print("\nUse this per-prediction breakdown in the app to show users e.g.")
print("'Your monthly consumption was the biggest driver of your system size;")
print(" your limited roof area reduced it slightly.'")
