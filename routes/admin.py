from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required

from extensions import db
from models import EmergencyContact, SOSAlert, User

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _require_admin():
    if current_user.role != "admin":
        abort(403)


@admin_bp.get("/")
@login_required
def dashboard():
    _require_admin()
    users = db.session.scalars(db.select(User).order_by(User.created_at.desc())).all()
    alerts = db.session.scalars(db.select(SOSAlert).order_by(SOSAlert.alert_time.desc()).limit(25)).all()
    metrics = {
        "users": db.session.scalar(db.select(db.func.count(User.id))) or 0,
        "alerts": db.session.scalar(db.select(db.func.count(SOSAlert.id))) or 0,
        "active": db.session.scalar(
            db.select(db.func.count(SOSAlert.id)).where(
                SOSAlert.status.in_(("sending", "sent", "partial"))
            )
        ) or 0,
        "contacts": db.session.scalar(db.select(db.func.count(EmergencyContact.id))) or 0,
    }
    return render_template(
        "admin_dashboard.html", users=users, alerts=alerts, metrics=metrics
    )


@admin_bp.post("/users/<int:user_id>/toggle")
@login_required
def toggle_user(user_id):
    _require_admin()
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot deactivate your own administrator account.", "warning")
    else:
        user.is_active = not user.is_active
        db.session.commit()
        flash(
            f"Account for {user.full_name} {'enabled' if user.is_active else 'disabled'}.",
            "success",
        )
    return redirect(url_for("admin.dashboard"))


@admin_bp.post("/alerts/<int:alert_id>/resolve")
@login_required
def resolve_alert(alert_id):
    _require_admin()
    alert = db.session.get(SOSAlert, alert_id)
    if alert is None:
        abort(404)
    alert.status = "resolved"
    db.session.commit()
    flash(f"Alert #{alert.id} marked resolved.", "success")
    return redirect(url_for("admin.dashboard"))
