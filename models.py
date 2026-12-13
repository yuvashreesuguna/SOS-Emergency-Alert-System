from datetime import datetime, timezone

from flask_login import UserMixin

from extensions import db, login_manager


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(24), nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="user")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    contacts = db.relationship(
        "EmergencyContact", back_populates="user", cascade="all, delete-orphan"
    )
    alerts = db.relationship("SOSAlert", back_populates="user", cascade="all, delete-orphan")


class EmergencyContact(db.Model):
    __tablename__ = "emergency_contacts"
    __table_args__ = (
        db.UniqueConstraint("user_id", "phone", name="uq_contact_user_phone"),
        db.CheckConstraint("priority BETWEEN 1 AND 10", name="ck_contact_priority"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    contact_name = db.Column(db.String(120), nullable=False)
    relationship = db.Column(db.String(80), nullable=False)
    phone = db.Column(db.String(24), nullable=False)
    email = db.Column(db.String(254), nullable=True)
    priority = db.Column(db.Integer, nullable=False, default=1)

    user = db.relationship("User", back_populates="contacts")


class SOSAlert(db.Model):
    __tablename__ = "sos_alerts"
    __table_args__ = (
        db.CheckConstraint(
            "(latitude IS NULL AND longitude IS NULL) OR "
            "(latitude BETWEEN -90 AND 90 AND longitude BETWEEN -180 AND 180)",
            name="ck_alert_coordinates_pair",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)
    location_address = db.Column(db.String(500), nullable=False)
    alert_time = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    status = db.Column(db.String(24), nullable=False, default="sending")
    request_id = db.Column(db.String(64), unique=True, nullable=True)

    user = db.relationship("User", back_populates="alerts")
    sms_logs = db.relationship("SMSLog", back_populates="alert", cascade="all, delete-orphan")


class SMSLog(db.Model):
    __tablename__ = "sms_logs"

    id = db.Column(db.Integer, primary_key=True)
    alert_id = db.Column(
        db.Integer, db.ForeignKey("sos_alerts.id", ondelete="CASCADE"), nullable=False
    )
    contact_id = db.Column(
        db.Integer, db.ForeignKey("emergency_contacts.id", ondelete="SET NULL"), nullable=True
    )
    phone = db.Column(db.String(24), nullable=False)
    message = db.Column(db.Text, nullable=False)
    delivery_status = db.Column(db.String(24), nullable=False)
    twilio_message_sid = db.Column(db.String(64), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    alert = db.relationship("SOSAlert", back_populates="sms_logs")
    contact = db.relationship("EmergencyContact")


@login_manager.user_loader
def load_user(user_id):
    try:
        user = db.session.get(User, int(user_id))
        return user if user and user.is_active else None
    except (TypeError, ValueError):
        return None
