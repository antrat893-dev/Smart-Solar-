from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)

    # customer, vendor or admin
    role = db.Column(db.String(20), nullable=False, default="customer")

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat(),
        }


class Recommendation(db.Model):
    """Saved result of /api/recommend; bookings and reports point back to it."""

    __tablename__ = "recommendations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)  # anonymous quotes allowed

    # Inputs
    location_text = db.Column(db.String(255), nullable=True)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    monthly_consumption_kwh = db.Column(db.Float, nullable=False)
    roof_area_m2 = db.Column(db.Float, nullable=False)
    budget = db.Column(db.Float, nullable=False)
    shading_class = db.Column(db.Integer, nullable=True)  # 0/1/2
    photo_path = db.Column(db.String(255), nullable=True)
    shading_confidence = db.Column(db.Float, nullable=True)

    # Outputs
    recommended_capacity_kw = db.Column(db.Float, nullable=True)
    predicted_output_kwh = db.Column(db.Float, nullable=True)
    roi_years = db.Column(db.Float, nullable=True)
    panel_type = db.Column(db.String(50), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "location_text": self.location_text,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "monthly_consumption_kwh": self.monthly_consumption_kwh,
            "roof_area_m2": self.roof_area_m2,
            "budget": self.budget,
            "shading_class": self.shading_class,
            "shading_confidence": self.shading_confidence,
            "recommended_capacity_kw": self.recommended_capacity_kw,
            "predicted_output_kwh": self.predicted_output_kwh,
            "roi_years": self.roi_years,
            "panel_type": self.panel_type,
            "created_at": self.created_at.isoformat(),
        }


class VendorProfile(db.Model):
    """Vendor-only business details, one row per vendor user."""

    __tablename__ = "vendor_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)

    company_name = db.Column(db.String(150), nullable=True)
    service_area = db.Column(db.String(150), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    rating = db.Column(db.Float, nullable=True)  # 0-5

    user = db.relationship("User", foreign_keys=[user_id])

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "vendor_name": self.user.name if self.user else None,
            "company_name": self.company_name,
            "service_area": self.service_area,
            "phone": self.phone,
            "rating": self.rating,
        }


class PanelCatalog(db.Model):
    """Panel types the classifier can output, with their specs and pricing."""

    __tablename__ = "panel_catalog"

    id = db.Column(db.Integer, primary_key=True)
    panel_type = db.Column(db.String(50), unique=True, nullable=False)
    efficiency_area_needed_m2_per_kw = db.Column(db.Float, nullable=False)
    cost_per_kw = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "panel_type": self.panel_type,
            "efficiency_area_needed_m2_per_kw": self.efficiency_area_needed_m2_per_kw,
            "cost_per_kw": self.cost_per_kw,
            "description": self.description,
        }


class InstallationStatusLog(db.Model):
    """Full history of a booking's status changes (Booking.status holds only the current one)."""

    __tablename__ = "installation_status_log"

    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("bookings.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False)
    changed_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    changed_at = db.Column(db.DateTime, default=datetime.utcnow)
    note = db.Column(db.Text, nullable=True)

    booking = db.relationship("Booking", foreign_keys=[booking_id])
    changed_by = db.relationship("User", foreign_keys=[changed_by_user_id])

    def to_dict(self):
        return {
            "id": self.id,
            "booking_id": self.booking_id,
            "status": self.status,
            "changed_by": self.changed_by.name if self.changed_by else "System",
            "changed_at": self.changed_at.isoformat(),
            "note": self.note,
        }


class Booking(db.Model):
    """A customer's installation booking for a recommendation, optionally assigned to a vendor."""

    __tablename__ = "bookings"

    VALID_STATUSES = ["pending", "confirmed", "in_progress", "completed", "cancelled"]

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)  # assigned later
    recommendation_id = db.Column(db.Integer, db.ForeignKey("recommendations.id"), nullable=False)

    status = db.Column(db.String(20), nullable=False, default="pending")
    notes = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    customer = db.relationship("User", foreign_keys=[customer_id])
    vendor = db.relationship("User", foreign_keys=[vendor_id])
    recommendation = db.relationship("Recommendation")

    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "customer_name": self.customer.name if self.customer else None,
            "vendor_id": self.vendor_id,
            "vendor_name": self.vendor.name if self.vendor else None,
            "recommendation_id": self.recommendation_id,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class PasswordReset(db.Model):
    """One-time 6-digit OTP for forgot-password. Only a keyed hash is stored."""

    __tablename__ = "password_resets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    otp_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    used = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
