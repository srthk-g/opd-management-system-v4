from flask import Flask, render_template, request, redirect, session, url_for, flash, jsonify
import sqlite3
import hashlib
import os
from flask_mail import Mail, Message
import qrcode
from io import BytesIO
import base64
from datetime import datetime, timedelta

app = Flask(__name__)
_secret_key = os.environ.get("SECRET_KEY")
if not _secret_key and os.environ.get("FLASK_ENV") == "production":
    raise RuntimeError("SECRET_KEY must be configured in production.")
app.secret_key = _secret_key or os.urandom(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

# Mail config
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.environ.get('MAIL_USERNAME', 'your-email@gmail.com')
app.config['MAIL_PASSWORD'] = os.environ.get('MAIL_PASSWORD', 'your-password')
mail = Mail(app)

# Always resolve DB relative to current working directory (where gunicorn is launched)
DB_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), "hospital.db")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

from werkzeug.security import generate_password_hash, check_password_hash

def hash_password(password):
    return generate_password_hash(password, method="scrypt")

def verify_password(stored_hash, password):
    if not stored_hash:
        return False
    if stored_hash.startswith(("scrypt:", "pbkdf2:")):
        return check_password_hash(stored_hash, password)
    # Legacy SHA-256 hashes are accepted once, then upgraded after successful login.
    legacy = hashlib.sha256(password.encode()).hexdigest()
    return hashlib.compare_digest(stored_hash, legacy) if hasattr(hashlib, "compare_digest") else __import__("hmac").compare_digest(stored_hash, legacy)

def compute_status(qty):
    if qty == 0:
        return "Out of Stock"
    elif qty <= 30:
        return "Low Stock"
    else:
        return "In Stock"


def get_appointment_slots(hour_start=10, hour_end=17, interval=30):
    """Generate appointment time slots from 10am to 5pm in 30-minute intervals"""
    slots = []
    for h in range(hour_start, hour_end):
        for m in [0, 30]:
            if h == hour_end and m > 0:
                break
            slots.append(f"{h:02d}:{m:02d}")
    return slots


def is_appointment_valid(date_str, time_str):
    """Check if appointment is not in the past"""
    try:
        appt_datetime = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
        return appt_datetime > datetime.now()
    except:
        return False


def generate_transaction_id():
    """Generate a mock transaction ID"""
    import random
    import string
    return "TXN" + datetime.now().strftime("%Y%m%d%H%M%S") + "".join(random.choices(string.ascii_uppercase + string.digits, k=6))


# ── Home ─────────────────────────────────────────────────

@app.route("/")
def home():
    db = get_db()
    beds = sum(row['available'] for row in db.execute("SELECT available FROM beds").fetchall())
    doctor_count = db.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
    doctors = db.execute(
        "SELECT id, name, specialty FROM doctors WHERE available=1"
    ).fetchall()
    db.close()
    return render_template("index.html", beds=beds, doctor_count=doctor_count, doctors=doctors)


# ── Patient ──────────────────────────────────────────────

@app.route("/register/patient", methods=["GET", "POST"])
def register_patient():
    error = None
    if request.method == "POST":
        db = get_db()
        try:
            db.execute(
                "INSERT INTO patients (name, phone, password) VALUES (?, ?, ?)",
                (request.form["name"], request.form["phone"], hash_password(request.form["password"]))
            )
            db.commit()
            db.close()
            return redirect(url_for("login_patient"))
        except sqlite3.IntegrityError:
            error = "Phone number already registered."
        db.close()
    return render_template("register_patient.html", error=error)


@app.route("/login/patient", methods=["GET", "POST"])
def login_patient():
    error = None
    if request.method == "POST":
        db = get_db()
        user = db.execute("SELECT * FROM patients WHERE phone=?", (request.form["phone"],)).fetchone()
        if user and verify_password(user["password"], request.form["password"]):
            if not user["password"].startswith(("scrypt:", "pbkdf2:")):
                db.execute("UPDATE patients SET password=? WHERE id=?", (hash_password(request.form["password"]), user["id"]))
                db.commit()
        else:
            user = None
        db.close()
        if user:
            session.clear()
            session.permanent = True
            session["patient_id"] = user["id"]
            session["patient_name"] = user["name"]
            return redirect(url_for("patient_dashboard"))
        error = "Invalid phone number or password."
    return render_template("login_patient.html", error=error)


