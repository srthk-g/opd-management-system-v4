#!/bin/bash
# Database initialization wrapper
cd "$(dirname "$0")"

# Try different Python executables
for python in python python3 /c/Program\ Files/Python3*/python.exe ~/.pyenv/versions/*/bin/python; do
    if command -v "$python" &> /dev/null || [ -x "$python" ]; then
        echo "Using Python: $python"
        "$python" setup_db.py
        exit $?
    fi
done

echo "ERROR: Python not found in PATH."
echo "Please run the database setup manually:"
echo "  sqlite3 hospital.db < hospital_setup.sql"
echo "  OR"
echo "  python3 init_db.py"
exit 1
