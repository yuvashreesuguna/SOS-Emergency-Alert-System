import unittest
from unittest.mock import patch

from app import create_app
from extensions import db
from models import EmergencyContact, SMSLog, SOSAlert, User


class EmergencySystemTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                "WTF_CSRF_ENABLED": False,
                "TWILIO_ACCOUNT_SID": "",
                "TWILIO_AUTH_TOKEN": "",
                "TWILIO_PHONE_NUMBER": "",
            }
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()
        self._register_and_login()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def _register_and_login(self, email="owner@example.com", name="Safety Owner"):
        response = self.client.post(
            "/register",
            data={
                "full_name": name,
                "email": email,
                "phone": "+14155552671",
                "password": "StrongPass!123",
                "confirm_password": "StrongPass!123",
            },
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        response = self.client.post(
            "/login",
            data={"email": email, "password": "StrongPass!123"},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)

    def _add_contact(self, name, phone):
        return self.client.post(
            "/contacts/",
            data={
                "contact_name": name,
                "relationship": "Friend",
                "phone": phone,
                "email": "",
                "priority": "1",
            },
            follow_redirects=True,
        )

    def test_registration_login_and_contact_crud(self):
        self.assertEqual(self._add_contact("Trusted Contact", "+14155552672").status_code, 200)
        contact = db.session.scalar(
            db.select(EmergencyContact).where(EmergencyContact.contact_name == "Trusted Contact")
        )
        self.assertIsNotNone(contact)
        self.assertIn(b"Trusted Contact", self.client.get("/contacts/").data)

        updated = self.client.post(
            f"/contacts/{contact.id}/edit",
            data={
                "contact_name": "Updated Contact",
                "relationship": "Family",
                "phone": "+14155552672",
                "email": "",
                "priority": "2",
            },
            follow_redirects=True,
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(db.session.get(EmergencyContact, contact.id).contact_name, "Updated Contact")

        deleted = self.client.post(
            f"/contacts/{contact.id}/delete", follow_redirects=True
        )
        self.assertEqual(deleted.status_code, 200)
        self.assertIsNone(db.session.get(EmergencyContact, contact.id))

    def test_contact_duplicate_and_maximum_are_enforced(self):
        self.assertEqual(self._add_contact("Contact 1", "+14155552672").status_code, 200)
        duplicate = self._add_contact("Duplicate", "+14155552672")
        self.assertEqual(duplicate.status_code, 400)
        for index in range(2, 11):
            response = self._add_contact(
                f"Contact {index}", f"+1415555{2600 + index:04d}"
            )
            self.assertEqual(response.status_code, 200)
        response = self._add_contact("Contact 11", "+14155552700")
        self.assertIn(b"reached the 10-contact limit", response.data)
        self.assertEqual(
            db.session.scalar(
                db.select(db.func.count(EmergencyContact.id)).where(
                    EmergencyContact.user_id == 1
                )
            ),
            10,
        )

    def test_sos_saves_location_sms_result_and_rejects_replay(self):
        self._add_contact("Trusted Contact", "+14155552672")
        request_id = "123e4567-e89b-12d3-a456-426614174000"
        with patch("routes.alerts.reverse_geocode", return_value="Test Street") as geocode:
            with patch(
                "routes.alerts.send_sms",
                return_value={"status": "queued", "sid": "SM-test"},
            ) as send_sms:
                payload = {
                    "request_id": request_id,
                    "latitude": 37.7749,
                    "longitude": -122.4194,
                }
                response = self.client.post("/alerts/send", json=payload)
                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.get_json()["status"], "sent")
                self.assertEqual(response.get_json()["sent_count"], 1)
                self.assertEqual(
                    self.client.post("/alerts/send", json=payload).status_code, 409
                )

        geocode.assert_called_once_with(37.7749, -122.4194)
        send_sms.assert_called_once()
        alert = db.session.scalar(db.select(SOSAlert))
        sms_log = db.session.scalar(db.select(SMSLog))
        self.assertEqual(alert.location_address, "Test Street")
        self.assertEqual(alert.latitude, 37.7749)
        self.assertEqual(sms_log.delivery_status, "queued")
        self.assertIn("maps.google.com/?q=37.7749,-122.4194", sms_log.message)

    def test_sos_without_gps_records_explicit_location_unavailable(self):
        payload = {
            "request_id": "223e4567-e89b-12d3-a456-426614174000",
            "latitude": None,
            "longitude": None,
            "location_unavailable_reason": "permission_denied",
        }
        response = self.client.post("/alerts/send", json=payload)
        self.assertEqual(response.status_code, 201)
        alert = db.session.scalar(db.select(SOSAlert))
        self.assertIsNone(alert.latitude)
        self.assertIn("permission denied", alert.location_address)
        self.assertEqual(alert.status, "no_contacts")

    def test_admin_routes_require_admin_role(self):
        self.assertEqual(self.client.get("/admin/").status_code, 403)
        user = db.session.scalar(db.select(User).where(User.email == "owner@example.com"))
        user.role = "admin"
        db.session.commit()
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_contacts_are_private_and_disabled_sessions_are_revoked(self):
        self._add_contact("Owner Contact", "+14155552672")
        contact = db.session.scalar(db.select(EmergencyContact))
        self.client.post("/logout")
        self._register_and_login("other@example.com", "Other User")
        self.assertEqual(self.client.get(f"/contacts/{contact.id}/edit").status_code, 404)

        user = db.session.scalar(db.select(User).where(User.email == "other@example.com"))
        user.is_active = False
        db.session.commit()
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_csrf_protects_post_routes(self):
        csrf_app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "csrf-test-secret",
                "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            }
        )
        response = csrf_app.test_client().post("/logout")
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