@app.route("/patient/dashboard")
def patient_dashboard():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))
    db = get_db()
    doctors = db.execute(
        "SELECT id, name, specialty FROM doctors WHERE available=1"
    ).fetchall()
    beds = db.execute("SELECT room_type, available FROM beds").fetchall()
    existing_booking = db.execute(
        "SELECT * FROM bed_bookings WHERE patient_id=? AND status='admitted'",
        (session["patient_id"],)
    ).fetchone()
    bills = db.execute(
        "SELECT b.*, a.date as appointment_date, bb.admission_date FROM bills b LEFT JOIN appointments a ON b.appointment_id=a.id LEFT JOIN bed_bookings bb ON b.bed_booking_id=bb.id WHERE b.patient_id=? ORDER BY b.created_at DESC",
        (session["patient_id"],)
    ).fetchall()
    queue = db.execute(
        "SELECT pq.queue_position, pq.status, a.date, a.time, d.name as doctor_name FROM patient_queue pq JOIN appointments a ON pq.appointment_id=a.id JOIN doctors d ON a.doctor_id=d.id WHERE pq.patient_id=? ORDER BY pq.entry_time DESC LIMIT 1",
        (session["patient_id"],)
    ).fetchone()
    db.close()
    return render_template(
        "patient_dashboard.html",
        doctors=doctors,
        beds=beds,
        existing_booking=existing_booking,
        bills=bills,
        queue=queue
    )


# ── QR Code ─────────────────────────────────────────────

@app.route("/patient/qr")
def patient_qr():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))
    # Generate QR with patient id for quick booking
    qr_data = f"patient_id:{session['patient_id']}"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill='black', back_color='white')
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
    return render_template("patient_qr.html", qr_img=img_base64)

@app.route("/pay/<int:bill_id>", methods=["GET", "POST"])
def pay_bill(bill_id):
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))
    db = get_db()
    bill = db.execute("SELECT * FROM bills WHERE id=? AND patient_id=?", (bill_id, session["patient_id"])).fetchone()
    if not bill:
        db.close()
        return redirect(url_for("patient_dashboard"))
    if request.method == "POST":
        amount = float(request.form["amount"])
        method = request.form["method"]
        # Simulate payment
        transaction_id = f"TXN{datetime.now().strftime('%Y%m%d%H%M%S')}"
        db.execute(
            "INSERT INTO payments (bill_id, amount, method, transaction_id) VALUES (?, ?, ?, ?)",
            (bill_id, amount, method, transaction_id)
        )
        if amount >= bill["payable_amount"]:
            db.execute("UPDATE bills SET status='paid' WHERE id=?", (bill_id,))
        db.commit()
        db.close()
        return render_template("payment_success.html", transaction_id=transaction_id)
    db.close()
    return render_template("pay_bill.html", bill=bill)

@app.route("/financial-counseling")
def financial_counseling():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))
    db = get_db()
    treatments = db.execute("SELECT * FROM treatments ORDER BY name").fetchall()
    patient = db.execute("SELECT insurance_provider_id FROM patients WHERE id=?", (session["patient_id"],)).fetchone()
    insurance_pct = 0.0
    provider_name = None
    if patient and patient['insurance_provider_id']:
        provider = db.execute("SELECT name, coverage_percentage FROM insurance_providers WHERE id=?", (patient['insurance_provider_id'],)).fetchone()
        if provider:
            provider_name = provider['name']
            insurance_pct = provider['coverage_percentage'] / 100.0
    db.close()
    return render_template("financial_counseling.html", treatments=treatments, insurance_pct=insurance_pct, provider_name=provider_name)

