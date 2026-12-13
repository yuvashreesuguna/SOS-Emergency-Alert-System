import re
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from extensions import db
from models import EmergencyContact, SOSAlert, SMSLog
from services.location_service import reverse_geocode
from services.sms_service import format_alert_message, send_sms

alerts_bp = Blueprint("alerts", __name__, url_prefix="/alerts")


@alerts_bp.get("/")
@login_required
def history():
    alerts = db.session.scalars(
        db.select(SOSAlert)
        .where(SOSAlert.user_id == current_user.id)
        .order_by(SOSAlert.alert_time.desc())
    ).all()
    return render_template("alert_history.html", alerts=alerts)


@alerts_bp.post("/send")
@login_required
def send_alert():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid alert request."), 400

    request_id = payload.get("request_id")
    if not isinstance(request_id, str) or not re.fullmatch(r"[a-f0-9-]{36}", request_id):
        return jsonify(error="The alert request identifier is invalid."), 400

    existing = db.session.scalar(db.select(SOSAlert).where(SOSAlert.request_id == request_id))
    if existing:
        if existing.user_id != current_user.id:
            return jsonify(error="This alert request has already been used."), 409
        return jsonify(error="This alert has already been submitted.", alert_id=existing.id), 409

    latitude = payload.get("latitude")
    longitude = payload.get("longitude")
    if (latitude is None) != (longitude is None):
        return jsonify(error="Both coordinates must be supplied together."), 400
    if latitude is not None:
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in (latitude, longitude)):
            return jsonify(error="The GPS coordinates are invalid."), 400
        try:
            latitude, longitude = float(latitude), float(longitude)
        except (TypeError, ValueError):
            return jsonify(error="The GPS coordinates are invalid."), 400
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            return jsonify(error="The GPS coordinates are outside valid ranges."), 400
        address = reverse_geocode(latitude, longitude)
    else:
        reason = payload.get("location_unavailable_reason")
        allowed_reasons = {"permission_denied", "unavailable", "timeout", "unsupported"}
        address = (
            f"Location unavailable ({reason.replace('_', ' ')})"
            if isinstance(reason, str) and reason in allowed_reasons
            else "Location unavailable"
        )

    alert = SOSAlert(
        user_id=current_user.id,
        latitude=latitude,
        longitude=longitude,
        location_address=address,
        status="sending",
        request_id=request_id,
    )
    db.session.add(alert)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify(error="This alert has already been submitted."), 409

    contacts = db.session.scalars(
        db.select(EmergencyContact)
        .where(EmergencyContact.user_id == current_user.id)
        .order_by(EmergencyContact.priority, EmergencyContact.id)
    ).all()
    results = []
    accepted_statuses = {"accepted", "queued", "sending", "sent", "delivered"}
    now = datetime.now(timezone.utc)
    message = format_alert_message(
        current_user.full_name, address, latitude, longitude, now
    )

    for contact in contacts:
        result = send_sms(current_app, contact.phone, message)
        log = SMSLog(
            alert_id=alert.id,
            contact_id=contact.id,
            phone=contact.phone,
            message=message,
            delivery_status=result["status"],
            twilio_message_sid=result.get("sid"),
        )
        db.session.add(log)
        results.append(
            {"contact": contact.contact_name, "phone": contact.phone, "status": result["status"]}
        )

    if not contacts:
        alert.status = "no_contacts"
    elif all(result["status"] in accepted_statuses for result in results):
        alert.status = "sent"
    elif any(result["status"] in accepted_statuses for result in results):
        alert.status = "partial"
    else:
        alert.status = "failed"
    db.session.commit()

    return jsonify(
        alert_id=alert.id,
        status=alert.status,
        location=address,
        sms_results=results,
        sent_count=sum(result["status"] in accepted_statuses for result in results),
        total_count=len(results),
    ), 201
