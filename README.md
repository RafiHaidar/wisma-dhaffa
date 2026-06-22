# 🏠 Wisma Dhaffa — Panduan Instalasi & Penggunaan

Aplikasi manajemen kos-kosan berbasis web.  
Backend: **Python Flask** · Database: **SQLite** · Frontend: **HTML/CSS/JS**

---

## ✅ Persyaratan Sistem

| Komponen | Versi minimum |
|---|---|
| Python | 3.8+ |
| pip | 20+ |
| Browser | Chrome / Firefox / Edge terbaru |

Cek Python: `python3 --version`

---

## 🚀 Cara Instalasi & Menjalankan

### Langkah 1 — Instal Flask
```bash
pip install flask
# Atau jika pakai pip3:
pip3 install flask
# Jika ada masalah permission di Linux:
pip install flask --break-system-packages
```

### Langkah 2 — Jalankan aplikasi
```bash
# Masuk ke folder project
cd wisma-dhaffa

# Jalankan server
python3 app.py
```

### Langkah 3 — Buka browser
Buka: **http://localhost:5000**

Database (`wisma.db`) akan otomatis dibuat saat pertama kali dijalankan  
beserta data contoh penghuni dan kamar.

---

## 📂 Struktur Folder

```
wisma-dhaffa/
├── app.py               ← Server Flask + semua API
├── requirements.txt     ← Daftar dependency
├── wisma.db             ← Database SQLite (otomatis dibuat)
└── static/
    ├── index.html       ← Frontend lengkap (SPA)
    └── uploads/         ← File bukti pembayaran
```

---

## 🔧 Konfigurasi

Buka `app.py`, ubah baris berikut sesuai kebutuhan:

```python
# Port (default 5000)
app.run(host='0.0.0.0', port=5000)

# Ukuran file upload maksimal (default 16MB)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
```

---

## 🌐 Deploy ke Server / VPS (Opsional)

### Menggunakan Gunicorn (direkomendasikan untuk produksi):
```bash
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:5000 app:app
```

### Akses dari perangkat lain di jaringan yang sama:
Ganti `localhost` dengan IP komputer Anda, misalnya: `http://192.168.1.10:5000`

### Jalankan otomatis saat startup (Linux systemd):
```ini
# /etc/systemd/system/wisma-dhaffa.service
[Unit]
Description=Wisma Dhaffa Kos Management
After=network.target

[Service]
WorkingDirectory=/path/to/wisma-dhaffa
ExecStart=/usr/bin/python3 app.py
Restart=always
User=www-data

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable wisma-dhaffa
sudo systemctl start wisma-dhaffa
```

---

## 📋 Fitur Lengkap

### 🏠 Dashboard
- Ringkasan metrik: kamar terisi, penghuni aktif, pemasukan, pengeluaran, saldo bersih
- Grafik pendapatan 6 bulan terakhir
- Daftar penghuni yang sewanya hampir berakhir (dengan peringatan warna)
- Grid status semua kamar (merah = terisi, hijau = kosong)

### 👤 Penghuni
- CRUD lengkap penghuni
- Kartu dengan ring progress hari tersisa (animasi berkedip jika < 7 hari)
- Detail penghuni lengkap dengan riwayat tagihan
- **Notifikasi WhatsApp** — generate pesan otomatis & kirim langsung

### 🚪 Kamar
- CRUD kamar dengan Primary Key unik (tidak bisa duplikat nomor)
- Validasi: kamar tidak bisa dihapus jika masih dihuni
- Status otomatis update saat penghuni ditambah/dihapus

### 🧾 Tagihan
- Buat tagihan (Sewa, Listrik, Air, Internet, Kebersihan, dll)
- **4 status**: Belum bayar → Angsur → Lunas / Overdue
- **Sistem angsuran**: cicil sebagian, progress bar terbayar/total
- Riwayat setiap cicilan dengan tanggal & keterangan
- Upload bukti pembayaran (foto/PDF)
- Tandai lunas / reset ke belum bayar kapan saja

### 💰 Keuangan
- Grafik pemasukan vs pengeluaran (6 bulan)
- Donut chart status tagihan (Lunas / Angsur / Belum bayar)
- Catat pengeluaran operasional dengan kategori
- Riwayat transaksi lengkap (pemasukan + pengeluaran)

### 🌙 Mode Gelap / Terang
- Toggle di pojok kanan atas topbar
- Preferensi tersimpan di browser (localStorage)

### 📱 WhatsApp
- Pesan otomatis berisi info sisa sewa + tagihan yang belum lunas
- Edit pesan sebelum kirim
- Klik tombol → langsung buka wa.me di tab baru

---

## 💾 Backup Database

Database tersimpan di file `wisma.db`. Untuk backup:
```bash
cp wisma.db wisma_backup_$(date +%Y%m%d).db
```

Untuk restore:
```bash
cp wisma_backup_20260622.db wisma.db
```

---

## 🐛 Troubleshooting

| Masalah | Solusi |
|---|---|
| `ModuleNotFoundError: flask` | Jalankan `pip install flask` |
| Port 5000 sudah dipakai | Ganti port di `app.py`: `port=5001` |
| Tidak bisa upload file | Pastikan folder `static/uploads/` ada dan bisa ditulis |
| Database corrupt | Hapus `wisma.db`, jalankan ulang untuk reset ke data awal |

---

*Dibuat untuk Wisma Dhaffa — semua data disimpan lokal di perangkat Anda.*