@app.route("/bed/book", methods=["POST"])
def bed_book():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))
    db = get_db()
    existing = db.execute(
        "SELECT * FROM bed_bookings WHERE patient_id=? AND status='admitted'",
        (session["patient_id"],)
    ).fetchone()
    if existing:
        db.close()
        return redirect(url_for("patient_dashboard"))
    room_type = request.form.get("room_type", "General")
    beds_row = db.execute("SELECT available FROM beds WHERE room_type=?", (room_type,)).fetchone()
    if not beds_row or beds_row["available"] <= 0:
        db.close()
        return render_template("bed_confirmation.html", success=False,
                               message="No beds available in this category.")
    admission_date = request.form.get("admission_date", "")
    cursor = db.execute(
        "INSERT INTO bed_bookings (patient_id, room_type, admission_date, status) VALUES (?, ?, ?, 'admitted')",
        (session["patient_id"], room_type, admission_date)
    )
    bed_booking_id = cursor.lastrowid
    db.execute("UPDATE beds SET available = available - 1 WHERE room_type=?", (room_type,))
    # Generate bill for bed (assume 1 day, price based on room)
    prices = {"General": 1000.0, "Private": 2000.0, "ICU": 5000.0, "Semi-Private": 1500.0}
    total = prices.get(room_type, 1000.0)
    patient = db.execute("SELECT insurance_provider_id FROM patients WHERE id=?", (session["patient_id"],)).fetchone()
    insurance_pct = 0.0
    if patient and patient['insurance_provider_id']:
        provider = db.execute("SELECT coverage_percentage FROM insurance_providers WHERE id=?", (patient['insurance_provider_id'],)).fetchone()
        insurance_pct = provider['coverage_percentage'] / 100.0 if provider else 0.0
    covered = total * insurance_pct
    payable = total - covered
    db.execute(
        "INSERT INTO bills (patient_id, bed_booking_id, total_amount, insurance_covered, payable_amount) VALUES (?, ?, ?, ?, ?)",
        (session["patient_id"], bed_booking_id, total, covered, payable)
    )
    db.commit()
    db.close()
    return render_template("bed_confirmation.html", success=True,
                           message="Bed booked successfully!",
                           room_type=room_type, admission_date=admission_date)


# ── Doctor ───────────────────────────────────────────────

@app.route("/register/doctor", methods=["GET", "POST"])
def register_doctor():
    error = None
    # Doctor accounts must be provisioned by an authenticated administrator.
    if request.method == "POST" and "admin_id" not in session:
        return ("Forbidden", 403)
    if request.method == "POST":
        db = get_db()
        try:
            db.execute(
                "INSERT INTO doctors (doctor_id, name, specialty, password, available) VALUES (?, ?, ?, ?, 1)",
                (request.form["doctor_id"], request.form["name"],
                 request.form["specialty"], hash_password(request.form["password"]))
            )
            db.commit()
            db.close()
            return redirect(url_for("login_doctor"))
        except sqlite3.IntegrityError:
            error = "Doctor ID already exists."
        db.close()
    return render_template("register_doctor.html", error=error)


@app.route("/login/doctor", methods=["GET", "POST"])
def login_doctor():
    error = None
    if request.method == "POST":
        db = get_db()
        doctor = db.execute("SELECT * FROM doctors WHERE doctor_id=?", (request.form["doctor_id"],)).fetchone()
        if doctor and verify_password(doctor["password"], request.form["password"]):
            if not doctor["password"].startswith(("scrypt:", "pbkdf2:")):
                db.execute("UPDATE doctors SET password=? WHERE id=?", (hash_password(request.form["password"]), doctor["id"]))
                db.commit()
        else:
            doctor = None
        db.close()
        if doctor:
            session.clear()
            session.permanent = True
            session["doctor_id"] = doctor["id"]
            session["doctor_name"] = doctor["name"]
            return redirect(url_for("doctor_dashboard"))
        error = "Invalid Doctor ID or password."
    return render_template("login_doctor.html", error=error)


@app.route("/doctor/dashboard")
def doctor_dashboard():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))
    db = get_db()
    try:
        appointments = db.execute(
            """SELECT p.name, p.phone, a.date, a.time
               FROM appointments a
               JOIN patients p ON a.patient_id=p.id
               WHERE a.doctor_id=?
               ORDER BY a.date, a.time""",
            (session["doctor_id"],)
        ).fetchall()
        queue = db.execute(
            """SELECT pq.*
               FROM patient_queue pq
               JOIN appointments a ON pq.appointment_id=a.id
               WHERE a.doctor_id=? AND pq.status='waiting'""",
            (session["doctor_id"],)
        ).fetchall()
        doctor = db.execute(
            "SELECT available FROM doctors WHERE id=?",
            (session["doctor_id"],)
        ).fetchone()
        available = int(doctor["available"]) if doctor and doctor["available"] is not None else 0
    except sqlite3.Error as error:
        db.close()
        app.logger.error(f"Doctor dashboard error for doctor_id={session.get('doctor_id')}: {error}")
        session.pop("doctor_id", None)
        session.pop("doctor_name", None)
        flash("Unable to load your dashboard. Please log in again.")
        return redirect(url_for("login_doctor"))
    finally:
        db.close()

    return render_template(
        "doctor_dashboard.html",
        appointments=appointments or [],
        queue=queue or [],
        available=available
    )


