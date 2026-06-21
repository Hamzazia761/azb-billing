from flask import Flask, request, jsonify, Response, send_from_directory, session
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import uuid
import csv
import io
import functools
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / 'billing.db'

app = Flask(__name__)
app.secret_key = 'azb-colony-secret-2026-xk92'
CORS(app, supports_credentials=True)


def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(
        '''
        CREATE TABLE IF NOT EXISTS records (
            id TEXT PRIMARY KEY,
            resident_id TEXT,
            serial INTEGER,
            name TEXT NOT NULL,
            street TEXT NOT NULL,
            meter_no TEXT,
            phase TEXT,
            connection_date TEXT,
            reading_date TEXT,
            issue_date TEXT,
            due_date TEXT,
            previous_bill REAL DEFAULT 0,
            current_bill REAL DEFAULT 0,
            previous_reading REAL DEFAULT 0,
            present_reading REAL DEFAULT 0,
            units_consumed REAL DEFAULT 0,
            unit_rate REAL DEFAULT 0,
            total_amount REAL DEFAULT 0,
            created_at TEXT
        )
        '''
    )
    conn.commit()
    existing = [r['name'] for r in conn.execute("PRAGMA table_info(records)").fetchall()]
    add_columns = [
        ("resident_id", "TEXT"),
        ("serial", "INTEGER"),
        ("previous_reading", "REAL DEFAULT 0"),
        ("present_reading", "REAL DEFAULT 0"),
        ("units_consumed", "REAL DEFAULT 0"),
        ("unit_rate", "REAL DEFAULT 0"),
        ("line_losses", "REAL DEFAULT 0"),
        ("arrears", "REAL DEFAULT 0"),
        ("other_charges", "REAL DEFAULT 0"),
        ("after_due_charges", "REAL DEFAULT 0"),
        ("payable_after_due", "REAL DEFAULT 0"),
        ("total_amount", "REAL DEFAULT 0"),
        ("paid", "INTEGER DEFAULT 0"),
        ("paid_at", "TEXT"),
        ("cleared", "INTEGER DEFAULT 0"),
        ("amount_paid", "REAL DEFAULT 0"),
    ]
    for col, spec in add_columns:
        if col not in existing:
            cur.execute(f'ALTER TABLE records ADD COLUMN {col} {spec}')
    conn.commit()
    cur.execute('UPDATE records SET resident_id = id WHERE resident_id IS NULL')
    conn.commit()
    cur.execute('SELECT COALESCE(MAX(serial), 0) as mx FROM records')
    row = cur.fetchone()
    max_serial = row['mx'] if row and row['mx'] is not None else 0
    to_fill = conn.execute('SELECT id FROM records WHERE serial IS NULL ORDER BY created_at ASC').fetchall()
    if to_fill:
        for i, r in enumerate(to_fill, start=1):
            cur.execute('UPDATE records SET serial = ? WHERE id = ?', (max_serial + i, r['id']))
        conn.commit()

    # users table
    cur.execute(
        '''
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT
        )
        '''
    )
    conn.commit()

    # seed admin account
    cur.execute('SELECT id FROM users WHERE username = ?', ('Hamza',))
    if not cur.fetchone():
        cur.execute(
            'INSERT INTO users (id, username, password_hash, role, created_at) VALUES (?,?,?,?,?)',
            (str(uuid.uuid4()), 'Hamza', generate_password_hash('123'), 'admin', datetime.utcnow().isoformat()),
        )
        conn.commit()

    conn.close()


# ── Auth decorators ───────────────────────────────────────────────────────────

def login_required(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'unauthorized'}), 401
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return jsonify({'error': 'unauthorized'}), 401
        if session.get('role') != 'admin':
            return jsonify({'error': 'forbidden'}), 403
        return f(*args, **kwargs)
    return decorated


# ── Static files ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return send_from_directory(BASE_DIR, 'login.html')


@app.route('/<path:filename>')
def static_files(filename):
    return send_from_directory(BASE_DIR, filename)


# ── Auth endpoints ────────────────────────────────────────────────────────────

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(force=True)
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = cur.fetchone()
    conn.close()

    if not user or not check_password_hash(user['password_hash'], password):
        return jsonify({'error': 'Invalid username or password'}), 401

    session.permanent = True
    session['user_id'] = user['id']
    session['username'] = user['username']
    session['role'] = user['role']

    return jsonify({'username': user['username'], 'role': user['role']})


@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'ok': True})


@app.route('/api/me', methods=['GET'])
def me():
    if 'user_id' not in session:
        return jsonify({'error': 'unauthorized'}), 401
    return jsonify({'id': session['user_id'], 'username': session['username'], 'role': session['role']})


# ── User management (admin only) ──────────────────────────────────────────────

@app.route('/api/users', methods=['GET'])
@admin_required
def list_users():
    conn = get_db_connection()
    rows = conn.execute('SELECT id, username, role, created_at FROM users ORDER BY created_at').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/users', methods=['POST'])
