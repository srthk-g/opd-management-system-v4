-- ============================================================
--  SILVER LOTUS HOSPITAL — Full DB Reset & Seed Script v3
--  Run in DB Browser for SQLite:
--  File > Open hospital.db → Execute SQL tab → paste → Run All
-- ============================================================


-- ------------------------------------------------------------
-- STEP 1: Drop all tables (safe order for foreign keys)
-- ------------------------------------------------------------

DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS patient_queue;
DROP TABLE IF EXISTS bills;
DROP TABLE IF EXISTS visits;
DROP TABLE IF EXISTS bed_bookings;
DROP TABLE IF EXISTS appointments;
DROP TABLE IF EXISTS inventory;
DROP TABLE IF EXISTS inventory_managers;
DROP TABLE IF EXISTS treatments;
DROP TABLE IF EXISTS admin_users;
DROP TABLE IF EXISTS doctors;
DROP TABLE IF EXISTS patients;
DROP TABLE IF EXISTS insurance_providers;
DROP TABLE IF EXISTS beds;


-- ------------------------------------------------------------
-- STEP 2: Create tables
-- ------------------------------------------------------------

CREATE TABLE insurance_providers (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 TEXT    NOT NULL UNIQUE,
    coverage_percentage  REAL    NOT NULL DEFAULT 0.0
);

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
    doctor_id     TEXT    NOT NULL UNIQUE,   -- login ID e.g. DOC001
    name          TEXT    NOT NULL,
    specialty     TEXT    NOT NULL,
    email         TEXT,
    password      TEXT    NOT NULL,
    available     INTEGER NOT NULL DEFAULT 1  -- 1=available, 0=unavailable
);

CREATE TABLE appointments (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id    INTEGER NOT NULL REFERENCES patients(id),
    doctor_id     INTEGER NOT NULL REFERENCES doctors(id),
    date          TEXT    NOT NULL,           -- YYYY-MM-DD
    time          TEXT    NOT NULL,            -- HH:MM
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
    visit_date    TEXT    NOT NULL,           -- YYYY-MM-DD
    diagnosis     TEXT    NOT NULL,
    notes         TEXT
);

CREATE TABLE inventory_managers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    manager_id    TEXT    NOT NULL UNIQUE,
    password      TEXT    NOT NULL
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

CREATE TABLE beds (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    room_type  TEXT    NOT NULL,
    total      INTEGER NOT NULL,
    available  INTEGER NOT NULL
);


-- ========================================================
-- STEP 3: Insurance Providers
-- ========================================================

INSERT INTO insurance_providers (name, coverage_percentage) VALUES
    ('ABC Health Insurance', 80.0),
    ('XYZ Medical Coverage', 70.0),
    ('Global Health Plus', 90.0);


-- ========================================================
-- STEP 4: Beds
-- ========================================================

INSERT INTO beds (room_type, total, available) VALUES
    ('General', 100, 80),
    ('Private', 30, 25),
    ('ICU', 15, 12),
    ('Semi-Private', 20, 18);


-- ========================================================
-- STEP 5: Doctors
-- doctor_id is used for login (not name).
-- All passwords = Doctor@123
-- SHA-256("Doctor@123") = 63bbe564aa5c0882355f6dcd6f2241b6f8d02d6f39725966ae564cd310f07850
-- ========================================================

INSERT INTO doctors (doctor_id, name, specialty, email, password, available) VALUES
    ('DOC001', 'Dr. Anjali Sharma', 'General Medicine', 'anjali@hospital.com', '63bbe564aa5c0882355f6dcd6f2241b6f8d02d6f39725966ae564cd310f07850', 1),
    ('DOC002', 'Dr. Ramesh Patel',  'Cardiology',       'ramesh@hospital.com', '63bbe564aa5c0882355f6dcd6f2241b6f8d02d6f39725966ae564cd310f07850', 1),
    ('DOC003', 'Dr. Priya Rao',     'Gynaecology',      'priya@hospital.com', '63bbe564aa5c0882355f6dcd6f2241b6f8d02d6f39725966ae564cd310f07850', 1),
    ('DOC004', 'Dr. Imran Khan',    'Orthopaedics',     'imran@hospital.com', '63bbe564aa5c0882355f6dcd6f2241b6f8d02d6f39725966ae564cd310f07850', 0),
    ('DOC005', 'Dr. Sunita Mehta',  'Paediatrics',      'sunita@hospital.com', '63bbe564aa5c0882355f6dcd6f2241b6f8d02d6f39725966ae564cd310f07850', 1);


-- ========================================================
-- STEP 6: Patients
-- All passwords = Patient@123
-- SHA-256("Patient@123") = 6dff47814e92e3a14c9f021d2d3ddd353a03e5bf3b0f49d53e80a1a3606c86d6
-- ========================================================

INSERT INTO patients (name, phone, email, insurance_provider_id, password) VALUES
    ('Ravi Kumar',    '9876543210', 'ravi@example.com', 1, '6dff47814e92e3a14c9f021d2d3ddd353a03e5bf3b0f49d53e80a1a3606c86d6'),
    ('Meena Desai',   '9823456781', 'meena@example.com', 2, '6dff47814e92e3a14c9f021d2d3ddd353a03e5bf3b0f49d53e80a1a3606c86d6'),
    ('Suresh Nair',   '9712345678', 'suresh@example.com', NULL, '6dff47814e92e3a14c9f021d2d3ddd353a03e5bf3b0f49d53e80a1a3606c86d6'),
    ('Fatima Sheikh', '9634512378', 'fatima@example.com', 3, '6dff47814e92e3a14c9f021d2d3ddd353a03e5bf3b0f49d53e80a1a3606c86d6'),
    ('Arjun Verma',   '9501234567', 'arjun@example.com', 1, '6dff47814e92e3a14c9f021d2d3ddd353a03e5bf3b0f49d53e80a1a3606c86d6');