# ── Doctor sub-pages ─────────────────────────────────────

@app.route("/doctor/appointments")
def doctor_appointments():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))
    db = get_db()
    appointments = db.execute(
        """SELECT p.name, a.date, a.time
           FROM appointments a
           JOIN patients p ON a.patient_id=p.id
           WHERE a.doctor_id=?
           ORDER BY a.date, a.time""",
        (session["doctor_id"],)
    ).fetchall()
    db.close()
    return render_template("doctor_appointments.html", appointments=appointments)


@app.route("/doctor/add-visit", methods=["GET", "POST"])
def doctor_add_visit():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))
    db = get_db()
    saved = None
    if request.method == "POST":
        patient_id = request.form.get("patient_id")
        visit_date = request.form.get("visit_date")
        diagnosis  = request.form.get("diagnosis", "").strip()
        notes      = request.form.get("notes", "").strip()
        db.execute(
            "INSERT INTO visits (doctor_id, patient_id, visit_date, diagnosis, notes) VALUES (?,?,?,?,?)",
            (session["doctor_id"], patient_id, visit_date, diagnosis, notes)
        )
        db.commit()
        patient = db.execute("SELECT name FROM patients WHERE id=?", (patient_id,)).fetchone()
        saved = patient["name"] if patient else "Patient"
    patients = db.execute("SELECT id, name, phone FROM patients ORDER BY name").fetchall()
    db.close()
    return render_template("doctor_add_visit.html", patients=patients, saved=saved)


@app.route("/doctor/patient-records")
def doctor_patient_records():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))
    db = get_db()
    records = db.execute(
        """SELECT p.name AS patient_name, v.visit_date, v.diagnosis, v.notes
           FROM visits v
           JOIN patients p ON v.patient_id=p.id
           WHERE v.doctor_id=?
           ORDER BY v.visit_date DESC""",
        (session["doctor_id"],)
    ).fetchall()
    db.close()
    return render_template("doctor_patient_records.html", records=records)


@app.route("/doctor/toggle-availability", methods=["POST"])
def toggle_availability():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))
    # Read the desired new value sent explicitly from the form
    new_value = int(request.form.get("new_value", 1))
    db = get_db()
    db.execute(
        "UPDATE doctors SET available=? WHERE id=?",
        (new_value, session["doctor_id"])
    )
    db.commit()
    db.close()
    return redirect(url_for("doctor_dashboard"))


# ── Appointments ─────────────────────────────────────────

@app.route("/book", methods=["POST"])
def book():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))

    # Validate appointment is not in the past
    if not is_appointment_valid(request.form["date"], request.form["time"]):
        flash("Cannot book appointments in the past or at invalid times")
        return redirect(url_for("patient_dashboard"))

    db = get_db()
    # Insert appointment
    cursor = db.execute(
        "INSERT INTO appointments (patient_id, doctor_id, date, time) VALUES (?, ?, ?, ?)",
        (session["patient_id"], request.form["doctor"], request.form["date"], request.form["time"])
    )
    appointment_id = cursor.lastrowid
    # Add to queue
    queue_pos = db.execute("SELECT COUNT(*) FROM patient_queue WHERE status='waiting'").fetchone()[0] + 1
    db.execute(
        "INSERT INTO patient_queue (patient_id, appointment_id, queue_position, status) VALUES (?, ?, ?, 'waiting')",
        (session["patient_id"], appointment_id, queue_pos)
    )
    # Generate bill for consultation
    treatment = db.execute("SELECT * FROM treatments WHERE name='General Consultation'").fetchone()
    if treatment:
        patient = db.execute("SELECT insurance_provider_id FROM patients WHERE id=?", (session["patient_id"],)).fetchone()
        insurance_pct = 0.0
        if patient and patient['insurance_provider_id']:
            provider = db.execute("SELECT coverage_percentage FROM insurance_providers WHERE id=?", (patient['insurance_provider_id'],)).fetchone()
            insurance_pct = provider['coverage_percentage'] / 100.0 if provider else 0.0
        total = treatment['base_price']
        covered = total * (treatment['insurance_coverage_pct'] / 100.0)
        payable = total - covered
        db.execute(
            "INSERT INTO bills (patient_id, appointment_id, total_amount, insurance_covered, payable_amount) VALUES (?, ?, ?, ?, ?)",
            (session["patient_id"], appointment_id, total, covered, payable)
        )
    db.commit()
    db.close()
    flash("Appointment booked successfully!")
    return render_template("confirmation.html")


