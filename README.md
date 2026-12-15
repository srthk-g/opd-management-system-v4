# Silver Lotus Hospital — OPD & Hospital Management System

An extended Flask and SQLite hospital-management prototype for Silver Lotus Hospital. It brings patient registration, OPD appointments, doctor workflows, IPD bed management, queue tracking, billing, prescriptions, tests and inventory into one application.

## Features
- Patient registration and patient dashboard
- Doctor and administrator dashboards
- OPD appointment booking and queue management
- IPD admissions, bed allocation and discharge workflows
- Inventory management
- Bills, payments and treatment records
- Prescriptions and diagnostic test records
- Appointment reminder email configuration

## Technology Stack
- Python and Flask
- SQLite
- HTML, CSS, JavaScript and Jinja templates
- Werkzeug password hashing
- Flask-Mail for configured email reminders

## Demo Login

The `init_db.py` script seeds the following local demonstration accounts.

**Administrator accounts**

| Username | Password |
|---|---|
| admin | `Admin@123` |
| superadmin | `Admin@123` |

**Doctor accounts**

| Doctor ID | Doctor | Password |
|---|---|---|
| DOC001 | Dr. Anjali Sharma | `Doctor@123` |
| DOC002 | Dr. Ramesh Patel | `Doctor@123` |
| DOC003 | Dr. Priya Rao | `Doctor@123` |
| DOC004 | Dr. Imran Khan | `Doctor@123` |
| DOC005 | Dr. Sunita Mehta | `Doctor@123` |

**Patient accounts**

- Login ID: a seeded patient's phone number from the sample database.
- Password: `Patient@123`.
- The sample patient phone numbers are stored in `init_db.py`; use only the fictional/test records created in a fresh local database.

**Inventory manager accounts**

| Manager ID | Password |
|---|---|
| admin | `Admin@123` |
| inventory1 | `Admin@123` |

**Demo-only warning:** All credentials above are public sample credentials intended only for a local demonstration. Do not use them on a public deployment or with real patient data. Change/remove them before deployment. The `init_db.py` script deletes and recreates `hospital.db`; running it erases existing records. The alternative `hospital_setup.sql` script drops and recreates tables. Back up the database first and never run either reset script against data you need to preserve.

## Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python init_db.py
python app.py
```

Open `http://127.0.0.1:5000`.

## Environment Variables
- `SECRET_KEY`: Strong random Flask session secret; required in production.
- `MAIL_USERNAME`: SMTP account used for appointment reminders.
- `MAIL_PASSWORD`: SMTP app password or provider credential.

Keep all values private and configure them in the hosting environment, not in source code.

## Security Notes
This is an educational prototype, not a certified clinical system. Do not store real patient data or deploy publicly with the seeded credentials. A professional security, privacy and regulatory review is required before real-world use.
