import sqlite3
from app import app, DB_PATH

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row
cur = conn.execute('SELECT id, doctor_id, name FROM doctors LIMIT 5')
rows = cur.fetchall()
print('doctors:', [dict(r) for r in rows])
if not rows:
    raise SystemExit('No doctors found')

with app.test_client() as c:
    with c.session_transaction() as sess:
        sess['doctor_id'] = rows[0]['id']
    rv = c.get('/doctor/dashboard')
    print('status', rv.status_code)
    print(rv.data.decode('utf-8')[:2000])