# ── Admin ──────────────────────────────────────────────

@app.route("/login/admin", methods=["GET", "POST"])
def login_admin():
    error = None
    if request.method == "POST":
        db = get_db()
        admin = db.execute("SELECT * FROM admin_users WHERE username=?", (request.form["username"],)).fetchone()
        if admin and verify_password(admin["password_hash"], request.form["password"]):
            if not admin["password_hash"].startswith(("scrypt:", "pbkdf2:")):
                db.execute("UPDATE admin_users SET password_hash=? WHERE id=?", (hash_password(request.form["password"]), admin["id"]))
                db.commit()
        else:
            admin = None
        db.close()
        if admin:
            session.clear()
            session.permanent = True
            session["admin_id"] = admin["id"]
            session["admin_username"] = admin["username"]
            return redirect(url_for("admin_dashboard"))
        error = "Invalid username or password."
    return render_template("login_admin.html", error=error)

@app.route("/admin/dashboard")
def admin_dashboard():
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    db = get_db()
    stats = {
        "total_patients": db.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
        "total_doctors": db.execute("SELECT COUNT(*) FROM doctors").fetchone()[0],
        "total_appointments": db.execute("SELECT COUNT(*) FROM appointments").fetchone()[0],
        "pending_bills": db.execute("SELECT COUNT(*) FROM bills WHERE status='pending'").fetchone()[0],
        "available_beds": sum(row['available'] for row in db.execute("SELECT available FROM beds").fetchall()),
    }
    recent_appointments = db.execute(
        "SELECT p.name as patient, d.name as doctor, a.date, a.time FROM appointments a JOIN patients p ON a.patient_id=p.id JOIN doctors d ON a.doctor_id=d.id ORDER BY a.id DESC LIMIT 5"
    ).fetchall()
    db.close()
    return render_template("admin_dashboard.html", stats=stats, recent_appointments=recent_appointments)

@app.route("/admin/cancel-appointment/<int:appt_id>", methods=["POST"])
def cancel_appointment(appt_id):
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    db = get_db()
    db.execute("UPDATE appointments SET status='cancelled', cancelled_at=datetime('now') WHERE id=?", (appt_id,))
    # Update queue: remove from queue and reorder
    queue_item = db.execute("SELECT * FROM patient_queue WHERE appointment_id=?", (appt_id,)).fetchone()
    if queue_item:
        db.execute("DELETE FROM patient_queue WHERE appointment_id=?", (appt_id,))
        # Reorder remaining
        waiting = db.execute("SELECT id FROM patient_queue WHERE status='waiting' ORDER BY entry_time").fetchall()
        for i, q in enumerate(waiting, 1):
            db.execute("UPDATE patient_queue SET queue_position=? WHERE id=?", (i, q['id']))
    db.commit()
    db.close()
    return redirect(url_for("admin_appointments"))

@app.route("/admin/discharge/<int:booking_id>", methods=["POST"])
def discharge_patient(booking_id):
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    db = get_db()
    booking = db.execute("SELECT * FROM bed_bookings WHERE id=?", (booking_id,)).fetchone()
    if booking:
        db.execute("UPDATE bed_bookings SET status='discharged', discharge_date=datetime('now') WHERE id=?", (booking_id,))
        db.execute("UPDATE beds SET available = available + 1 WHERE room_type=?", (booking['room_type'],))
        # Check if bill is paid
        bill = db.execute("SELECT * FROM bills WHERE bed_booking_id=? AND status='pending'", (booking_id,)).fetchone()
        if bill:
            # For now, assume payment required, but since no real payment, perhaps mark as paid or alert
            pass  # In real, check payments
    db.commit()
    db.close()
    return redirect(url_for("admin_beds"))

