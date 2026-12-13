import logging

logger = logging.getLogger(__name__)


def format_alert_message(user_name, address, latitude, longitude, alert_time):
    if latitude is not None and longitude is not None:
        map_link = f"https://maps.google.com/?q={latitude},{longitude}"
    else:
        map_link = "Location unavailable"
    local_time = alert_time.astimezone()
    return (
        "EMERGENCY SOS ALERT!\n\n"
        f"Name: {user_name}\n\n"
        "I need immediate help. Please contact me immediately.\n\n"
        f"Location: {address}\n\n"
        f"Google Maps:\n{map_link}\n\n"
        f"Date: {local_time.strftime('%Y-%m-%d')}\n"
        f"Time: {local_time.strftime('%H:%M:%S %Z')}\n\n"
        "This is an automated emergency alert."
    )


def send_sms(app, phone, message):
    sid = app.config.get("TWILIO_ACCOUNT_SID")
    token = app.config.get("TWILIO_AUTH_TOKEN")
    sender = app.config.get("TWILIO_PHONE_NUMBER")
    if not all((sid, token, sender)):
        logger.error(
            "Twilio is not configured; emergency SMS was not sent to %s",
            _mask_phone(phone),
        )
        return {"status": "failed", "sid": None}

    try:
        from twilio.rest import Client

        result = Client(sid, token).messages.create(body=message, from_=sender, to=phone)
        status = getattr(result, "status", None) or "queued"
        return {"status": status, "sid": result.sid}
    except Exception:
        logger.exception("Twilio failed to send an emergency alert to %s", _mask_phone(phone))
        return {"status": "failed", "sid": None}


def _mask_phone(phone):
    return f"***{phone[-4:]}" if len(phone) > 4 else "***"
