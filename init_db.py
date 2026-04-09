"""
Run once on first deploy to create and seed the database.
render.yaml buildCommand calls this automatically.
"""
import sqlite3
import hashlib
import os

DB_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), "hospital.db")

def h(p):
    return hashlib.sha256(p.encode()).hexdigest()

if os.path.exists(DB_PATH):
    os.remove(DB_PATH)

conn = sqlite3.connect(DB_PATH)
c = conn.cursor()

c.executescript("""
CREATE TABLE patients (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    name                   TEXT    NOT NULL,
    phone                  TEXT    NOT NULL UNIQUE,
    email                  TEXT,
    insurance_provider_id  INTEGER REFERENCES insurance_providers(id),
    password               TEXT    NOT NULL
);

CREATE TABLE doctors (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id     TEXT    NOT NULL UNIQUE,
    name          TEXT    NOT NULL,
    specialty     TEXT    NOT NULL,
    email         TEXT,
    password      TEXT    NOT NULL,
    available     INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE appointments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id    INTEGER NOT NULL REFERENCES patients(id),
    doctor_id     INTEGER NOT NULL REFERENCES doctors(id),
    date          TEXT    NOT NULL,
    time          TEXT    NOT NULL,
    status        TEXT    NOT NULL DEFAULT 'booked',
    cancelled_at  TEXT
);

CREATE TABLE bed_bookings (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL REFERENCES patients(id),
    room_type      TEXT    NOT NULL DEFAULT 'General',
    admission_date TEXT    NOT NULL,
    discharge_date TEXT,
    status         TEXT    NOT NULL DEFAULT 'admitted'
);

CREATE TABLE inventory (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    quantity      INTEGER NOT NULL DEFAULT 0,
    unit          TEXT    NOT NULL DEFAULT 'units',
    status        TEXT    NOT NULL DEFAULT 'In Stock'
);

CREATE TABLE visits (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id     INTEGER NOT NULL REFERENCES doctors(id),
    patient_id    INTEGER NOT NULL REFERENCES patients(id),
    visit_date    TEXT    NOT NULL,
    diagnosis     TEXT    NOT NULL,
    notes         TEXT
);

CREATE TABLE inventory_managers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    manager_id    TEXT    NOT NULL UNIQUE,
    password      TEXT    NOT NULL
);

CREATE TABLE beds (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    room_type  TEXT    NOT NULL,
    total      INTEGER NOT NULL,
    available  INTEGER NOT NULL
);

CREATE TABLE insurance_providers (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 TEXT    NOT NULL UNIQUE,
    coverage_percentage  REAL    NOT NULL DEFAULT 0.0
);

CREATE TABLE treatments (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    name                      TEXT    NOT NULL,
    description               TEXT,
    base_price                REAL    NOT NULL,
    insurance_coverage_pct    REAL    NOT NULL DEFAULT 0.0
);

CREATE TABLE bills (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id        INTEGER NOT NULL REFERENCES patients(id),
    appointment_id    INTEGER REFERENCES appointments(id),
    bed_booking_id    INTEGER REFERENCES bed_bookings(id),
    treatment_id      INTEGER REFERENCES treatments(id),
    total_amount      REAL    NOT NULL,
    insurance_covered REAL    NOT NULL DEFAULT 0.0,
    payable_amount    REAL    NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'pending',
    created_at        TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE payments (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    bill_id        INTEGER NOT NULL REFERENCES bills(id),
    amount         REAL    NOT NULL,
    method         TEXT    NOT NULL,
    transaction_id TEXT,
    payment_date   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE patient_queue (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL REFERENCES patients(id),
    appointment_id  INTEGER NOT NULL REFERENCES appointments(id),
    queue_position  INTEGER NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'waiting',
    entry_time      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE admin_users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    email         TEXT,
    password_hash TEXT    NOT NULL
);

CREATE TABLE prescriptions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id       INTEGER NOT NULL REFERENCES doctors(id),
    patient_id      INTEGER NOT NULL REFERENCES patients(id),
    appointment_id  INTEGER REFERENCES appointments(id),
    medication      TEXT    NOT NULL,
    dosage          TEXT    NOT NULL,
    duration        TEXT    NOT NULL,
    notes           TEXT,
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tests (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id       INTEGER NOT NULL REFERENCES doctors(id),
    patient_id      INTEGER NOT NULL REFERENCES patients(id),
    appointment_id  INTEGER REFERENCES appointments(id),
    test_name       TEXT    NOT NULL,
    status          TEXT    NOT NULL DEFAULT 'pending',
    result          TEXT,
    created_at      TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
""")

# Seed beds by room type
c.executemany(
    "INSERT INTO beds (room_type, total, available) VALUES (?,?,?)",
    [
        ("General", 100, 80),
        ("Private", 30, 25),
        ("ICU", 15, 12),
        ("Semi-Private", 20, 18),
    ]
)

