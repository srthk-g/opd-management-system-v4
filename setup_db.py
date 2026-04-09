#!/usr/bin/env python3
import sqlite3
import os

DB_PATH = "hospital.db"

# Remove old database if exists
if os.path.exists(DB_PATH):
    os.remove(DB_PATH)
    print(f"Removed old {DB_PATH}")

# Read SQL script
with open('hospital_setup.sql', 'r') as f:
    sql_script = f.read()

# Execute script
conn = sqlite3.connect(DB_PATH)
conn.executescript(sql_script)
conn.close()

print(f"Database {DB_PATH} initialized successfully!")
