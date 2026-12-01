import os
import json
import joblib
import numpy as np
import pandas as pd
from flask import current_app

SHADING_LABEL_TO_INT = {"full_sun": 0, "partial_shade": 1, "heavy_shade": 2}


class MLModels:
    def __init__(self):
        self.regressor = None
        self.classifier = None
        self.shading_model = None
        self.shading_class_names = None
        self._shading_loaded = False

    def load(self, app):
        # sklearn models load at startup; the TensorFlow model loads on first photo upload
        reg_path = app.config["REGRESSOR_MODEL_PATH"]
        clf_path = app.config["CLASSIFIER_MODEL_PATH"]

        if os.path.exists(reg_path):
            self.regressor = joblib.load(reg_path)
        else:
            app.logger.warning(f"Regressor model not found at {reg_path}")

        if os.path.exists(clf_path):
            self.classifier = joblib.load(clf_path)
        else:
            app.logger.warning(f"Classifier model not found at {clf_path}")

    def _ensure_shading_model(self):
        if self._shading_loaded:
            return
        from tensorflow import keras  # slow import, so only when needed

        shading_path = current_app.config["SHADING_MODEL_PATH"]
        class_names_path = current_app.config["SHADING_CLASS_NAMES_PATH"]

        if os.path.exists(shading_path) and os.path.exists(class_names_path):
            self.shading_model = keras.models.load_model(shading_path)
            with open(class_names_path) as f:
                self.shading_class_names = json.load(f)
        self._shading_loaded = True

    def predict_recommendation(self, irradiance, monthly_consumption, roof_area, budget, shading_class):
        if self.regressor is None or self.classifier is None:
            raise RuntimeError("Regression/classifier models are not loaded.")

        features = pd.DataFrame([{
            "irradiance_kwh_m2_day": irradiance,
            "monthly_consumption_kwh": monthly_consumption,
            "roof_area_m2": roof_area,
            "budget": budget,
            "shading_class": shading_class,
        }])

        reg_cols = self.regressor["feature_cols"]
        capacity, output, roi = self.regressor["model"].predict(features[reg_cols])[0]

        clf_cols = self.classifier["feature_cols"]
        panel_type = self.classifier["model"].predict(features[clf_cols])[0]

        return {
            "recommended_capacity_kw": round(float(capacity), 2),
            "predicted_output_kwh": round(float(output), 1),
            "roi_years": round(float(roi), 2),
            "panel_type": str(panel_type),
        }

    def predict_shading(self, image_path):
        self._ensure_shading_model()
        if self.shading_model is None:
            raise RuntimeError("Shading classifier model is not loaded.")

        from tensorflow import keras

        img = keras.utils.load_img(image_path, target_size=(224, 224))
        img_array = np.expand_dims(keras.utils.img_to_array(img), axis=0)

        probs = self.shading_model.predict(img_array, verbose=0)[0]
        idx = int(np.argmax(probs))
        predicted_class = self.shading_class_names[idx]
        confidence = float(probs[idx])

        # "not_a_roof" exists only if the CNN was trained with the 4th class
        is_not_roof = predicted_class == "not_a_roof" and confidence >= 0.5

        return {
            "predicted_class": predicted_class,
            "not_a_roof": is_not_roof,
            "shading_class_int": SHADING_LABEL_TO_INT.get(predicted_class, 1),
            "confidence": round(confidence, 4),
            "breakdown": {cls: round(float(p), 4) for cls, p in zip(self.shading_class_names, probs)},
            "low_confidence": confidence < 0.6,
        }


ml_models = MLModels()