@app.route("/admin/appointments")
def admin_appointments():
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    db = get_db()
    appointments = db.execute(
        "SELECT a.id, p.name as patient, d.name as doctor, a.date, a.time, a.status FROM appointments a JOIN patients p ON a.patient_id=p.id JOIN doctors d ON a.doctor_id=d.id ORDER BY a.date, a.time"
    ).fetchall()
    db.close()
    return render_template("admin_appointments.html", appointments=appointments)

@app.route("/admin/beds")
def admin_beds():
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    db = get_db()
    beds = db.execute("SELECT * FROM beds ORDER BY room_type").fetchall()
    bookings = db.execute(
        "SELECT bb.id, p.name as patient, bb.room_type, bb.admission_date, bb.status FROM bed_bookings bb JOIN patients p ON bb.patient_id=p.id WHERE bb.status='admitted' ORDER BY bb.admission_date"
    ).fetchall()
    db.close()
    return render_template("admin_beds.html", beds=beds, bookings=bookings)

@app.route("/admin/send-reminder/<int:appt_id>", methods=["POST"])
def send_reminder(appt_id):
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    db = get_db()
    appt = db.execute(
        "SELECT a.*, p.email, p.name as patient_name, d.name as doctor_name FROM appointments a JOIN patients p ON a.patient_id=p.id JOIN doctors d ON a.doctor_id=d.id WHERE a.id=?",
        (appt_id,)
    ).fetchone()
    db.close()
    if appt and appt['email']:
        msg = Message(
            'Appointment Reminder',
            sender=app.config['MAIL_USERNAME'],
            recipients=[appt['email']]
        )
        msg.body = f"Dear {appt['patient_name']},\n\nYou have an appointment with Dr. {appt['doctor_name']} on {appt['date']} at {appt['time']}.\n\nPlease arrive 15 minutes early.\n\nBest regards,\nHospital Team"
        try:
            mail.send(msg)
            flash("Reminder sent successfully.")
        except:
            flash("Failed to send email. Check mail config.")
    return redirect(url_for("admin_appointments"))

@app.route("/login/inventory", methods=["GET", "POST"])
def login_inventory():
    error = None
    if request.method == "POST":
        db = get_db()
        manager = db.execute("SELECT * FROM inventory_managers WHERE manager_id=?", (request.form["manager_id"],)).fetchone()
        if manager and verify_password(manager["password"], request.form["password"]):
            if not manager["password"].startswith(("scrypt:", "pbkdf2:")):
                db.execute("UPDATE inventory_managers SET password=? WHERE id=?", (hash_password(request.form["password"]), manager["id"]))
                db.commit()
        else:
            manager = None
        db.close()
        if manager:
            session.clear()
            session.permanent = True
            session["inventory_manager"] = True
            session["manager_id"] = manager["id"]
            return redirect(url_for("inventory"))
        error = "Invalid Manager ID or password."
    return render_template("inventory_manager.html", error=error)


@app.route("/inventory")
def inventory():
    if not session.get("inventory_manager"):
        return redirect(url_for("login_inventory"))
    db = get_db()
    items = db.execute("SELECT id, name, quantity, unit, status FROM inventory ORDER BY name").fetchall()
    db.close()
    return render_template("inventory.html", items=items)


@app.route("/inventory/add", methods=["POST"])
def inventory_add():
    if not session.get("inventory_manager"):
        return redirect(url_for("login_inventory"))
    name     = request.form.get("name", "").strip()
    quantity = int(request.form.get("quantity", 0))
    unit     = request.form.get("unit", "units").strip()
    status   = compute_status(quantity)
    if name:
        db = get_db()
        db.execute(
            "INSERT INTO inventory (name, quantity, unit, status) VALUES (?, ?, ?, ?)",
            (name, quantity, unit, status)
        )
        db.commit()
        db.close()
    return redirect(url_for("inventory"))


# ── New Features: Bills, Prescriptions, Tests, Queue, Payment ──

