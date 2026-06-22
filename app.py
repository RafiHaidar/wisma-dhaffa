import sqlite3, os, uuid
from flask import Flask, request, jsonify, send_from_directory
from datetime import datetime, date

app = Flask(__name__, static_folder='static', static_url_path='')
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED = {'png','jpg','jpeg','gif','pdf','webp'}
DB = 'wisma.db'

# ── DB helpers ────────────────────────────────────────────────────────
def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c

def rows(cur): return [dict(r) for r in cur]

def init_db():
    c = db()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS rooms (
        id        TEXT PRIMARY KEY,
        num       TEXT NOT NULL UNIQUE,
        type      TEXT NOT NULL DEFAULT 'Standar',
        price     INTEGER NOT NULL,
        floor     INTEGER NOT NULL DEFAULT 1,
        facilities TEXT DEFAULT '',
        status    TEXT NOT NULL DEFAULT 'kosong',
        created_at TEXT DEFAULT (datetime('now','localtime'))
    );
    CREATE TABLE IF NOT EXISTS tenants (
        id        TEXT PRIMARY KEY,
        name      TEXT NOT NULL,
        phone     TEXT DEFAULT '',
        nik       TEXT DEFAULT '',
        room_id   TEXT NOT NULL,
        checkin   TEXT NOT NULL,
        duration  INTEGER NOT NULL DEFAULT 1,
        notes     TEXT DEFAULT '',
        av_color  TEXT DEFAULT 'av-teal',
        active    INTEGER DEFAULT 1,
        created_at TEXT DEFAULT (datetime('now','localtime')),
        FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE RESTRICT
    );
    CREATE TABLE IF NOT EXISTS bills (
        id           TEXT PRIMARY KEY,
        tenant_id    TEXT NOT NULL,
        type         TEXT NOT NULL DEFAULT 'Sewa bulanan',
        amount       INTEGER NOT NULL,
        amount_paid  INTEGER NOT NULL DEFAULT 0,
        month_label  TEXT NOT NULL,
        due_date     TEXT NOT NULL,
        status       TEXT NOT NULL DEFAULT 'belum bayar',
        paid_at      TEXT,
        proof_file   TEXT,
        notes        TEXT DEFAULT '',
        created_at   TEXT DEFAULT (datetime('now','localtime')),
        FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS angsuran (
        id        TEXT PRIMARY KEY,
        bill_id   TEXT NOT NULL,
        amount    INTEGER NOT NULL,
        paid_at   TEXT NOT NULL,
        notes     TEXT DEFAULT '',
        proof_file TEXT,
        created_at TEXT DEFAULT (datetime('now','localtime')),
        FOREIGN KEY (bill_id) REFERENCES bills(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS expenses (
        id           TEXT PRIMARY KEY,
        description  TEXT NOT NULL,
        amount       INTEGER NOT NULL,
        expense_date TEXT NOT NULL,
        category     TEXT DEFAULT 'Operasional',
        created_at   TEXT DEFAULT (datetime('now','localtime'))
    );
    """)
    # seed if empty
    if c.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
        c.executemany("INSERT INTO rooms(id,num,type,price,floor,facilities,status) VALUES(?,?,?,?,?,?,?)", [
            ('room-101','101','Standar',1200000,1,'AC, WiFi','terisi'),
            ('room-102','102','Standar',1200000,1,'AC, WiFi','terisi'),
            ('room-103','103','Deluxe', 1800000,1,'AC, WiFi, TV, KM Dalam','terisi'),
            ('room-201','201','Deluxe', 1800000,2,'AC, WiFi, TV','kosong'),
            ('room-202','202','VIP',    2500000,2,'AC, WiFi, TV, Kulkas, Dapur','kosong'),
            ('room-203','203','Standar',1200000,2,'AC, WiFi','terisi'),
        ])
        c.executemany("INSERT INTO tenants(id,name,phone,nik,room_id,checkin,duration,notes,av_color) VALUES(?,?,?,?,?,?,?,?,?)", [
            ('t-001','Budi Santoso','0812-3456-7890','3271010101010001','room-101','2026-05-08',2,'Karyawan swasta','av-teal'),
            ('t-002','Siti Rahayu', '0813-9876-5432','3271020202020002','room-102','2026-06-03',3,'Mahasiswi UGM', 'av-blue'),
            ('t-003','Agus Wijaya', '0857-1234-0000','3271030303030003','room-103','2026-04-03',3,'',             'av-amber'),
            ('t-004','Dewi Lestari','0878-5555-4444','3271040404040004','room-203','2026-06-17',6,'PNS',          'av-purple'),
        ])
        today = date.today().isoformat()
        c.executemany("INSERT INTO bills(id,tenant_id,type,amount,amount_paid,month_label,due_date,status,paid_at) VALUES(?,?,?,?,?,?,?,?,?)", [
            ('b-001','t-001','Sewa bulanan',1200000,1200000,'Jun 2026','2026-06-27','lunas',today),
            ('b-002','t-001','Listrik',      145000, 80000,'Jun 2026','2026-06-27','angsur',None),
            ('b-003','t-002','Sewa bulanan',1200000,1200000,'Jun 2026','2026-06-27','lunas',today),
            ('b-004','t-002','Listrik',      130000,      0,'Jun 2026','2026-06-27','belum bayar',None),
            ('b-005','t-003','Sewa bulanan',1800000,      0,'Jun 2026','2026-06-25','belum bayar',None),
            ('b-006','t-004','Sewa bulanan',1200000,      0,'Jun 2026','2026-06-30','belum bayar',None),
        ])
        c.execute("INSERT INTO angsuran(id,bill_id,amount,paid_at,notes) VALUES(?,?,?,?,?)",
            ('ang-001','b-002',80000,today,'Bayar sebagian'))
        c.executemany("INSERT INTO expenses(id,description,amount,expense_date,category) VALUES(?,?,?,?,?)", [
            ('e-001','Tagihan Listrik PLN',   800000,'2026-06-20','Utilitas'),
            ('e-002','Perbaikan kran kamar 101',150000,'2026-06-15','Perawatan'),
            ('e-003','Bayar PDAM',             300000,'2026-06-12','Utilitas'),
            ('e-004','Cat tembok lorong',       250000,'2026-06-07','Renovasi'),
        ])
    c.commit(); c.close()

# ── ROOMS ─────────────────────────────────────────────────────────────
@app.route('/api/rooms', methods=['GET'])
def get_rooms():
    c = db()
    r = rows(c.execute("SELECT * FROM rooms ORDER BY CAST(num AS INTEGER), num"))
    c.close(); return jsonify(r)

@app.route('/api/rooms', methods=['POST'])
def create_room():
    d = request.json or {}
    if not d.get('num') or not d.get('price'):
        return jsonify({'error':'Nomor kamar dan harga wajib diisi'}), 400
    c = db()
    if c.execute("SELECT 1 FROM rooms WHERE num=?", (d['num'],)).fetchone():
        c.close(); return jsonify({'error':f"Kamar {d['num']} sudah ada"}), 400
    rid = 'room-' + uuid.uuid4().hex[:8]
    c.execute("INSERT INTO rooms(id,num,type,price,floor,facilities,status) VALUES(?,?,?,?,?,?,?)",
        (rid, d['num'], d.get('type','Standar'), int(d['price']),
         int(d.get('floor',1)), d.get('facilities',''), 'kosong'))
    c.commit(); c.close()
    return jsonify({'id':rid,'message':'Kamar berhasil ditambahkan'})

@app.route('/api/rooms/<rid>', methods=['PUT'])
def update_room(rid):
    d = request.json or {}
    c = db()
    if c.execute("SELECT 1 FROM rooms WHERE num=? AND id!=?", (d.get('num',''), rid)).fetchone():
        c.close(); return jsonify({'error':f"Nomor {d['num']} sudah digunakan"}), 400
    c.execute("UPDATE rooms SET num=?,type=?,price=?,floor=?,facilities=? WHERE id=?",
        (d['num'], d.get('type','Standar'), int(d['price']),
         int(d.get('floor',1)), d.get('facilities',''), rid))
    c.commit(); c.close()
    return jsonify({'message':'Kamar diperbarui'})

@app.route('/api/rooms/<rid>', methods=['DELETE'])
def delete_room(rid):
    c = db()
    if c.execute("SELECT 1 FROM tenants WHERE room_id=? AND active=1", (rid,)).fetchone():
        c.close(); return jsonify({'error':'Kamar masih dihuni'}), 400
    c.execute("DELETE FROM rooms WHERE id=?", (rid,))
    c.commit(); c.close()
    return jsonify({'message':'Kamar dihapus'})

# ── TENANTS ───────────────────────────────────────────────────────────
@app.route('/api/tenants', methods=['GET'])
def get_tenants():
    c = db()
    r = rows(c.execute("""
        SELECT t.*, r.num as room_num, r.type as room_type, r.price as room_price
        FROM tenants t LEFT JOIN rooms r ON t.room_id=r.id
        WHERE t.active=1 ORDER BY t.name"""))
    c.close(); return jsonify(r)

@app.route('/api/tenants', methods=['POST'])
def create_tenant():
    d = request.json or {}
    if not d.get('name') or not d.get('room_id') or not d.get('checkin'):
        return jsonify({'error':'Nama, kamar, dan tanggal masuk wajib diisi'}), 400
    c = db()
    room = c.execute("SELECT * FROM rooms WHERE id=?", (d['room_id'],)).fetchone()
    if not room: c.close(); return jsonify({'error':'Kamar tidak ditemukan'}), 404
    if room['status'] == 'terisi': c.close(); return jsonify({'error':'Kamar sudah terisi'}), 400
    colors = ['av-teal','av-blue','av-amber','av-purple','av-coral','av-green']
    n = c.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
    tid = 't-' + uuid.uuid4().hex[:8]
    c.execute("INSERT INTO tenants(id,name,phone,nik,room_id,checkin,duration,notes,av_color) VALUES(?,?,?,?,?,?,?,?,?)",
        (tid, d['name'], d.get('phone',''), d.get('nik',''),
         d['room_id'], d['checkin'], int(d.get('duration',1)),
         d.get('notes',''), colors[n % len(colors)]))
    c.execute("UPDATE rooms SET status='terisi' WHERE id=?", (d['room_id'],))
    c.commit(); c.close()
    return jsonify({'id':tid,'message':'Penghuni berhasil ditambahkan'})

@app.route('/api/tenants/<tid>', methods=['PUT'])
def update_tenant(tid):
    d = request.json or {}
    c = db()
    t = c.execute("SELECT * FROM tenants WHERE id=?", (tid,)).fetchone()
    if not t: c.close(); return jsonify({'error':'Penghuni tidak ditemukan'}), 404
    old_room, new_room = t['room_id'], d.get('room_id', t['room_id'])
    if old_room != new_room:
        room = c.execute("SELECT * FROM rooms WHERE id=?", (new_room,)).fetchone()
        if not room: c.close(); return jsonify({'error':'Kamar baru tidak ditemukan'}), 404
        if room['status'] == 'terisi': c.close(); return jsonify({'error':'Kamar baru sudah terisi'}), 400
        c.execute("UPDATE rooms SET status='kosong' WHERE id=?", (old_room,))
        c.execute("UPDATE rooms SET status='terisi' WHERE id=?", (new_room,))
    c.execute("UPDATE tenants SET name=?,phone=?,nik=?,room_id=?,checkin=?,duration=?,notes=? WHERE id=?",
        (d['name'], d.get('phone',''), d.get('nik',''), new_room,
         d['checkin'], int(d.get('duration',1)), d.get('notes',''), tid))
    c.commit(); c.close()
    return jsonify({'message':'Penghuni diperbarui'})

@app.route('/api/tenants/<tid>', methods=['DELETE'])
def delete_tenant(tid):
    c = db()
    t = c.execute("SELECT room_id FROM tenants WHERE id=?", (tid,)).fetchone()
    if t: c.execute("UPDATE rooms SET status='kosong' WHERE id=?", (t['room_id'],))
    c.execute("DELETE FROM tenants WHERE id=?", (tid,))
    c.commit(); c.close()
    return jsonify({'message':'Penghuni dihapus'})

# ── BILLS ─────────────────────────────────────────────────────────────
@app.route('/api/bills', methods=['GET'])
def get_bills():
    c = db()
    bills = rows(c.execute("""
        SELECT b.*, t.name as tenant_name, t.phone as tenant_phone, r.num as room_num
        FROM bills b
        LEFT JOIN tenants t ON b.tenant_id=t.id
        LEFT JOIN rooms r ON t.room_id=r.id
        ORDER BY b.created_at DESC"""))
    # attach angsuran list
    for b in bills:
        b['angsuran'] = rows(c.execute(
            "SELECT * FROM angsuran WHERE bill_id=? ORDER BY paid_at", (b['id'],)))
    c.close(); return jsonify(bills)

@app.route('/api/bills', methods=['POST'])
def create_bill():
    d = request.json or {}
    if not d.get('tenant_id') or not d.get('amount'):
        return jsonify({'error':'Penghuni dan nominal wajib diisi'}), 400
    bid = 'b-' + uuid.uuid4().hex[:8]
    c = db()
    c.execute("INSERT INTO bills(id,tenant_id,type,amount,amount_paid,month_label,due_date,status,notes) VALUES(?,?,?,?,0,?,?,?,?)",
        (bid, d['tenant_id'], d.get('type','Sewa bulanan'), int(d['amount']),
         d.get('month_label',''), d.get('due_date', date.today().isoformat()),
         d.get('notes','')))
    c.commit(); c.close()
    return jsonify({'id':bid,'message':'Tagihan dibuat'})

@app.route('/api/bills/<bid>', methods=['PUT'])
def update_bill(bid):
    d = request.json or {}
    c = db()
    bill = c.execute("SELECT * FROM bills WHERE id=?", (bid,)).fetchone()
    if not bill: c.close(); return jsonify({'error':'Tagihan tidak ditemukan'}), 404
    fields, vals = [], []
    if 'status' in d:
        fields.append('status=?'); vals.append(d['status'])
        if d['status'] == 'lunas':
            fields += ['paid_at=?','amount_paid=?']
            vals += [datetime.now().strftime('%Y-%m-%d %H:%M:%S'), bill['amount']]
        elif d['status'] == 'belum bayar':
            fields += ['paid_at=?','amount_paid=?']
            vals += [None, 0]
    for f in ['notes','amount','due_date']:
        if f in d:
            fields.append(f+'=?'); vals.append(int(d[f]) if f=='amount' else d[f])
    if fields:
        vals.append(bid)
        c.execute(f"UPDATE bills SET {','.join(fields)} WHERE id=?", vals)
        c.commit()
    c.close(); return jsonify({'message':'Tagihan diperbarui'})

@app.route('/api/bills/<bid>/angsuran', methods=['POST'])
def add_angsuran(bid):
    d = request.json or {}
    if not d.get('amount'):
        return jsonify({'error':'Nominal angsuran wajib diisi'}), 400
    c = db()
    bill = c.execute("SELECT * FROM bills WHERE id=?", (bid,)).fetchone()
    if not bill: c.close(); return jsonify({'error':'Tagihan tidak ditemukan'}), 404
    new_paid = bill['amount_paid'] + int(d['amount'])
    if new_paid > bill['amount']:
        c.close(); return jsonify({'error':f"Total melebihi tagihan ({new_paid:,} > {bill['amount']:,})"}), 400
    aid = 'ang-' + uuid.uuid4().hex[:8]
    c.execute("INSERT INTO angsuran(id,bill_id,amount,paid_at,notes) VALUES(?,?,?,?,?)",
        (aid, bid, int(d['amount']),
         d.get('paid_at', date.today().isoformat()), d.get('notes','')))
    new_status = 'lunas' if new_paid >= bill['amount'] else 'angsur'
    paid_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S') if new_status == 'lunas' else None
    c.execute("UPDATE bills SET amount_paid=?, status=?, paid_at=? WHERE id=?",
        (new_paid, new_status, paid_at, bid))
    c.commit(); c.close()
    return jsonify({'id':aid,'status':new_status,'amount_paid':new_paid,'message':'Angsuran ditambahkan'})

@app.route('/api/bills/<bid>/angsuran/<aid>', methods=['DELETE'])
def delete_angsuran(bid, aid):
    c = db()
    ang = c.execute("SELECT amount FROM angsuran WHERE id=? AND bill_id=?", (aid, bid)).fetchone()
    if not ang: c.close(); return jsonify({'error':'Tidak ditemukan'}), 404
    c.execute("DELETE FROM angsuran WHERE id=?", (aid,))
    bill = c.execute("SELECT * FROM bills WHERE id=?", (bid,)).fetchone()
    new_paid = bill['amount_paid'] - ang['amount']
    new_status = 'lunas' if new_paid >= bill['amount'] else ('angsur' if new_paid > 0 else 'belum bayar')
    c.execute("UPDATE bills SET amount_paid=?, status=? WHERE id=?", (max(0,new_paid), new_status, bid))
    c.commit(); c.close()
    return jsonify({'message':'Angsuran dihapus'})

@app.route('/api/bills/<bid>/proof', methods=['POST'])
def upload_proof(bid):
    if 'file' not in request.files: return jsonify({'error':'File tidak ada'}), 400
    f = request.files['file']
    if not f.filename or f.filename.rsplit('.',1)[-1].lower() not in ALLOWED:
        return jsonify({'error':'Tipe file tidak didukung'}), 400
    ext = f.filename.rsplit('.',1)[-1].lower()
    fname = f"proof_{bid}_{uuid.uuid4().hex[:6]}.{ext}"
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    f.save(os.path.join(app.config['UPLOAD_FOLDER'], fname))
    c = db()
    c.execute("UPDATE bills SET proof_file=? WHERE id=?", (fname, bid))
    c.commit(); c.close()
    return jsonify({'filename':fname,'message':'Bukti pembayaran disimpan'})

@app.route('/api/bills/<bid>', methods=['DELETE'])
def delete_bill(bid):
    c = db()
    c.execute("DELETE FROM bills WHERE id=?", (bid,))
    c.commit(); c.close()
    return jsonify({'message':'Tagihan dihapus'})

# ── EXPENSES ──────────────────────────────────────────────────────────
@app.route('/api/expenses', methods=['GET'])
def get_expenses():
    c = db(); r = rows(c.execute("SELECT * FROM expenses ORDER BY expense_date DESC"))
    c.close(); return jsonify(r)

@app.route('/api/expenses', methods=['POST'])
def create_expense():
    d = request.json or {}
    if not d.get('description') or not d.get('amount'):
        return jsonify({'error':'Keterangan dan nominal wajib diisi'}), 400
    eid = 'e-' + uuid.uuid4().hex[:8]
    c = db()
    c.execute("INSERT INTO expenses(id,description,amount,expense_date,category) VALUES(?,?,?,?,?)",
        (eid, d['description'], int(d['amount']),
         d.get('expense_date', date.today().isoformat()), d.get('category','Operasional')))
    c.commit(); c.close()
    return jsonify({'id':eid,'message':'Pengeluaran dicatat'})

@app.route('/api/expenses/<eid>', methods=['DELETE'])
def delete_expense(eid):
    c = db()
    c.execute("DELETE FROM expenses WHERE id=?", (eid,))
    c.commit(); c.close()
    return jsonify({'message':'Pengeluaran dihapus'})

# ── STATS ─────────────────────────────────────────────────────────────
@app.route('/api/stats', methods=['GET'])
def get_stats():
    c = db()
    rt  = c.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
    ro  = c.execute("SELECT COUNT(*) FROM rooms WHERE status='terisi'").fetchone()[0]
    ta  = c.execute("SELECT COUNT(*) FROM tenants WHERE active=1").fetchone()[0]
    im  = c.execute("SELECT COALESCE(SUM(amount_paid),0) FROM bills WHERE strftime('%Y-%m',COALESCE(paid_at,created_at))=strftime('%Y-%m','now','localtime')").fetchone()[0]
    em  = c.execute("SELECT COALESCE(SUM(amount),0) FROM expenses WHERE strftime('%Y-%m',expense_date)=strftime('%Y-%m','now','localtime')").fetchone()[0]
    ov  = c.execute("SELECT COUNT(*) FROM bills WHERE status='belum bayar' AND due_date<date('now','localtime')").fetchone()[0]
    bup = c.execute("SELECT COUNT(*) FROM bills WHERE status!='lunas'").fetchone()[0]
    blp = c.execute("SELECT COUNT(*) FROM bills WHERE status='lunas'").fetchone()[0]
    ban = c.execute("SELECT COUNT(*) FROM bills WHERE status='angsur'").fetchone()[0]
    mi  = rows(c.execute("""
        SELECT strftime('%m/%Y',paid_at) as month, SUM(amount_paid) as total
        FROM bills WHERE status='lunas' AND paid_at IS NOT NULL
        AND paid_at >= date('now','-5 months','start of month','localtime')
        GROUP BY strftime('%Y-%m',paid_at) ORDER BY strftime('%Y-%m',paid_at)"""))
    me  = rows(c.execute("""
        SELECT strftime('%m/%Y',expense_date) as month, SUM(amount) as total
        FROM expenses WHERE expense_date >= date('now','-5 months','start of month','localtime')
        GROUP BY strftime('%Y-%m',expense_date) ORDER BY strftime('%Y-%m',expense_date)"""))
    c.close()
    return jsonify({
        'rooms_total':rt,'rooms_occupied':ro,'rooms_vacant':rt-ro,
        'tenants_active':ta,'income_this_month':im,'expenses_this_month':em,
        'net_this_month':im-em,'bills_overdue':ov,'bills_unpaid':bup,
        'bills_paid':blp,'bills_angsur':ban,
        'monthly_income':mi,'monthly_expenses':me
    })

# ── STATIC / UPLOADS ─────────────────────────────────────────────────
@app.route('/uploads/<fn>')
def uploads(fn): return send_from_directory(app.config['UPLOAD_FOLDER'], fn)

@app.route('/', defaults={'path':''})
@app.route('/<path:path>')
def serve(path):
    return app.send_static_file('index.html')

if __name__ == '__main__':
    os.makedirs('static/uploads', exist_ok=True)
    init_db()
    print("\n✅  Wisma Dhaffa berjalan  →  http://localhost:5000\n")
    app.run(debug=False, host='0.0.0.0', port=5000)
