from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.models.models import Booking, Recommendation, User, InstallationStatusLog
from app.routes.auth_routes import role_required

booking_bp = Blueprint("booking", __name__, url_prefix="/api/bookings")


def _log_status(booking_id, status, changed_by_user_id, note=None):
    db.session.add(InstallationStatusLog(
        booking_id=booking_id, status=status,
        changed_by_user_id=changed_by_user_id, note=note,
    ))


def _current_user():
    return User.query.get(int(get_jwt_identity()))


def _can_view(user, booking):
    return user.role == "admin" or booking.customer_id == user.id or booking.vendor_id == user.id


@booking_bp.route("", methods=["POST"])
@jwt_required()
def create_booking():
    user = _current_user()
    if user.role != "customer":
        return jsonify({"error": "Only customers can create bookings"}), 403

    data = request.get_json(silent=True) or {}
    recommendation_id = data.get("recommendation_id")
    notes = data.get("notes")

    if not recommendation_id:
        return jsonify({"error": "recommendation_id is required"}), 400
    if not Recommendation.query.get(recommendation_id):
        return jsonify({"error": "Recommendation not found"}), 404

    booking = Booking(
        customer_id=user.id,
        recommendation_id=recommendation_id,
        status="pending",
        notes=notes,
    )
    db.session.add(booking)
    db.session.flush()  # need booking.id for the log entry
    _log_status(booking.id, "pending", user.id, note="Booking created")
    db.session.commit()

    return jsonify(booking.to_dict()), 201


@booking_bp.route("", methods=["GET"])
@jwt_required()
def list_bookings():
    user = _current_user()

    # admin sees all, vendor sees assigned, customer sees own
    if user.role == "admin":
        query = Booking.query
    elif user.role == "vendor":
        query = Booking.query.filter_by(vendor_id=user.id)
    else:
        query = Booking.query.filter_by(customer_id=user.id)

    bookings = query.order_by(Booking.created_at.desc()).all()
    return jsonify({"bookings": [b.to_dict() for b in bookings]}), 200


@booking_bp.route("/<int:booking_id>", methods=["GET"])
@jwt_required()
def get_booking(booking_id):
    user = _current_user()
    booking = Booking.query.get_or_404(booking_id)

    if not _can_view(user, booking):
        return jsonify({"error": "Not authorized to view this booking"}), 403

    return jsonify(booking.to_dict()), 200


@booking_bp.route("/<int:booking_id>/assign", methods=["PUT"])
@role_required("admin")
def assign_vendor(booking_id):
    data = request.get_json(silent=True) or {}
    vendor_id = data.get("vendor_id")

    if not vendor_id:
        return jsonify({"error": "vendor_id is required"}), 400

    vendor = User.query.get(vendor_id)
    if not vendor or vendor.role != "vendor":
        return jsonify({"error": "vendor_id must refer to a valid vendor user"}), 400

    booking = Booking.query.get_or_404(booking_id)
    booking.vendor_id = vendor_id
    if booking.status == "pending":
        booking.status = "confirmed"
    admin = _current_user()
    _log_status(booking.id, booking.status, admin.id, note=f"Assigned to vendor {vendor.name}")
    db.session.commit()

    return jsonify(booking.to_dict()), 200


@booking_bp.route("/<int:booking_id>/status", methods=["PUT"])
@jwt_required()
def update_status(booking_id):
    user = _current_user()
    booking = Booking.query.get_or_404(booking_id)

    if not (user.role == "admin" or booking.vendor_id == user.id):
        return jsonify({"error": "Only the assigned vendor or an admin can update status"}), 403

    data = request.get_json(silent=True) or {}
    new_status = data.get("status")

    if new_status not in Booking.VALID_STATUSES:
        return jsonify({"error": f"status must be one of {Booking.VALID_STATUSES}"}), 400

    booking.status = new_status
    _log_status(booking.id, new_status, user.id, note=data.get("note"))
    db.session.commit()

    return jsonify(booking.to_dict()), 200


@booking_bp.route("/<int:booking_id>/history", methods=["GET"])
@jwt_required()
def status_history(booking_id):
    user = _current_user()
    booking = Booking.query.get_or_404(booking_id)

    if not _can_view(user, booking):
        return jsonify({"error": "Not authorized to view this booking's history"}), 403

    logs = (
        InstallationStatusLog.query.filter_by(booking_id=booking_id)
        .order_by(InstallationStatusLog.changed_at.asc())
        .all()
    )
    return jsonify({"booking_id": booking_id, "history": [l.to_dict() for l in logs]}), 200


@booking_bp.route("/<int:booking_id>", methods=["DELETE"])
@jwt_required()
def cancel_booking(booking_id):
    user = _current_user()
    booking = Booking.query.get_or_404(booking_id)

    if not (user.role == "admin" or booking.customer_id == user.id):
        return jsonify({"error": "Not authorized to cancel this booking"}), 403

    if user.role == "admin":
        db.session.delete(booking)
    else:
        booking.status = "cancelled"  # customers soft-cancel, admin hard-deletes
    db.session.commit()

    return jsonify({"message": "Booking cancelled"}), 200
