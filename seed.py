# Jalankan sekali:  python seed.py
from werkzeug.security import generate_password_hash
from app import run
USERS = [('admin', 'admin', 'admin123', 'admin', 0), ('leader', 'leader', 'leader123', 'engineering', 1),
         ('staff1', 'staff1', 'staff123', 'engineering', 0), ('produksi1', 'produksi1', 'produksi123', 'produksi', 0)]
for n, u, p, r, l in USERS:
    run('INSERT IGNORE INTO users(nama,username,password,role,is_leader) VALUES(%s,%s,%s,%s,%s)', (n, u, generate_password_hash(p), r, l))
print('User contoh dibuat. Ganti password lewat halaman Kelola User.')
