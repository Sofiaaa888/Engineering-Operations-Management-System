import os, uuid, datetime as dt
from functools import wraps
import pymysql
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'ganti-kunci-rahasia-ini'
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
UPLOAD = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD, exist_ok=True)

# ---- Koneksi MySQL XAMPP (user root tanpa password secara default) ----
DB = dict(host='localhost', user='root', password='', database='eoms_db',
          charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor, autocommit=True)

def _exec(sql, p=()):
    c = pymysql.connect(**DB)
    try:
        with c.cursor() as cur:
            cur.execute(sql, p or None)
            return cur.fetchall()
    finally:
        c.close()

def rows(sql, p=()): return list(_exec(sql, p))
def one(sql, p=()):
    r = rows(sql, p); return r[0] if r else None
def run(sql, p=()): _exec(sql, p)

# ---- Autentikasi & hak akses ----
def me(): return session.get('u')

def badge_counts(u):
    """Jumlah data baru per menu sejak terakhir menu itu dibuka oleh user."""
    if not u or u['role'] == 'admin': return {}
    uid = int(u['id'])
    try:
        run("INSERT IGNORE INTO menu_seen(user_id,menu,seen_at) VALUES (%s,'tooling',NOW()),(%s,'memo',NOW()),(%s,'workorder',NOW()),(%s,'report',NOW())", (uid,) * 4)
        S = lambda m: f"COALESCE((SELECT seen_at FROM menu_seen WHERE user_id={uid} AND menu='{m}'),NOW())"
        b = {'tooling': one(f"SELECT COUNT(*) c FROM tooling_reports WHERE user_id<>{uid} AND created_at>{S('tooling')}")['c'],
             'memo': one(f"SELECT COUNT(*) c FROM memos WHERE user_id<>{uid} AND created_at>{S('memo')}")['c']}
        if u['role'] == 'engineering':
            if u['is_leader']:
                b['workorder'] = one(f"SELECT COUNT(*) c FROM work_orders WHERE status='Submitted' AND assigned_to<>{uid} AND submitted_at>{S('workorder')}")['c']
                b['report'] = one(f"SELECT COUNT(*) c FROM weekly_reports WHERE user_id<>{uid} AND created_at>{S('report')}")['c']
            else:
                b['workorder'] = one(f"SELECT COUNT(*) c FROM work_orders WHERE assigned_to={uid} AND created_by<>{uid} AND created_at>{S('workorder')}")['c']
        return b
    except pymysql.MySQLError:
        return {}

def mark_seen(menu):
    u = me()
    if u:
        try: run("REPLACE INTO menu_seen(user_id,menu,seen_at) VALUES(%s,%s,NOW())", (u['id'], menu))
        except pymysql.MySQLError: pass

@app.context_processor
def inject():
    u = me(); return dict(u=u, badges=badge_counts(u))

@app.route('/api/badges')
def api_badges():
    return badge_counts(me())

def access(*roles):
    """Tanpa argumen = semua role non-admin. Admin hanya boleh ke halaman yang menyebut 'admin'."""
    def deco(f):
        @wraps(f)
        def w(*a, **k):
            u = me()
            if not u: return redirect(url_for('login'))
            if u['role'] == 'admin' and 'admin' not in roles: return redirect(url_for('users'))
            if roles and u['role'] not in roles: return render_template('forbidden.html'), 403
            return f(*a, **k)
        return w
    return deco

def save_img(field):
    f = request.files.get(field)
    if f and f.filename:
        ext = f.filename.rsplit('.', 1)[-1].lower()
        if ext in ('jpg', 'jpeg', 'png', 'webp'):
            n = uuid.uuid4().hex + '.' + ext
            f.save(os.path.join(UPLOAD, n)); return n
    return None

def last7(data):
    today = dt.date.today(); days = [today - dt.timedelta(days=i) for i in range(6, -1, -1)]
    m = {r['d']: float(r['j']) for r in data}
    return [d.strftime('%a %d') for d in days], [m.get(d, 0) for d in days]

# ---- Login ----
@app.route('/login', methods=['GET', 'POST'])
def login():
    if me(): return redirect(url_for('index'))
    err = ''
    if request.method == 'POST':
        x = one('SELECT * FROM users WHERE username=%s', (request.form['username'],))
        if x and check_password_hash(x['password'], request.form['password']):
            session['u'] = dict(id=x['id'], nama=x['nama'], username=x['username'], role=x['role'], is_leader=int(x['is_leader']))
            return redirect(url_for('index'))
        err = 'Username atau password salah.'
    return render_template('login.html', err=err)

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

