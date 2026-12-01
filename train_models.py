

import pandas as pd
import numpy as np
import joblib
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    mean_absolute_error, r2_score,
    accuracy_score, classification_report
)


df = pd.read_csv("solar_dataset.csv")

FEATURE_COLS = [
    "irradiance_kwh_m2_day",
    "monthly_consumption_kwh",
    "roof_area_m2",
    "budget",
    "shading_class",
]

X = df[FEATURE_COLS]


REG_TARGETS = ["recommended_capacity_kw", "predicted_output_kwh", "roi_years"]
y_reg = df[REG_TARGETS]

X_train, X_test, y_train, y_test = train_test_split(
    X, y_reg, test_size=0.2, random_state=42
)

reg_model = RandomForestRegressor(
    n_estimators=300,
    max_depth=18,
    min_samples_leaf=3,
    random_state=42,
    n_jobs=-1,
)
reg_model.fit(X_train, y_train)

y_pred = reg_model.predict(X_test)
print("=== RandomForestRegressor (capacity / output / ROI) ===")
for i, col in enumerate(REG_TARGETS):
    mae = mean_absolute_error(y_test[col], y_pred[:, i])
    r2 = r2_score(y_test[col], y_pred[:, i])
    print(f"  {col:26s}  MAE={mae:10.3f}   R2={r2:.4f}")


y_clf = df["panel_type"]

Xc_train, Xc_test, yc_train, yc_test = train_test_split(
    X, y_clf, test_size=0.2, random_state=42, stratify=y_clf
)

clf_model = DecisionTreeClassifier(
    max_depth=8,
    min_samples_leaf=5,
    random_state=42,
)
clf_model.fit(Xc_train, yc_train)

yc_pred = clf_model.predict(Xc_test)
acc = accuracy_score(yc_test, yc_pred)
print("\n=== DecisionTreeClassifier (panel type) ===")
print(f"  Accuracy = {acc:.4f}\n")
print(classification_report(yc_test, yc_pred))


joblib.dump(
    {"model": reg_model, "feature_cols": FEATURE_COLS, "target_cols": REG_TARGETS},
    "solar_regressor.pkl",
)
joblib.dump(
    {"model": clf_model, "feature_cols": FEATURE_COLS, "classes": list(clf_model.classes_)},
    "solar_panel_classifier.pkl",
)

print("\nSaved: solar_regressor.pkl, solar_panel_classifier.pkl")


reg_bundle = joblib.load("solar_regressor.pkl")
clf_bundle = joblib.load("solar_panel_classifier.pkl")

sample = pd.DataFrame([{
    "irradiance_kwh_m2_day": 5.2,
    "monthly_consumption_kwh": 600,
    "roof_area_m2": 80,
    "budget": 12000,
    "shading_class": 1,
}])

reg_pred = reg_bundle["model"].predict(sample[reg_bundle["feature_cols"]])[0]
clf_pred = clf_bundle["model"].predict(sample[clf_bundle["feature_cols"]])[0]

print("\n=== Sanity check prediction ===")
print("Input:", sample.to_dict(orient="records")[0])
print("Recommended capacity (kW):", round(reg_pred[0], 2))
print("Predicted annual output (kWh):", round(reg_pred[1], 1))
print("ROI (years):", round(reg_pred[2], 2))
print("Recommended panel type:", clf_pred)
