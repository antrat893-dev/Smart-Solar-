"""
/api/recommend: inputs -> feasibility -> shade factor -> geocode -> NASA irradiance
  -> ML panel pick -> planner -> JSON.
/api/upload-roof-photo: photo + slot (morning/midday/afternoon) -> photo check
  -> shading CNN -> shade class for that slot.

shade_factor = 0.30*morning + 0.45*midday + 0.25*afternoon
Confidence: 1 photo = low, 2 = medium, 3 = high.
"""

import os
import uuid
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from app.extensions import db
from app.models.models import Recommendation
from app.ml.model_loader import ml_models
from app.ml.external_apis import geocode_location, get_irradiance
from app.ml.subsidy import compute_realistic_financials
from app.ml.planner import (
    plan_system, check_feasibility, compute_shade_factor, factor_to_class,
    confidence_level, SLOT_WEIGHTS, CLASS_FACTOR,
)
from app.ml.photo_check import validate_photo

recommend_bp = Blueprint("recommend", __name__, url_prefix="/api")

MORE_PHOTOS_MSG = "Add photos for more time slots to improve accuracy."


def _optional_user_id():
    try:
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
        return int(identity) if identity else None
    except Exception:
        return None


def _positive_number(value, name):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None, f"{name} must be a number."
    if number <= 0:
        return None, f"{name} must be greater than zero."
    return number, None


def _parse_slot_classes(data):
    """Returns (slot_classes, photo_slots, error).
    New format: shading_slots {slot: 0/1/2/null} + photo_slots [slot, ...].
    Old format: one shading_class applied to every slot, or nothing."""
    slots_in = data.get("shading_slots")
    if slots_in is not None:
        if not isinstance(slots_in, dict):
            return None, None, "shading_slots must be an object."
        slot_classes = {}
        for s in SLOT_WEIGHTS:
            v = slots_in.get(s)
            if v is None or v == "":
                slot_classes[s] = None
                continue
            try:
                v = int(v)
            except (TypeError, ValueError):
                return None, None, f"Shading for {s} must be 0, 1 or 2."
            if v not in CLASS_FACTOR:
                return None, None, f"Shading for {s} must be 0, 1 or 2."
            slot_classes[s] = v
        photo_in = data.get("photo_slots") or []
        photo_slots = {s for s in photo_in if s in SLOT_WEIGHTS and slot_classes.get(s) is not None}
        if not photo_slots:
            return None, None, "Upload at least one roof photo (any time slot)."
        return slot_classes, photo_slots, None

    sc = data.get("shading_class")
    if sc is None:
        return {s: None for s in SLOT_WEIGHTS}, set(), None
    try:
        sc = int(sc)
    except (TypeError, ValueError):
        return None, None, "shading_class must be 0, 1 or 2."
    if sc not in CLASS_FACTOR:
        return None, None, "shading_class must be 0, 1 or 2."
    return {s: sc for s in SLOT_WEIGHTS}, set(), None