@admin_required
def create_user():
    data = request.get_json(force=True)
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    role = data.get('role', 'user')

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400
    if role not in ('admin', 'user'):
        role = 'user'

    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute(
            'INSERT INTO users (id, username, password_hash, role, created_at) VALUES (?,?,?,?,?)',
            (str(uuid.uuid4()), username, generate_password_hash(password), role, datetime.utcnow().isoformat()),
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({'error': 'Username already exists'}), 409
    conn.close()
    return jsonify({'ok': True}), 201


@app.route('/api/users/<user_id>/password', methods=['PUT'])
@login_required
def change_password(user_id):
    data = request.get_json(force=True)
    new_password = data.get('new_password') or ''
    old_password = data.get('old_password') or ''

    if not new_password:
        return jsonify({'error': 'New password is required'}), 400

    is_own   = user_id == session.get('user_id')
    is_admin = session.get('role') == 'admin'

    if not is_own and not is_admin:
        return jsonify({'error': 'Forbidden'}), 403

    conn = get_db_connection()
    cur  = conn.cursor()
    cur.execute('SELECT * FROM users WHERE id = ?', (user_id,))
    user = cur.fetchone()
    if not user:
        conn.close()
        return jsonify({'error': 'User not found'}), 404

    # Changing own account always requires the current password
    if is_own:
        if not old_password or not check_password_hash(user['password_hash'], old_password):
            conn.close()
            return jsonify({'error': 'Current password is incorrect'}), 400

    cur.execute('UPDATE users SET password_hash = ? WHERE id = ?',
                (generate_password_hash(new_password), user_id))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/users/<user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    if user_id == session.get('user_id'):
        return jsonify({'error': 'You cannot delete your own account'}), 400
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('DELETE FROM users WHERE id = ?', (user_id,))
    conn.commit()
    deleted = cur.rowcount
    conn.close()
    if deleted == 0:
        return jsonify({'error': 'not found'}), 404
    return jsonify({'ok': True})


# ── Records API ───────────────────────────────────────────────────────────────

@app.route('/api/records/<record_id>/pay', methods=['PUT'])
@login_required
def pay_record(record_id):
    data = request.get_json(force=True) or {}
    payment = float(data.get('amount_paid') or 0)
    if payment <= 0:
        return jsonify({'error': 'Payment amount must be greater than 0'}), 400

    conn = get_db_connection()
    cur  = conn.cursor()
    cur.execute('SELECT * FROM records WHERE id = ?', (record_id,))
    record = cur.fetchone()
    if not record:
        conn.close()
        return jsonify({'error': 'not found'}), 404

    now          = datetime.utcnow().isoformat()
    new_total    = round((record['amount_paid'] or 0) + payment, 2)
    full_amount  = max(record['payable_after_due'] or 0, record['current_bill'] or 0)
    fully_paid   = new_total >= full_amount

    cur.execute(
        'UPDATE records SET amount_paid = ?, paid = ?, paid_at = ? WHERE id = ?',
        (new_total, 1 if fully_paid else 0, now if fully_paid else record['paid_at'], record_id),
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'amount_paid': new_total, 'paid': fully_paid, 'paid_at': now if fully_paid else record['paid_at']})