# ---- Dashboard ----
@app.route('/')
@access()
def index():
    u = me(); eng = u['role'] == 'engineering'; lead = u['is_leader']
    if eng:
        f, p = ('', ()) if lead else (' AND assigned_to=%s', (u['id'],))
        tot = one(f"SELECT COUNT(*) c FROM work_orders WHERE 1=1{f}", p)['c']
        done = one(f"SELECT COUNT(*) c FROM work_orders WHERE status='Submitted'{f}", p)['c']
        rusak = one("SELECT COUNT(*) c FROM tooling_reports WHERE status='Belum Diperbaiki'")['c']
        cards = [('s1', 'Total Work Order', tot, 'semua pekerjaan'), ('s2', 'Selesai (Submitted)', done, 'sudah dikumpulkan'),
                 ('s3', 'Open', tot - done, 'masih dikerjakan'), ('s4', 'Tooling Rusak', rusak, 'belum diperbaiki')]
        lst = rows(f"SELECT w.jenis_pekerjaan a,w.tgl_diberikan d,w.status s,u.nama n FROM work_orders w JOIN users u ON u.id=w.assigned_to WHERE 1=1{f.replace('assigned_to','w.assigned_to')} ORDER BY w.id DESC LIMIT 5", p)
        ltitle, th = 'Work Order Terbaru', 'Staff'
        uf, up = ('', ()) if lead else (' AND user_id=%s', (u['id'],))
        ch = rows(f"SELECT tanggal d,SUM(jam_kerja+jam_lembur) j FROM weekly_reports WHERE tanggal>=CURDATE()-INTERVAL 6 DAY{uf} GROUP BY tanggal", up)
        ctitle = 'Jam Kerja 7 Hari Terakhir'
    else:
        t = one("SELECT COUNT(*) c FROM tooling_reports")['c']
        r = one("SELECT COUNT(*) c FROM tooling_reports WHERE status='Sudah Diperbaiki'")['c']
        tot, done = t, r
        cards = [('s1', 'Total Laporan Tooling', t, 'semua laporan'), ('s2', 'Sudah Diperbaiki', r, 'selesai'),
                 ('s3', 'Belum Diperbaiki', t - r, 'menunggu engineering'),
                 ('s4', 'Memo Saya', one("SELECT COUNT(*) c FROM memos WHERE user_id=%s", (u['id'],))['c'], 'request ke engineering')]
        lst = rows("SELECT nama_tooling a,tanggal d,status s,mesin n FROM tooling_reports ORDER BY id DESC LIMIT 5")
        ltitle, th = 'Laporan Tooling Terbaru', 'Mesin'
        ch = rows("SELECT tanggal d,COUNT(*) j FROM tooling_reports WHERE tanggal>=CURDATE()-INTERVAL 6 DAY GROUP BY tanggal")
        ctitle = 'Laporan Kerusakan 7 Hari Terakhir'
    labels, vals = last7(ch)
    tl = one("SELECT SUM(status='Belum Diperbaiki') a,SUM(status='Sudah Diperbaiki') b FROM tooling_reports")
    memos = rows("SELECT judul,prioritas,status FROM memos ORDER BY id DESC LIMIT 3")
    return render_template('index.html', title='Dashboard', cards=cards, lst=lst, ltitle=ltitle, th=th, ctitle=ctitle,
                           labels=labels, vals=vals, tl=[int(tl['a'] or 0), int(tl['b'] or 0)], memos=memos,
                           tot=tot, done=done, pct=round(done / tot * 100) if tot else 0)

# ---- Support Produksi (tooling) ----
@app.route('/tooling', methods=['GET', 'POST'])
@access('produksi', 'engineering')
def tooling():
    u = me()
    if request.method == 'POST':
        a = request.form['act']
        if a == 'add':
            run('INSERT INTO tooling_reports(tanggal,nama_tooling,mesin,deskripsi,foto_sebelum,user_id) VALUES(%s,%s,%s,%s,%s,%s)',
                (request.form['tanggal'], request.form['nama_tooling'], request.form['mesin'], request.form['deskripsi'], save_img('foto'), u['id']))
        elif a == 'fix' and u['role'] == 'engineering':
            run('UPDATE tooling_reports SET status=%s,foto_sesudah=COALESCE(%s,foto_sesudah) WHERE id=%s',
                (request.form['status'], save_img('foto'), request.form['id']))
        return redirect(url_for('tooling'))
    mark_seen('tooling')
    r = rows('SELECT t.*,u.nama FROM tooling_reports t JOIN users u ON u.id=t.user_id ORDER BY t.id DESC')
    return render_template('tooling.html', title='Support Produksi', r=r, today=dt.date.today().isoformat())