-- ========================================================
-- STEP 7: Appointments
-- ========================================================

INSERT INTO appointments (patient_id, doctor_id, date, time) VALUES
    (1, 1, '2026-04-05', '10:00'),
    (2, 2, '2026-04-05', '11:30'),
    (3, 3, '2026-04-06', '09:15'),
    (4, 1, '2026-04-07', '14:00'),
    (5, 5, '2026-04-08', '16:45');


-- ========================================================
-- STEP 8: Bed Bookings (sample admitted patients)
-- ========================================================

INSERT INTO bed_bookings (patient_id, room_type, admission_date, status) VALUES
    (1, 'General',     '2026-04-03', 'admitted'),
    (3, 'Semi-Private','2026-04-04', 'admitted');

-- Reflect these 2 bookings in available beds (General: 80-1=79, Semi-Private: 18-1=17)
UPDATE beds SET available = 79 WHERE room_type = 'General';
UPDATE beds SET available = 17 WHERE room_type = 'Semi-Private';


-- ========================================================
-- STEP 9: Treatments
-- ========================================================

INSERT INTO treatments (name, description, base_price, insurance_coverage_pct) VALUES
    ('General Consultation', 'Basic doctor visit', 500.0, 100.0),
    ('Blood Test', 'Complete blood count', 800.0, 80.0),
    ('X-Ray Chest', 'Chest X-ray examination', 1200.0, 70.0),
    ('MRI Scan', 'Magnetic resonance imaging', 5000.0, 60.0),
    ('Ultrasound', 'Abdominal ultrasound', 1500.0, 75.0),
    ('ECG', 'Electrocardiogram', 600.0, 90.0),
    ('Dental Checkup', 'Routine dental examination', 400.0, 50.0);


-- ========================================================
-- STEP 10: Inventory
-- qty=0 → Out of Stock | qty<=30 → Low Stock | else → In Stock
-- ========================================================

INSERT INTO inventory (name, quantity, unit, status) VALUES
    ('Paracetamol 500mg',    250, 'tablets',  'In Stock'),
    ('Amoxicillin 250mg',     18, 'capsules', 'Low Stock'),
    ('Insulin (Regular)',      0, 'vials',    'Out of Stock'),
    ('Metformin 500mg',      120, 'tablets',  'In Stock'),
    ('Omeprazole 20mg',       90, 'capsules', 'In Stock'),
    ('Aspirin 75mg',          25, 'tablets',  'Low Stock'),
    ('IV Saline 500ml',       60, 'bags',     'In Stock'),
    ('Surgical Gloves (M)',  200, 'pairs',    'In Stock'),
    ('Surgical Masks',       500, 'units',    'In Stock'),
    ('Syringes 5ml',          12, 'units',    'Low Stock'),
    ('Betadine Solution',      0, 'bottles',  'Out of Stock'),
    ('Ringer Lactate 500ml',  45, 'bags',     'In Stock');


-- ========================================================
-- STEP 11: Admin Users
-- All passwords = Admin@123
-- SHA-256("Admin@123") = e86f78a8a3caf0b60d8e74e5942aa6d86dc150cd3c03338aef25b7d2d7e3acc7
-- ========================================================

INSERT INTO admin_users (username, email, password_hash) VALUES
    ('admin', 'admin@hospital.com', 'e86f78a8a3caf0b60d8e74e5942aa6d86dc150cd3c03338aef25b7d2d7e3acc7'),
    ('superadmin', 'super@hospital.com', 'e86f78a8a3caf0b60d8e74e5942aa6d86dc150cd3c03338aef25b7d2d7e3acc7');


-- ========================================================
-- STEP 12: Inventory Managers
-- All passwords = Admin@123
-- SHA-256("Admin@123") = e86f78a8a3caf0b60d8e74e5942aa6d86dc150cd3c03338aef25b7d2d7e3acc7
-- ========================================================

INSERT INTO inventory_managers (manager_id, password) VALUES
    ('admin',       'e86f78a8a3caf0b60d8e74e5942aa6d86dc150cd3c03338aef25b7d2d7e3acc7'),
    ('inventory1',  'e86f78a8a3caf0b60d8e74e5942aa6d86dc150cd3c03338aef25b7d2d7e3acc7');


-- ========================================================
-- STEP 13: Verification — should show row counts for all tables
-- ========================================================

SELECT 'patients'           AS table_name, COUNT(*) AS rows FROM patients
UNION ALL
SELECT 'doctors',                           COUNT(*)         FROM doctors
UNION ALL
SELECT 'appointments',                      COUNT(*)         FROM appointments
UNION ALL
SELECT 'visits',                            COUNT(*)         FROM visits
UNION ALL
SELECT 'bed_bookings',                      COUNT(*)         FROM bed_bookings
UNION ALL
SELECT 'inventory',                         COUNT(*)         FROM inventory
UNION ALL
SELECT 'inventory_managers',                COUNT(*)         FROM inventory_managers
UNION ALL
SELECT 'admin_users',                       COUNT(*)         FROM admin_users
UNION ALL
SELECT 'beds',                              COUNT(*)         FROM beds;