# Seed insurance providers
c.executemany(
    "INSERT INTO insurance_providers (name, coverage_percentage) VALUES (?,?)",
    [
        ("ABC Health Insurance", 80.0),
        ("XYZ Medical Coverage", 70.0),
        ("Global Health Plus", 90.0),
    ]
)

# Seed treatments
c.executemany(
    "INSERT INTO treatments (name, description, base_price, insurance_coverage_pct) VALUES (?,?,?,?)",
    [
        ("General Consultation", "Basic doctor visit", 500.0, 100.0),
        ("Blood Test", "Complete blood count", 800.0, 80.0),
        ("X-Ray Chest", "Chest X-ray examination", 1200.0, 70.0),
        ("MRI Scan", "Magnetic resonance imaging", 5000.0, 60.0),
        ("Ultrasound", "Abdominal ultrasound", 1500.0, 75.0),
        ("ECG", "Electrocardiogram", 600.0, 90.0),
        ("Dental Checkup", "Routine dental examination", 400.0, 50.0),
    ]
)

# Seed admin users
adm_pw = h("Admin@123")
c.executemany(
    "INSERT INTO admin_users (username, email, password_hash) VALUES (?,?,?)",
    [
        ("admin", "admin@hospital.com", adm_pw),
        ("superadmin", "super@hospital.com", adm_pw),
    ]
)

# Seed doctors (login: DOC001–DOC005 / Doctor@123)
doc_pw = h("Doctor@123")
c.executemany(
    "INSERT INTO doctors (doctor_id, name, specialty, email, password, available) VALUES (?,?,?,?,?,?)",
    [
        ("DOC001", "Dr. Anjali Sharma", "General Medicine", "anjali@hospital.com", doc_pw, 1),
        ("DOC002", "Dr. Ramesh Patel",  "Cardiology",       "ramesh@hospital.com", doc_pw, 1),
        ("DOC003", "Dr. Priya Rao",     "Gynaecology",      "priya@hospital.com", doc_pw, 1),
        ("DOC004", "Dr. Imran Khan",    "Orthopaedics",     "imran@hospital.com", doc_pw, 0),
        ("DOC005", "Dr. Sunita Mehta",  "Paediatrics",      "sunita@hospital.com", doc_pw, 1),
    ]
)

# Seed patients (login: phone / Patient@123)
pat_pw = h("Patient@123")
c.executemany(
    "INSERT INTO patients (name, phone, email, insurance_provider_id, password) VALUES (?,?,?,?,?)",
    [
        ("Ravi Kumar",    "9876543210", "ravi@example.com", 1, pat_pw),
        ("Meena Desai",   "9823456781", "meena@example.com", 2, pat_pw),
        ("Suresh Nair",   "9712345678", "suresh@example.com", None, pat_pw),
        ("Fatima Sheikh", "9634512378", "fatima@example.com", 3, pat_pw),
        ("Arjun Verma",   "9501234567", "arjun@example.com", 1, pat_pw),
    ]
)

# Seed appointments
c.executemany(
    "INSERT INTO appointments (patient_id, doctor_id, date, time) VALUES (?,?,?,?)",
    [
        (1, 1, "2026-04-05", "10:00"),
        (2, 2, "2026-04-05", "11:30"),
        (3, 3, "2026-04-06", "09:15"),
        (4, 1, "2026-04-07", "14:00"),
        (5, 5, "2026-04-08", "16:45"),
    ]
)

# Seed inventory
c.executemany(
    "INSERT INTO inventory (name, quantity, unit, status) VALUES (?,?,?,?)",
    [
        ("Paracetamol 500mg",   250, "tablets",  "In Stock"),
        ("Amoxicillin 250mg",    18, "capsules", "Low Stock"),
        ("Insulin (Regular)",     0, "vials",    "Out of Stock"),
        ("Metformin 500mg",     120, "tablets",  "In Stock"),
        ("Omeprazole 20mg",      90, "capsules", "In Stock"),
        ("Aspirin 75mg",         25, "tablets",  "Low Stock"),
        ("IV Saline 500ml",      60, "bags",     "In Stock"),
        ("Surgical Gloves (M)", 200, "pairs",    "In Stock"),
        ("Surgical Masks",      500, "units",    "In Stock"),
        ("Syringes 5ml",         12, "units",    "Low Stock"),
        ("Betadine Solution",     0, "bottles",  "Out of Stock"),
        ("Ringer Lactate 500ml", 45, "bags",     "In Stock"),
    ]
)

# Seed inventory managers (login: admin or inventory1 / Admin@123)
adm_pw = h("Admin@123")
c.executemany(
    "INSERT INTO inventory_managers (manager_id, password) VALUES (?,?)",
    [("admin", adm_pw), ("inventory1", adm_pw)]
)

conn.commit()
conn.close()
print("Database initialised successfully.")
