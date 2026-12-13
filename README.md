# SOS Emergency Alert System

A responsive full-stack Flask application that sends emergency SMS alerts to registered contacts with optional GPS location, date, and time. It includes secure login, contact management, alert history, and an administrator dashboard, using PostgreSQL, Flask-Login, Flask-WTF CSRF protection, Flask-Bcrypt, Twilio, and OpenStreetMap.

> **Important:** This application is not a replacement for local emergency services. SMS delivery depends on mobile coverage, valid Twilio configuration, account status, and recipient carrier filtering. It cannot guarantee that help will arrive. Test the service with consenting contacts before relying on it.

## Requirements

- Python 3.10 or later (Python 3.11 recommended)
- PostgreSQL 14 or later
- A Twilio account and an SMS-capable Twilio phone number for live SMS
- Modern browser; GPS access requires HTTPS in production (localhost is allowed for development)

## 1. Install Python

Install Python 3.11 from [python.org](https://www.python.org/downloads/) and enable the option to add Python to PATH. Confirm in a new terminal:

```powershell
py --version
```

## 2. Install PostgreSQL and create the database

Install PostgreSQL and ensure its service is running. In PowerShell, connect as a PostgreSQL administrator:

```powershell
psql -U postgres
```

At the `psql` prompt, create a dedicated account and database (choose your own strong password):

```sql
CREATE USER sos_user WITH PASSWORD 'choose-a-strong-password';
CREATE DATABASE sos_emergency OWNER sos_user;
\q
```

If `psql` is not on PATH, use the SQL Shell (psql) installed with PostgreSQL or add PostgreSQL's `bin` folder to PATH.

## 3. Create and activate a virtual environment

From the project directory:

```powershell
cd SOS_Emergency_System
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, allow local scripts for your user or use Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

## 4. Install packages

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Configure environment variables

Copy `.env.example` to `.env` if needed. Set a unique secret and the PostgreSQL URL. On Windows PowerShell:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Edit `.env` and set values like:

```dotenv
SECRET_KEY=paste-the-generated-random-value-here
DATABASE_URL=postgresql://sos_user:your-database-password@localhost:5432/sos_emergency
SESSION_COOKIE_SECURE=false
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_PHONE_NUMBER=
ADMIN_EMAIL=
```

Keep `.env` private. Use `SESSION_COOKIE_SECURE=true` behind HTTPS in production. Do not put Twilio credentials in HTML, JavaScript, or source control. The supplied `.env` is a development template: replace its secret and database password before use.

## 6. Configure Twilio SMS

1. Sign up or sign in at [Twilio](https://www.twilio.com/).
2. Obtain an SMS-capable Twilio number and find the Account SID and Auth Token in the Twilio Console.
3. Add those values to `.env` as `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_PHONE_NUMBER`.
4. For a Twilio trial account, verify the destination phone numbers in the console and follow any country-specific messaging registration requirements.
5. Restart Flask after changing `.env`.

Without Twilio credentials, alerts are still recorded but SMS logs show a failed delivery; the application does not report an SMS as sent.

## 7. Initialize the database

The ORM creates tables from the application models:

```powershell
flask --app app init-db
```

`schema.sql` is also provided if you prefer to create the same tables using `psql`:

```powershell
psql -U sos_user -d sos_emergency -f schema.sql
```

The schema command is optional when using `flask init-db`. After creating your account, set `ADMIN_EMAIL` to its email in `.env`, then run `flask --app app init-db` again to grant administrator access. Alternatively:

```powershell
flask --app app create-admin you@example.com
```

Registration is intentionally public-user-only; never make the first account an administrator by accepting a role from a registration form.

## 8. Run the application

```powershell
flask --app app run --debug
```

Open <http://127.0.0.1:5000>. To use a VS Code terminal, open the `SOS_Emergency_System` folder in VS Code and run the same commands in its integrated PowerShell terminal. Do not enable Flask debug mode on a public server.

## 9. Test the application and SMS

1. Register with your name, email, and phone number.
2. Add one or more consenting emergency contacts in international format, e.g. `+14155552671`. Each account supports up to 10 unique contact numbers.
3. Configure and verify Twilio credentials and recipient numbers before testing a real SMS.
4. From the home page or dashboard, activate SOS. The five-second countdown can be cancelled. Grant GPS permission when prompted, or explicitly choose **Send alert without GPS** if location is denied/unavailable.
5. Confirm the result in Alert History. Each contact's SMS result is recorded independently. A failed result is not presented as a delivered message.
6. To test without sending live SMS, leave Twilio settings empty; the alert will be recorded with a failed SMS status.
7. Test admin routes after promoting an account: open `/admin/`, review alert logs, resolve an alert, and enable/disable other accounts.
8. Run the included application tests with `python -m unittest discover -s tests -v`.

### Behavior and privacy notes

- Coordinates are only requested by the browser after the SOS countdown and are optional. If permission is denied, the user must choose to send without GPS.
- The server uses OpenStreetMap Nominatim reverse geocoding. If the lookup is unavailable, coordinates are retained and the address field explicitly reports that address lookup failed.
- A unique request ID prevents a repeated POST from sending duplicate messages for the same client-side SOS action.
- Twilio's initial API response is shown as queued/sent/failed as returned. A successful API acceptance is not a guarantee of carrier delivery; delivery can continue after the alert request completes.
- Alert and contact routes are scoped to the signed-in user. CSRF protection applies to forms and the JSON SOS endpoint.
- Browsers require a user gesture for audio playback; the alarm uses Web Audio and vibration where supported. Stopping the siren does not stop the alert submission.
- The administrator account can view system-wide user and alert data. Restrict its credentials and use HTTPS in deployment.

## Project layout

```text
SOS_Emergency_System/
├── app.py
├── config.py
├── extensions.py
├── forms.py
├── models.py
├── schema.sql
├── routes/
├── services/
├── templates/
└── static/
```
