from flask import Flask, request, redirect, url_for, flash, render_template_string
import sqlite3
from datetime import datetime
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key"
DB_PATH = Path(__file__).with_name("parking.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS parking_slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_number TEXT NOT NULL UNIQUE,
    vehicle_type TEXT NOT NULL DEFAULT 'Any',
    is_occupied INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS parking_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number TEXT NOT NULL,
    owner_name TEXT NOT NULL,
    phone TEXT,
    vehicle_type TEXT NOT NULL,
    slot_id INTEGER NOT NULL,
    entry_time TEXT NOT NULL,
    exit_time TEXT,
    amount_paid REAL NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Parked',
    FOREIGN KEY(slot_id) REFERENCES parking_slots(id)
);
"""

def connect_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with connect_db() as db:
        db.executescript(SCHEMA)
        count = db.execute("SELECT COUNT(*) FROM parking_slots").fetchone()[0]
        if count == 0:
            for i in range(1, 21):
                db.execute(
                    "INSERT INTO parking_slots(slot_number, vehicle_type) VALUES (?, ?)",
                    (f"A{i:02d}", "Any")
                )

PAGE = """
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Parking Management System</title>
<style>
:root{--navy:#12304a;--blue:#1769aa;--green:#21865b;--bg:#f3f6f9;--text:#1d2935}
*{box-sizing:border-box}body{margin:0;background:var(--bg);font:15px Arial,sans-serif;color:var(--text)}
header{background:var(--navy);color:white;padding:22px max(5%,calc((100% - 1150px)/2))}
header h1{margin:0 0 6px;font-size:24px}header p{margin:0;color:#d7e5ef}
nav{background:white;padding:12px max(5%,calc((100% - 1150px)/2));box-shadow:0 2px 8px #0000000d}
nav a{color:var(--navy);text-decoration:none;margin-right:20px;font-weight:bold}
main{max-width:1150px;margin:26px auto;padding:0 18px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px;margin-bottom:22px}
.card,.panel{background:white;border-radius:10px;padding:18px;box-shadow:0 2px 10px #19334d0c}
.card small{color:#667788}.card strong{display:block;font-size:28px;margin-top:8px;color:var(--navy)}
.panel{margin-bottom:20px}.panel h2{margin:0 0 16px;font-size:19px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
label{display:block;font-weight:bold;font-size:13px;margin-bottom:5px}
input,select{width:100%;padding:10px;border:1px solid #ccd5dd;border-radius:6px;background:white}
button,.btn{border:0;background:var(--blue);color:white;padding:10px 15px;border-radius:6px;cursor:pointer;text-decoration:none;display:inline-block;font-weight:bold}
button:hover,.btn:hover{filter:brightness(.92)}.green{background:var(--green)}.danger{background:#b83a3a}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:11px 9px;border-bottom:1px solid #e8edf1}th{background:#f7f9fb;color:#455666}
.badge{padding:4px 8px;border-radius:20px;background:#e1f4e9;color:#176b42;font-size:12px}
.badge.out{background:#edf0f3;color:#5a6570}.flash{padding:11px 14px;background:#fff4d6;border-radius:7px;margin-bottom:14px}
.actions{display:flex;gap:7px;align-items:center;flex-wrap:wrap}.actions form{margin:0}
.muted{color:#71808d}.empty{padding:18px;text-align:center;color:#71808d}
@media(max-width:650px){nav a{display:inline-block;margin:5px 12px 5px 0}table{display:block;overflow-x:auto}}
</style>
</head>
<body>
<header><h1>Smart Parking Management System</h1><p>Vehicle registration, parking allocation and payment tracking</p></header>
<nav>
<a href="{{ url_for('dashboard') }}">Dashboard</a>
<a href="{{ url_for('park_vehicle') }}">Park Vehicle</a>
<a href="{{ url_for('records') }}">Parking Records</a>
<a href="{{ url_for('slots') }}">Parking Slots</a>
</nav>
<main>
{% with messages = get_flashed_messages() %}{% for message in messages %}<div class="flash">{{ message }}</div>{% endfor %}{% endwith %}
{{ content|safe }}
</main>
</body></html>
"""

DASHBOARD = """
<div class="cards">
<div class="card"><small>Total parking slots</small><strong>{{ total }}</strong></div>
<div class="card"><small>Occupied slots</small><strong>{{ occupied }}</strong></div>
<div class="card"><small>Available slots</small><strong>{{ available }}</strong></div>
<div class="card"><small>Vehicles currently parked</small><strong>{{ parked }}</strong></div>
<div class="card"><small>Total revenue (KES)</small><strong>{{ '%.2f'|format(revenue) }}</strong></div>
</div>
<div class="panel"><h2>Current parking activity</h2>
{% if active %}
<table><tr><th>Plate number</th><th>Owner</th><th>Slot</th><th>Entry time</th><th>Status</th></tr>
{% for r in active %}<tr><td>{{ r.plate_number }}</td><td>{{ r.owner_name }}</td><td>{{ r.slot_number }}</td><td>{{ r.entry_time }}</td><td><span class="badge">Parked</span></td></tr>{% endfor %}
</table>{% else %}<div class="empty">No vehicles are currently parked.</div>{% endif %}
</div>
"""

PARK_FORM = """
<div class="panel"><h2>Register and park a vehicle</h2>
{% if available_slots == 0 %}<p class="muted">There are currently no available parking slots.</p>{% else %}
<form method="post">
<div class="grid">
<div><label>Vehicle registration number *</label><input name="plate_number" required placeholder="e.g. KDA 123A"></div>
<div><label>Vehicle owner's name *</label><input name="owner_name" required></div>
<div><label>Phone number</label><input name="phone" placeholder="e.g. 07XXXXXXXX"></div>
<div><label>Vehicle type *</label><select name="vehicle_type" required><option value="Car">Car</option><option value="Motorcycle">Motorcycle</option><option value="Van">Van</option><option value="Truck">Truck</option><option value="Other">Other</option></select></div>
<div><label>Parking slot *</label><select name="slot_id" required>{% for s in slots %}<option value="{{ s.id }}">{{ s.slot_number }}</option>{% endfor %}</select></div>
</div><p><button type="submit">Register vehicle and allocate slot</button></p>
</form>{% endif %}</div>
"""

RECORDS = """
<div class="panel"><h2>Parking records</h2>
<form method="get" class="grid" style="margin-bottom:15px">
<div><label>Search registration or owner</label><input name="q" value="{{ q }}" placeholder="Search..."></div>
<div style="align-self:end"><button type="submit">Search</button> <a class="btn" href="{{ url_for('records') }}">Clear</a></div>
</form>
{% if rows %}<table><tr><th>Plate</th><th>Owner</th><th>Type</th><th>Slot</th><th>Entry</th><th>Exit</th><th>Fee (KES)</th><th>Status / Action</th></tr>
{% for r in rows %}<tr>
<td>{{ r.plate_number }}</td><td>{{ r.owner_name }}</td><td>{{ r.vehicle_type }}</td><td>{{ r.slot_number }}</td><td>{{ r.entry_time }}</td><td>{{ r.exit_time or '-' }}</td><td>{{ '%.2f'|format(r.amount_paid) }}</td>
<td>{% if r.status == 'Parked' %}<form method="post" action="{{ url_for('checkout', record_id=r.id) }}" class="actions"><input type="number" name="amount_paid" min="0" step="0.01" required placeholder="Fee" style="width:95px"><button class="green" type="submit">Check out</button></form>{% else %}<span class="badge out">Completed</span>{% endif %}</td>
</tr>{% endfor %}</table>{% else %}<div class="empty">No matching parking records.</div>{% endif %}
</div>
"""

SLOTS = """
<div class="panel"><h2>Parking slot status</h2>
<table><tr><th>Slot</th><th>Allowed vehicle type</th><th>Status</th></tr>
{% for s in slots %}<tr><td>{{ s.slot_number }}</td><td>{{ s.vehicle_type }}</td><td>{% if s.is_occupied %}<span class="badge out">Occupied</span>{% else %}<span class="badge">Available</span>{% endif %}</td></tr>{% endfor %}
</table></div>
"""

def page(content, **context):
    return render_template_string(PAGE, content=render_template_string(content, **context))

@app.route("/")
def dashboard():
    with connect_db() as db:
        total = db.execute("SELECT COUNT(*) FROM parking_slots").fetchone()[0]
        occupied = db.execute("SELECT COUNT(*) FROM parking_slots WHERE is_occupied=1").fetchone()[0]
        active = db.execute("""SELECT r.*, s.slot_number FROM parking_records r
            JOIN parking_slots s ON s.id=r.slot_id WHERE r.status='Parked' ORDER BY r.id DESC""").fetchall()
        revenue = db.execute("SELECT COALESCE(SUM(amount_paid),0) FROM parking_records").fetchone()[0]
    return page(DASHBOARD, total=total, occupied=occupied, available=total-occupied,
                parked=len(active), revenue=revenue, active=active)

@app.route("/park", methods=["GET", "POST"])
def park_vehicle():
    with connect_db() as db:
        if request.method == "POST":
            plate = request.form["plate_number"].strip().upper()
            owner = request.form["owner_name"].strip()
            phone = request.form.get("phone", "").strip()
            vehicle_type = request.form["vehicle_type"]
            slot_id = request.form["slot_id"]
            if db.execute("SELECT 1 FROM parking_records WHERE plate_number=? AND status='Parked'", (plate,)).fetchone():
                flash("This vehicle is already recorded as parked.")
                return redirect(url_for("park_vehicle"))
            slot = db.execute("SELECT * FROM parking_slots WHERE id=?", (slot_id,)).fetchone()
            if not slot or slot["is_occupied"]:
                flash("That parking slot is no longer available. Please select another.")
                return redirect(url_for("park_vehicle"))
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            db.execute("""INSERT INTO parking_records
                (plate_number,owner_name,phone,vehicle_type,slot_id,entry_time)
                VALUES (?,?,?,?,?,?)""", (plate, owner, phone, vehicle_type, slot_id, now))
            db.execute("UPDATE parking_slots SET is_occupied=1 WHERE id=?", (slot_id,))
            db.commit()
            flash(f"Vehicle {plate} registered successfully in slot {slot['slot_number']}.")
            return redirect(url_for("dashboard"))
        slots = db.execute("SELECT * FROM parking_slots WHERE is_occupied=0 ORDER BY slot_number").fetchall()
    return page(PARK_FORM, slots=slots, available_slots=len(slots))

@app.route("/records")
def records():
    q = request.args.get("q", "").strip()
    with connect_db() as db:
        rows = db.execute("""SELECT r.*, s.slot_number FROM parking_records r
            JOIN parking_slots s ON s.id=r.slot_id
            WHERE r.plate_number LIKE ? OR r.owner_name LIKE ?
            ORDER BY r.id DESC""", (f"%{q}%", f"%{q}%")).fetchall()
    return page(RECORDS, rows=rows, q=q)

@app.route("/checkout/<int:record_id>", methods=["POST"])
def checkout(record_id):
    try:
        amount = float(request.form["amount_paid"])
        if amount < 0:
            raise ValueError
    except (ValueError, TypeError):
        flash("Enter a valid non-negative parking fee.")
        return redirect(url_for("records"))
    with connect_db() as db:
        record = db.execute("SELECT * FROM parking_records WHERE id=? AND status='Parked'", (record_id,)).fetchone()
        if not record:
            flash("Parking record not found or already checked out.")
            return redirect(url_for("records"))
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute("""UPDATE parking_records SET exit_time=?, amount_paid=?, status='Completed'
            WHERE id=?""", (now, amount, record_id))
        db.execute("UPDATE parking_slots SET is_occupied=0 WHERE id=?", (record["slot_id"],))
        db.commit()
    flash(f"Vehicle checked out. Payment of KES {amount:.2f} recorded.")
    return redirect(url_for("records"))

@app.route("/slots")
def slots():
    with connect_db() as db:
        rows = db.execute("SELECT * FROM parking_slots ORDER BY slot_number").fetchall()
    return page(SLOTS, slots=rows)

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