@recommend_bp.route("/recommend", methods=["POST"])
def recommend():
    data = request.get_json(silent=True) or {}

    monthly_consumption = data.get("monthly_consumption_kwh")
    roof_area = data.get("roof_area_m2")
    budget = data.get("budget")
    location_text = data.get("location")
    lat = data.get("latitude")
    lon = data.get("longitude")

    missing = [k for k, v in {
        "monthly_consumption_kwh": monthly_consumption,
        "roof_area_m2": roof_area,
        "budget": budget,
    }.items() if v is None]
    if missing:
        return jsonify({"error": f"Missing required fields: {missing}"}), 400

    monthly_consumption, err = _positive_number(monthly_consumption, "Monthly consumption")
    if err:
        return jsonify({"error": err}), 400
    roof_area, err = _positive_number(roof_area, "Usable roof area")
    if err:
        return jsonify({"error": err}), 400
    budget, err = _positive_number(budget, "Budget")
    if err:
        return jsonify({"error": err}), 400

    problem = check_feasibility(budget, roof_area)
    if problem:
        return jsonify({"error": problem["message"], "reason": problem["reason"]}), 400

    slot_classes, photo_slots, err = _parse_slot_classes(data)
    if err:
        return jsonify({"error": err}), 400
    shading_assumed = all(v is None for v in slot_classes.values())
    shade_factor = compute_shade_factor(slot_classes)
    shading_class = factor_to_class(shade_factor)  # 0/1/2 for the ML regressor and DB
    photo_count = len(photo_slots)
    confidence = confidence_level(photo_count)

    if lat is None or lon is None:
        if not location_text:
            return jsonify({"error": "Provide either 'location' (text) or 'latitude'+'longitude'"}), 400
        try:
            coords = geocode_location(location_text)
        except Exception as e:
            return jsonify({"error": f"Geocoding failed: {e}"}), 502
        if coords is None:
            return jsonify({"error": f"Could not find location: {location_text}"}), 404
        lat, lon = coords

    try:
        irradiance = get_irradiance(lat, lon)
    except Exception as e:
        return jsonify({"error": f"Irradiance lookup failed: {e}"}), 502

    try:
        ml_estimate = ml_models.predict_recommendation(
            irradiance=irradiance,
            monthly_consumption=monthly_consumption,
            roof_area=roof_area,
            budget=budget,
            shading_class=shading_class,
        )
    except Exception as e:
        return jsonify({"error": f"Prediction failed: {e}"}), 500

    plan = plan_system(
        budget=budget,
        roof_area=roof_area,
        monthly_kwh=monthly_consumption,
        irradiance=irradiance,
        shade_factor=shade_factor,
        ml_panel=ml_estimate["panel_type"],
    )
    if not plan["feasible"]:
        return jsonify({"error": plan["message"], "reason": plan["reason"]}), 400

    subsidy_info = compute_realistic_financials(
        capacity_kw=plan["capacity_kw"],
        panel_type=plan["panel_type"],
        predicted_output_kwh=plan["output_kwh"],
    )
    payback_years = subsidy_info["payback_years_after_subsidy"]

    rec = Recommendation(
        user_id=_optional_user_id(),
        location_text=location_text,
        latitude=lat,
        longitude=lon,
        monthly_consumption_kwh=monthly_consumption,
        roof_area_m2=roof_area,
        budget=budget,
        shading_class=shading_class,
        recommended_capacity_kw=plan["capacity_kw"],
        predicted_output_kwh=plan["output_kwh"],
        roi_years=payback_years,
        panel_type=plan["panel_type"],
    )
    db.session.add(rec)
    db.session.commit()

    return jsonify({
        "recommendation_id": rec.id,
        "irradiance_kwh_m2_day": round(irradiance, 2),
        "latitude": lat,
        "longitude": lon,
        "shading_class": shading_class,
        "shading_assumed": shading_assumed,
        "shade_factor": shade_factor,
        "shading_slots": slot_classes,
        "photo_slots": sorted(photo_slots),
        "photo_count": photo_count,
        "shading_confidence_level": confidence,
        "shading_warning": MORE_PHOTOS_MSG if photo_count < 3 else None,
        "panel_type": plan["panel_type"],
        "panel_source": plan["panel_source"],
        "recommended_capacity_kw": plan["capacity_kw"],
        "predicted_output_kwh": plan["output_kwh"],
        "roi_years": payback_years,
        "need_kw": plan["need_kw"],
        "coverage_pct": plan["coverage_pct"],
        "limited_by": plan["limited_by"],
        "limited_by_label": plan["limited_by_label"],
        "limited_by_text": plan["limited_by_text"],
        "ml_estimate": ml_estimate,
        "subsidy": subsidy_info,
    }), 200


def _allowed_file(filename):
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


@recommend_bp.route("/upload-roof-photo", methods=["POST"])
def upload_roof_photo():
    if "photo" not in request.files:
        return jsonify({"error": "No 'photo' file part in request"}), 400

    slot = request.form.get("slot", "midday")
    if slot not in SLOT_WEIGHTS:
        return jsonify({"error": "slot must be morning, midday or afternoon."}), 400

    file = request.files["photo"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400
    if not _allowed_file(file.filename):
        return jsonify({"error": f"File type not allowed. Use: {current_app.config['ALLOWED_EXTENSIONS']}"}), 400

    raw = file.read()
    ok, reason = validate_photo(raw)
    if not ok:
        return jsonify({"error": reason, "reason": "invalid_photo"}), 422
    file.seek(0)

    ext = file.filename.rsplit(".", 1)[-1].lower()
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    save_path = os.path.join(current_app.config["UPLOAD_FOLDER"], safe_name)
    file.save(save_path)

    try:
        result = ml_models.predict_shading(save_path)
    except Exception as e:
        return jsonify({"error": f"Shading prediction failed: {e}"}), 500

    if result.get("not_a_roof"):
        try:
            os.remove(save_path)
        except OSError:
            pass
        return jsonify({
            "error": "This does not look like a roof photo. Please upload a clear photo of your rooftop.",
            "reason": "not_a_roof",
        }), 422

    recommendation_id = request.form.get("recommendation_id")
    if recommendation_id:
        rec = Recommendation.query.get(int(recommendation_id))
        if rec:
            rec.photo_path = safe_name
            rec.shading_class = result["shading_class_int"]
            rec.shading_confidence = result["confidence"]
            db.session.commit()

    return jsonify({
        "photo_path": safe_name,
        "slot": slot,
        "shade_factor": CLASS_FACTOR[result["shading_class_int"]],
        **result,
    }), 200
