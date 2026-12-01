import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity, get_jwt
from app.extensions import db
from app.models.models import User, PasswordReset
from app.mailer import send_otp_email

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")

VALID_ROLES = {"customer", "vendor", "admin"}

OTP_EXPIRY_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_THROTTLE_SECONDS = 60
MIN_PASSWORD_LENGTH = 8
FORGOT_RESPONSE = {"message": "If an account with this email exists, a 6-digit code has been sent."}


def _hash_otp(user_id, otp):
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, f"{user_id}:{otp}".encode(), hashlib.sha256).hexdigest()


@auth_bp.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    role = data.get("role", "customer")

    if not name or not email or not password:
        return jsonify({"error": "name, email, and password are required"}), 400
    if role not in VALID_ROLES:
        return jsonify({"error": f"role must be one of {sorted(VALID_ROLES)}"}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "An account with this email already exists"}), 409

    user = User(name=name, email=email, role=role)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify({"user": user.to_dict(), "access_token": token}), 201


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password or ""):
        return jsonify({"error": "Invalid email or password"}), 401

    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    return jsonify({"user": user.to_dict(), "access_token": token}), 200


@auth_bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    # same response whether or not the email exists, so accounts can't be probed
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()

    user = User.query.filter(db.func.lower(User.email) == email.lower()).first() if email else None
    if user:
        now = datetime.utcnow()
        latest = (PasswordReset.query.filter_by(user_id=user.id)
                  .order_by(PasswordReset.created_at.desc()).first())
        throttled = latest and (now - latest.created_at).total_seconds() < OTP_THROTTLE_SECONDS
        if not throttled:
            # only the newest code stays valid
            PasswordReset.query.filter_by(user_id=user.id, used=False).update({"used": True})
            otp = f"{secrets.randbelow(1_000_000):06d}"
            db.session.add(PasswordReset(
                user_id=user.id,
                otp_hash=_hash_otp(user.id, otp),
                expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
            ))
            db.session.commit()
            try:
                send_otp_email(user.email, user.name, otp, OTP_EXPIRY_MINUTES)
            except Exception as e:  # delivery problems are logged, never shown to the caller
                current_app.logger.error(f"OTP email failed: {e}")
    return jsonify(FORGOT_RESPONSE), 200


@auth_bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    otp = str(data.get("otp") or "").strip()
    new_password = data.get("new_password") or ""

    if len(new_password) < MIN_PASSWORD_LENGTH:
        return jsonify({"error": f"New password must be at least {MIN_PASSWORD_LENGTH} characters."}), 400

    invalid = jsonify({"error": "Invalid or expired code."}), 400
    user = User.query.filter(db.func.lower(User.email) == email.lower()).first() if email else None
    if not user:
        return invalid

    reset = (PasswordReset.query.filter_by(user_id=user.id, used=False)
             .order_by(PasswordReset.created_at.desc()).first())
    if not reset or reset.expires_at < datetime.utcnow() or reset.attempts >= OTP_MAX_ATTEMPTS:
        return invalid

    if not hmac.compare_digest(reset.otp_hash, _hash_otp(user.id, otp)):
        reset.attempts += 1
        db.session.commit()
        return invalid

    user.set_password(new_password)
    reset.used = True
    db.session.commit()
    return jsonify({"message": "Password updated. You can now log in."}), 200


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    user = User.query.get(int(get_jwt_identity()))
    if not user:
        return jsonify({"error": "User not found"}), 404
    return jsonify({"user": user.to_dict()}), 200


def role_required(*roles):
    """Restrict a route to given roles, e.g. @role_required('admin')."""
    def wrapper(fn):
        from functools import wraps

        @wraps(fn)
        @jwt_required()
        def decorated(*args, **kwargs):
            if get_jwt().get("role") not in roles:
                return jsonify({"error": "Insufficient permissions"}), 403
            return fn(*args, **kwargs)

        return decorated
    return wrapper