@app.route("/admin/bills", methods=["GET"])
def admin_bills():
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))

    db = get_db()
    status_filter = request.args.get("status", "all")

    if status_filter == "all":
        bills = db.execute(
            """SELECT b.*, p.name as patient_name, t.name as treatment_name
               FROM bills b
               JOIN patients p ON b.patient_id=p.id
               LEFT JOIN treatments t ON b.treatment_id=t.id
               ORDER BY b.created_at DESC"""
        ).fetchall()
    else:
        bills = db.execute(
            """SELECT b.*, p.name as patient_name, t.name as treatment_name
               FROM bills b
               JOIN patients p ON b.patient_id=p.id
               LEFT JOIN treatments t ON b.treatment_id=t.id
               WHERE b.status=?
               ORDER BY b.created_at DESC""",
            (status_filter,)
        ).fetchall()

    db.close()
    return render_template("admin_bills.html", bills=bills, status_filter=status_filter)


@app.route("/admin/mark-paid/<int:bill_id>", methods=["POST"])
def admin_mark_paid(bill_id):
    if "admin_id" not in session:
        return redirect(url_for("login_admin"))
    
    db = get_db()
    try:
        db.execute(
            "UPDATE bills SET status='paid' WHERE id=?",
            (bill_id,)
        )
        db.commit()
        flash(f"Bill {bill_id} marked as paid successfully.")
    except Exception as e:
        flash(f"Error marking bill as paid: {e}")
    finally:
        db.close()
    
    return redirect(url_for("admin_bills"))


@app.route("/patient/bills", methods=["GET"])
def patient_bills():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))

    db = get_db()
    bills = db.execute(
        """SELECT b.* FROM bills b
           WHERE b.patient_id=?
           ORDER BY b.created_at DESC""",
        (session["patient_id"],)
    ).fetchall()
    db.close()
    return render_template("patient_bills.html", bills=bills)


@app.route("/bill/<int:bill_id>", methods=["GET"])
def bill_detail(bill_id):
    db = get_db()
    bill = db.execute(
        """SELECT b.*, p.name as patient_name, p.phone, t.name as treatment_name
           FROM bills b
           LEFT JOIN patients p ON b.patient_id=p.id
           LEFT JOIN treatments t ON b.treatment_id=t.id
           WHERE b.id=?""",
        (bill_id,)
    ).fetchone()
    db.close()

    if not bill:
        return redirect(url_for("home"))

    # Check access
    if "patient_id" in session and bill["patient_id"] != session["patient_id"]:
        return redirect(url_for("patient_dashboard"))
    if "admin_id" not in session and "patient_id" not in session:
        return redirect(url_for("login_patient"))

    return render_template("bill_detail.html", bill=bill)


@app.route("/pay-bill/<int:bill_id>", methods=["GET", "POST"])
def pay_bill_mock(bill_id):
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))

    db = get_db()
    bill = db.execute(
        "SELECT * FROM bills WHERE id=? AND patient_id=?",
        (bill_id, session["patient_id"])
    ).fetchone()

    if not bill:
        db.close()
        return redirect(url_for("patient_bills"))

    if request.method == "POST":
        method = request.form.get("method", "credit_card")
        transaction_id = generate_transaction_id()

        # Insert payment record
        db.execute(
            "INSERT INTO payments (bill_id, amount, method, transaction_id) VALUES (?, ?, ?, ?)",
            (bill_id, bill["payable_amount"], method, transaction_id)
        )

        # Mark bill as paid
        db.execute("UPDATE bills SET status='paid' WHERE id=?", (bill_id,))
        db.commit()
        db.close()

        return render_template("payment_success.html", bill=bill, transaction_id=transaction_id)

    db.close()
    return render_template("payment_gateway.html", bill=bill)


