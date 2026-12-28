CREATE DATABASE IF NOT EXISTS eoms_db CHARACTER SET utf8mb4;
USE eoms_db;
CREATE TABLE users(
 id INT AUTO_INCREMENT PRIMARY KEY, nama VARCHAR(100) NOT NULL, username VARCHAR(50) UNIQUE NOT NULL,
 password VARCHAR(255) NOT NULL, role ENUM('produksi','engineering','admin') NOT NULL, is_leader TINYINT(1) DEFAULT 0);
CREATE TABLE tooling_reports(
 id INT AUTO_INCREMENT PRIMARY KEY, tanggal DATE NOT NULL, nama_tooling VARCHAR(150) NOT NULL, mesin VARCHAR(100),
 deskripsi TEXT, foto_sebelum VARCHAR(100), foto_sesudah VARCHAR(100),
 status ENUM('Belum Diperbaiki','Sudah Diperbaiki') DEFAULT 'Belum Diperbaiki', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, user_id INT NOT NULL,
 FOREIGN KEY(user_id) REFERENCES users(id));
CREATE TABLE memos(
 id INT AUTO_INCREMENT PRIMARY KEY, tanggal DATE NOT NULL, kepada VARCHAR(100) DEFAULT 'Engineering', dari VARCHAR(100), judul VARCHAR(150) NOT NULL, isi TEXT,
 prioritas ENUM('Low','Medium','High') DEFAULT 'Medium', status ENUM('Baru','Diproses','Selesai') DEFAULT 'Baru',
 catatan_eng TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, user_id INT NOT NULL, FOREIGN KEY(user_id) REFERENCES users(id));
CREATE TABLE work_orders(
 id INT AUTO_INCREMENT PRIMARY KEY, jenis_pekerjaan VARCHAR(150) NOT NULL, deskripsi TEXT,
 assigned_to INT NOT NULL, created_by INT NOT NULL, tgl_diberikan DATE NOT NULL, tgl_selesai DATE NULL,
 foto_sebelum VARCHAR(100), foto_sesudah VARCHAR(100), catatan_hasil TEXT,
 status ENUM('Open','Submitted') DEFAULT 'Open', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, submitted_at DATETIME NULL,
 FOREIGN KEY(assigned_to) REFERENCES users(id), FOREIGN KEY(created_by) REFERENCES users(id));
CREATE TABLE weekly_reports(
 id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, tanggal DATE NOT NULL, pekerjaan VARCHAR(255) NOT NULL,
 jam_kerja DECIMAL(4,1) DEFAULT 0, jam_lembur DECIMAL(4,1) DEFAULT 0, detail TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(user_id) REFERENCES users(id));
CREATE TABLE menu_seen(
 user_id INT NOT NULL, menu VARCHAR(30) NOT NULL, seen_at DATETIME NOT NULL, PRIMARY KEY(user_id,menu));
CREATE TABLE monthly_reports(
 id INT AUTO_INCREMENT PRIMARY KEY, user_id INT NOT NULL, bulan DATE NOT NULL, pekerjaan VARCHAR(255) NOT NULL, detail TEXT,
 jam_kerja DECIMAL(5,1) DEFAULT 0, jam_lembur DECIMAL(5,1) DEFAULT 0, created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(user_id) REFERENCES users(id));
