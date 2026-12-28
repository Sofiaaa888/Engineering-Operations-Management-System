# EOMS – Engineering Operations Management System (Flask)

1. Nyalakan Apache + MySQL di XAMPP, import `database.sql` lewat phpMyAdmin.
2. Di terminal VS Code (folder project):
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   python seed.py        (sekali saja, membuat akun contoh)
   python app.py
3. Buka http://127.0.0.1:5000

Akun contoh: admin/admin123, leader/leader123, staff1/staff123, produksi1/produksi123
Ganti `app.secret_key` di app.py dan password akun contoh sebelum dipakai sungguhan.
