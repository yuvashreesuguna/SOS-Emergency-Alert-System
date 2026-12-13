from datetime import datetime, timedelta, timezone

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from extensions import db
from models import SOSAlert

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    return render_template("index.html")


@main_bp.get("/dashboard")
@login_required
def dashboard():
    utc_today = datetime.now(timezone.utc).date()
    activity_start = datetime.combine(
        utc_today - timedelta(days=6), datetime.min.time(), tzinfo=timezone.utc
    )
    activity = {
        (utc_today - timedelta(days=offset)).isoformat(): 0
        for offset in range(6, -1, -1)
    }
    activity_alerts = db.session.scalars(
        db.select(SOSAlert.alert_time).where(
            SOSAlert.user_id == current_user.id,
            SOSAlert.alert_time >= activity_start,
        )
    ).all()
    for alert_time in activity_alerts:
        activity[alert_time.date().isoformat()] += 1
    recent_alerts = db.session.scalars(
        db.select(SOSAlert)
        .where(SOSAlert.user_id == current_user.id)
        .order_by(SOSAlert.alert_time.desc())
        .limit(5)
    ).all()
    alert_count = db.session.scalar(
        db.select(db.func.count(SOSAlert.id)).where(SOSAlert.user_id == current_user.id)
    ) or 0
    last_alert = recent_alerts[0] if recent_alerts else None
    return render_template(
        "dashboard.html",
        recent_alerts=recent_alerts,
        alert_count=alert_count,
        last_alert=last_alert,
        activity_labels=list(activity.keys()),
        activity_values=list(activity.values()),
    )


@main_bp.get("/about")
def about():
    return render_template("index.html")


@main_bp.app_template_filter("localtime")
def localtime(value):
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime("%b %d, %Y · %I:%M %p")