# ---- Internal Memo ----
@app.route('/memo', methods=['GET', 'POST'])
@access('produksi', 'engineering')
def memo():
    u = me(); lead = u['is_leader']
    if request.method == 'POST':
        f = request.form; a = f['act']
        if a == 'add' and (u['role'] == 'produksi' or lead):
            run('INSERT INTO memos(tanggal,kepada,dari,judul,isi,prioritas,user_id) VALUES(%s,%s,%s,%s,%s,%s,%s)',
                (f['tanggal'], f['kepada'], f['dari'], f['judul'], f['isi'], f['prioritas'], u['id']))
        elif a == 'upd':
            m = one('SELECT user_id FROM memos WHERE id=%s', (f['id'],))
            if m and (lead or m['user_id'] == u['id']):
                run('UPDATE memos SET tanggal=%s,kepada=%s,dari=%s,judul=%s,isi=%s,prioritas=%s WHERE id=%s',
                    (f['tanggal'], f['kepada'], f['dari'], f['judul'], f['isi'], f['prioritas'], f['id']))
                if lead and 'status' in f:
                    run('UPDATE memos SET status=%s,catatan_eng=%s WHERE id=%s', (f['status'], f['catatan'], f['id']))
        return redirect(url_for('memo'))
    mark_seen('memo')
    r = rows('SELECT m.*,u.username FROM memos m JOIN users u ON u.id=m.user_id ORDER BY m.id DESC')
    return render_template('memo.html', title='Internal Memo', r=r, today=dt.date.today().isoformat(),
                           can_add=(u['role'] == 'produksi' or bool(lead)))

# ---- Work Order (engineering saja) ----
@app.route('/workorder', methods=['GET', 'POST'])
@access('engineering')
def workorder():
    u = me(); lead = u['is_leader']
    if request.method == 'POST':
        f = request.form; a = f['act']
        if a == 'add' and lead:
            run('INSERT INTO work_orders(jenis_pekerjaan,deskripsi,assigned_to,created_by,tgl_diberikan,foto_sebelum) VALUES(%s,%s,%s,%s,%s,%s)',
                (f['jenis'], f['deskripsi'], f['staff'], u['id'], f['tgl'], save_img('foto_sebelum')))
        elif a == 'edit' and lead:
            run('UPDATE work_orders SET jenis_pekerjaan=%s,deskripsi=%s,assigned_to=%s,tgl_diberikan=%s,foto_sebelum=COALESCE(%s,foto_sebelum) WHERE id=%s',
                (f['jenis'], f['deskripsi'], f['staff'], f['tgl'], save_img('foto_sebelum'), f['id']))
        elif a == 'submit':
            run("UPDATE work_orders SET status='Submitted',tgl_selesai=CURDATE(),submitted_at=NOW(),foto_sebelum=COALESCE(%s,foto_sebelum),foto_sesudah=%s,catatan_hasil=%s "
                "WHERE id=%s AND assigned_to=%s AND status='Open'",
                (save_img('foto_sebelum'), save_img('foto_sesudah'), f.get('catatan', ''), f['id'], u['id']))
        return redirect(url_for('workorder'))
    mark_seen('workorder')
    staff = rows("SELECT id,username FROM users WHERE role='engineering' ORDER BY username")
    w, p = ('', ()) if lead else ('WHERE w.assigned_to=%s', (u['id'],))
    r = rows(f'SELECT w.*,u.username nama FROM work_orders w JOIN users u ON u.id=w.assigned_to {w} ORDER BY w.id DESC', p)
    return render_template('workorder.html', title='Work Order', r=r, staff=staff, today=dt.date.today().isoformat())