@app.route('/api/records/<record_id>/pay', methods=['DELETE'])
@admin_required
def unpay_record(record_id):
    conn = get_db_connection()
    cur  = conn.cursor()
    cur.execute('UPDATE records SET paid = 0, paid_at = NULL, cleared = 0, amount_paid = 0 WHERE id = ?', (record_id,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


@app.route('/api/records/<record_id>/clear', methods=['PUT'])
@admin_required
def clear_record(record_id):
    conn = get_db_connection()
    cur  = conn.cursor()
    cur.execute('SELECT * FROM records WHERE id = ?', (record_id,))
    record = cur.fetchone()
    if not record:
        conn.close()
        return jsonify({'error': 'not found'}), 404
    now         = datetime.utcnow().isoformat()
    full_amount = max(record['payable_after_due'] or 0, record['current_bill'] or 0)
    cur.execute(
        'UPDATE records SET paid = 1, paid_at = ?, cleared = 1, amount_paid = ? WHERE id = ?',
        (now, full_amount, record_id),
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'amount_paid': full_amount})


@app.route('/api/records', methods=['POST'])
@admin_required
def create_record():
    data = request.get_json(force=True)
    if not data:
        return jsonify({'error': 'invalid json'}), 400

    now = datetime.utcnow().isoformat()
    record_id = data.get('id') or str(uuid.uuid4())
    name = data.get('name')
    if not name:
        return jsonify({'error': 'name required'}), 400
    street = data.get('street') or ''
    resident_id = data.get('residentId') or record_id

    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT serial FROM records WHERE id = ?', (record_id,))
    existing = cur.fetchone()
    if existing and existing['serial'] is not None:
        serial_val = existing['serial']
    else:
        cur.execute('SELECT COALESCE(MAX(serial), 0) + 1 as next FROM records')
        nxt = cur.fetchone()
        serial_val = nxt['next'] if nxt and nxt['next'] is not None else 1

    prev_reading      = float(data.get('previousReading') or 0)
    pres_reading      = float(data.get('presentReading') or 0)
    units             = pres_reading - prev_reading
    unit_rate         = float(data.get('unitRate') or 0)
    line_losses       = float(data.get('lineLosses') or 0)
    arrears           = float(data.get('arrears') or 0)
    other_charges     = float(data.get('otherCharges') or 0)
    after_due_charges = float(data.get('afterDueCharges') or 0)
    current_bill      = round((unit_rate * units) + line_losses + arrears + other_charges, 2)
    payable_after_due = round(current_bill + after_due_charges, 2)

    cur.execute(
        '''INSERT OR REPLACE INTO records (
             id, resident_id, serial, name, street, meter_no, phase, connection_date,
             reading_date, issue_date, due_date, previous_bill,
             previous_reading, present_reading, units_consumed, unit_rate,
             line_losses, arrears, other_charges, after_due_charges,
             current_bill, payable_after_due, total_amount, created_at
           ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
        (
            record_id, resident_id, serial_val, name, street,
            data.get('meterNo'), data.get('phase'), data.get('connectionDate'),
            data.get('readingDate'), data.get('issueDate'), data.get('dueDate'),
            float(data.get('previousBill') or 0),
            prev_reading, pres_reading, units, unit_rate,
            line_losses, arrears, other_charges, after_due_charges,
            current_bill, payable_after_due, payable_after_due,
            data.get('createdAt') or now,
        ),
    )
    conn.commit()
    conn.close()

    return jsonify({'id': record_id, 'serial': serial_val}), 201


@app.route('/api/records/<record_id>', methods=['DELETE'])
@login_required
def delete_record(record_id):
    cascade = request.args.get('cascade', 'false').lower() == 'true'
    conn = get_db_connection()
    cur = conn.cursor()
    if cascade:
        cur.execute('DELETE FROM records WHERE resident_id = ?', (record_id,))
    else:
        cur.execute('DELETE FROM records WHERE id = ?', (record_id,))
    conn.commit()
    deleted = cur.rowcount
    conn.close()
    if deleted == 0:
        return jsonify({'error': 'not found'}), 404
    return jsonify({'deleted': deleted}), 200


@app.route('/api/records/<record_id>', methods=['GET'])
@login_required
def get_record(record_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT * FROM records WHERE id = ?', (record_id,))
    row = cur.fetchone()
    conn.close()
    if row is None:
        return jsonify({'error': 'not found'}), 404
    return jsonify(dict(row))


@app.route('/api/records', methods=['GET'])
@login_required
def list_records():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT * FROM records ORDER BY created_at DESC')
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@app.route('/api/records/search', methods=['GET'])
@login_required
def search_records():
    serial = request.args.get('serial')
    name = (request.args.get('name') or '').strip()

    conn = get_db_connection()
    cur = conn.cursor()
    resident_ids = []

    if serial is not None and str(serial).strip() != '':
        try:
            serial_val = int(serial)
            cur.execute('SELECT resident_id FROM records WHERE serial = ? LIMIT 1', (serial_val,))
            row = cur.fetchone()
            if row and row['resident_id']:
                resident_ids = [row['resident_id']]
        except ValueError:
            pass
    elif name:
        cur.execute(
            'SELECT DISTINCT resident_id FROM records WHERE LOWER(name) LIKE ?',
            (f"%{name.lower()}%",)
        )
        resident_ids = [r['resident_id'] for r in cur.fetchall() if r['resident_id']]

    if not resident_ids:
        conn.close()
        return jsonify([])

    placeholders = ','.join('?' * len(resident_ids))
    cur.execute(
        f'SELECT * FROM records WHERE resident_id IN ({placeholders}) ORDER BY resident_id, created_at ASC',
        resident_ids,
    )
    rows = cur.fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@app.route('/api/export.csv', methods=['GET'])
@login_required
def export_csv():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('SELECT * FROM records ORDER BY created_at DESC')
    rows = cur.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Serial', 'Name', 'Street', 'Meter No', 'Phase', 'Connection Date', 'Reading Date', 'Issue Date', 'Due Date', 'Previous Reading', 'Present Reading', 'Units Consumed', 'Unit Rate', 'Previous Bill', 'Current Bill', 'Difference', 'Total Amount', 'Created At'])
    for r in rows:
        prev = r['previous_bill'] or 0
        curr = r['current_bill'] or 0
        diff = curr - prev
        writer.writerow([
            r['serial'] or '',
            r['name'],
            r['street'],
            r['meter_no'],
            r['phase'],
            r['connection_date'],
            r['reading_date'],
            r['issue_date'],
            r['due_date'],
            r['previous_reading'] or '',
            r['present_reading'] or '',
            r['units_consumed'] or diff,
            r['unit_rate'] or '',
            prev,
            curr,
            diff,
            r['total_amount'] or '',
            r['created_at'],
        ])

    return Response(
        output.getvalue(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=resident-billing-export.csv'},
    )


if __name__ == '__main__':
    init_db()
    print('Starting server on http://127.0.0.1:5000')
    app.run(host='127.0.0.1', port=5000, debug=True)