@app.route("/doctor/prescribe", methods=["GET", "POST"])
def doctor_prescribe():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))

    db = get_db()

    if request.method == "POST":
        db.execute(
            """INSERT INTO prescriptions
               (doctor_id, patient_id, appointment_id, medication, dosage, duration, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                session["doctor_id"],
                request.form.get("patient_id"),
                request.form.get("appointment_id"),
                request.form.get("medication"),
                request.form.get("dosage"),
                request.form.get("duration"),
                request.form.get("notes")
            )
        )
        db.commit()
        db.close()
        flash("Prescription added successfully")
        return redirect(url_for("doctor_dashboard"))

    # Get list of patients for dropdown
    patients = db.execute("SELECT id, name, phone FROM patients ORDER BY name").fetchall()
    db.close()
    return render_template("doctor_prescribe.html", patients=patients)


@app.route("/doctor/order-tests", methods=["GET", "POST"])
def doctor_order_tests():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))

    db = get_db()

    test_options = [
        "Blood Test",
        "X-Ray Chest",
        "MRI Scan",
        "Ultrasound",
        "ECG",
        "Urinalysis",
        "COVID-19 Test",
        "CT Scan"
    ]

    if request.method == "POST":
        db.execute(
            """INSERT INTO tests
               (doctor_id, patient_id, appointment_id, test_name, status)
               VALUES (?, ?, ?, ?, 'pending')""",
            (
                session["doctor_id"],
                request.form.get("patient_id"),
                request.form.get("appointment_id"),
                request.form.get("test_name")
            )
        )
        db.commit()
        db.close()
        flash("Test ordered successfully")
        return redirect(url_for("doctor_dashboard"))

    patients = db.execute("SELECT id, name, phone FROM patients ORDER BY name").fetchall()
    db.close()
    return render_template("doctor_order_tests.html", patients=patients, test_options=test_options)


@app.route("/patient/prescriptions", methods=["GET"])
def patient_prescriptions():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))

    db = get_db()
    prescriptions = db.execute(
        """SELECT p.*, d.name as doctor_name FROM prescriptions p
           JOIN doctors d ON p.doctor_id=d.id
           WHERE p.patient_id=?
           ORDER BY p.created_at DESC""",
        (session["patient_id"],)
    ).fetchall()
    db.close()
    return render_template("patient_prescriptions.html", prescriptions=prescriptions)


@app.route("/patient/tests", methods=["GET"])
def patient_tests():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))

    db = get_db()
    tests = db.execute(
        """SELECT t.*, d.name as doctor_name FROM tests t
           JOIN doctors d ON t.doctor_id=d.id
           WHERE t.patient_id=?
           ORDER BY t.created_at DESC""",
        (session["patient_id"],)
    ).fetchall()
    db.close()
    return render_template("patient_tests.html", tests=tests)


@app.route("/patient/queue-status", methods=["GET"])
def patient_queue_status():
    if "patient_id" not in session:
        return redirect(url_for("login_patient"))

    db = get_db()
    queue = db.execute(
        """SELECT pq.*, a.date, a.time, d.name as doctor_name
           FROM patient_queue pq
           JOIN appointments a ON pq.appointment_id=a.id
           JOIN doctors d ON a.doctor_id=d.id
           WHERE pq.patient_id=? AND pq.status='waiting'
           ORDER BY pq.entry_time DESC LIMIT 1""",
        (session["patient_id"],)
    ).fetchone()

    # Count patients ahead
    ahead = 0
    if queue:
        ahead = db.execute(
            "SELECT COUNT(*) FROM patient_queue WHERE status='waiting' AND queue_position < ? AND entry_time < ?",
            (queue["queue_position"], queue["entry_time"])
        ).fetchone()[0]

    db.close()
    return render_template("patient_queue_status.html", queue=queue, ahead=ahead)


@app.route("/doctor/queue-status", methods=["GET"])
def doctor_queue_status():
    if "doctor_id" not in session:
        return redirect(url_for("login_doctor"))

    db = get_db()
    queue = db.execute(
        """SELECT pq.*, p.name as patient_name, p.phone, a.date, a.time
           FROM patient_queue pq
           JOIN patients p ON pq.patient_id=p.id
           JOIN appointments a ON pq.appointment_id=a.id
           WHERE a.doctor_id=? AND pq.status='waiting'
           ORDER BY pq.queue_position""",
        (session["doctor_id"],)
    ).fetchall()
    db.close()
    return render_template("doctor_queue_status.html", queue=queue)


@app.route("/appointment-slots", methods=["GET"])
def appointment_slots():
    """API endpoint to get available appointment slots"""
    slots = get_appointment_slots()
    return jsonify({"slots": slots})


# ── Logout ───────────────────────────────────────────────

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=False)