# ---- Report weekly & monthly (engineering saja) ----
@app.route('/report', methods=['GET', 'POST'])
@access('engineering')
def report():
    u = me(); lead = u['is_leader']
    if request.method == 'POST':
        if request.form['act'] == 'add':
            run('INSERT INTO weekly_reports(user_id,tanggal,pekerjaan,detail,jam_kerja,jam_lembur) VALUES(%s,%s,%s,%s,%s,%s)',
                (u['id'], request.form['tanggal'], request.form['pekerjaan'], request.form.get('detail', ''), request.form['kerja'] or 0, request.form['lembur'] or 0))
        elif request.form['act'] == 'del':
            run('DELETE FROM weekly_reports WHERE id=%s AND user_id=%s', (request.form['id'], u['id']))
        elif request.form['act'] == 'addm':
            run('INSERT INTO monthly_reports(user_id,bulan,pekerjaan,detail,jam_kerja,jam_lembur) VALUES(%s,%s,%s,%s,%s,%s)',
                (u['id'], request.form['bulan'] + '-01', request.form['pekerjaan'], request.form.get('detail', ''), request.form['kerja'] or 0, request.form['lembur'] or 0))
        elif request.form['act'] == 'delm':
            run('DELETE FROM monthly_reports WHERE id=%s AND user_id=%s', (request.form['id'], u['id']))
        return redirect(request.referrer or url_for('report'))
    mark_seen('report')
    tab = request.args.get('tab', 'weekly')
    uf, up = ('', ()) if lead else (' AND r.user_id=%s', (u['id'],))
    today = dt.date.today()
    if tab == 'weekly':
        try: d = dt.date.fromisoformat(request.args.get('date', ''))
        except ValueError: d = today
        mon = d - dt.timedelta(days=d.weekday()); sun = mon + dt.timedelta(days=6)
        r = rows(f"SELECT r.*,u.nama FROM weekly_reports r JOIN users u ON u.id=r.user_id WHERE r.tanggal BETWEEN %s AND %s{uf} ORDER BY r.tanggal,u.nama", (mon, sun) + up)
        labels, k, l = [], [], []
        for i in range(7):
            t = mon + dt.timedelta(days=i); labels.append(t.strftime('%a %d'))
            k.append(sum(float(x['jam_kerja']) for x in r if x['tanggal'] == t))
            l.append(sum(float(x['jam_lembur']) for x in r if x['tanggal'] == t))
        return render_template('report.html', title='Report', tab=tab, r=r, labels=labels, k=k, l=l,
                               d=d.isoformat(), mon=mon, sun=sun, today=today.isoformat())
    m = request.args.get('month') or today.strftime('%Y-%m')
    try: y, mo = map(int, m.split('-'))
    except ValueError: y, mo = today.year, today.month; m = today.strftime('%Y-%m')
    ym = (y, mo)
    s = rows(f"SELECT u.nama,COUNT(*) n,SUM(r.jam_kerja) k,SUM(r.jam_lembur) l FROM weekly_reports r JOIN users u ON u.id=r.user_id WHERE YEAR(r.tanggal)=%s AND MONTH(r.tanggal)=%s{uf} GROUP BY u.id", ym + up)
    det = rows(f"SELECT r.*,u.nama FROM weekly_reports r JOIN users u ON u.id=r.user_id WHERE YEAR(r.tanggal)=%s AND MONTH(r.tanggal)=%s{uf} ORDER BY r.tanggal", ym + up)
    groups = {}
    for x in det:
        y_, w_, _ = x['tanggal'].isocalendar()
        g = groups.setdefault((y_, w_), dict(w=w_, mon=dt.date.fromisocalendar(y_, w_, 1), sun=dt.date.fromisocalendar(y_, w_, 7), items=[], k=0.0, l=0.0))
        g['items'].append(x); g['k'] += float(x['jam_kerja']); g['l'] += float(x['jam_lembur'])
    weeks = list(groups.values())
    try:
        mrows = rows("SELECT r.*,u.username nama FROM monthly_reports r JOIN users u ON u.id=r.user_id WHERE r.bulan=%s" + uf + " ORDER BY r.id DESC", (dt.date(y, mo, 1),) + up)
    except pymysql.MySQLError:
        mrows = []
    return render_template('report.html', title='Report', tab=tab, m=m, s=s, weeks=weeks, mrows=mrows,
                           labels=[f"Minggu ke-{g['w']}" for g in weeks], k=[g['k'] for g in weeks], l=[g['l'] for g in weeks])

# ---- Admin: kelola user ----
@app.route('/users', methods=['GET', 'POST'])
@access('admin')
def users():
    u = me()
    if request.method == 'POST':
        f = request.form; a = f['act']
        try:
            if a == 'add':
                role = f['role']
                run('INSERT INTO users(nama,username,password,role,is_leader) VALUES(%s,%s,%s,%s,%s)',
                    (f['username'], f['username'], generate_password_hash(f['password']), role, 1 if role == 'engineering' and f.get('leader') else 0))
                flash('User berhasil ditambahkan.')
            elif a == 'upd':
                role = 'admin' if int(f['id']) == u['id'] else f['role']
                run('UPDATE users SET role=%s,is_leader=%s WHERE id=%s',
                    (role, 1 if role == 'engineering' and f.get('leader') else 0, f['id']))
                if f.get('password'):
                    run('UPDATE users SET password=%s WHERE id=%s', (generate_password_hash(f['password']), f['id']))
                flash('Perubahan disimpan.')
            elif a == 'del':
                if int(f['id']) == u['id']: flash('Akun yang sedang dipakai tidak bisa dihapus.')
                else:
                    run('DELETE FROM users WHERE id=%s', (f['id'],)); flash('User dihapus.')
        except pymysql.err.IntegrityError as e:
            flash('Username sudah dipakai.' if e.args[0] == 1062 else 'User tidak bisa dihapus karena sudah punya data (laporan, memo, atau work order).')
        return redirect(url_for('users'))
    return render_template('users.html', title='Kelola User', r=rows('SELECT * FROM users ORDER BY role,nama'))

if __name__ == '__main__':
    app.run(debug=True)
