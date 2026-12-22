# MOZFACKTS Auto Engine — v0.1

Fondasi otomatisasi Shorts faceless:
- Rotasi objek harian dari `objects.json`
- Mengambil gambar dari Wikimedia Commons dengan filter lisensi
- Membuat video vertikal 1080x1920, 15 detik, efek zoom sinematik dengan FFmpeg
- Mengunggah sebagai private dan menjadwalkan publikasi pukul 17.00 WIB
- GitHub Actions berjalan setiap hari pukul 14.17 WIB (07.17 UTC)

## Penting
Versi ini adalah **fallback cinematic dari gambar**, bukan text-to-video generatif.
Tidak ada layanan AI video berbayar. Wikimedia Commons gratis, tetapi ketersediaan gambar
yang cocok dan berlisensi dapat berbeda setiap hari. Jika kurang dari 3 gambar legal
ditemukan, workflow berhenti dan tidak mengunggah.

GitHub Actions dapat terlambat. Script akan membatalkan upload jika sudah terlalu dekat
dengan waktu publikasi agar tidak menerbitkan video terlambat secara tidak sengaja.

## Persiapan GitHub
1. Buat repository GitHub bernama `mozfackts-auto-engine`.
2. Upload semua isi folder ini ke branch default (`main`).
3. Buka Settings → Secrets and variables → Actions → New repository secret.
4. Tambahkan tiga secrets:
   - `YT_CLIENT_ID`
   - `YT_CLIENT_SECRET`
   - `YT_REFRESH_TOKEN`
5. Aktifkan Actions pada repository.
6. Jalankan workflow `MOZFACKTS Daily Shorts` secara manual sekali untuk tes.

## Membuat OAuth YouTube
Di Google Cloud Console:
1. Buat project dan aktifkan YouTube Data API v3.
2. Buat OAuth Client ID jenis Desktop App.
3. Gunakan OAuth consent screen untuk akun channel pemilik.
4. Dapatkan refresh token dengan scope `https://www.googleapis.com/auth/youtube.upload`.
5. Simpan client ID, client secret, dan refresh token sebagai GitHub Secrets di atas.

Jangan pernah mengirim token, client secret, atau password ke chat atau commit ke repository.

## Mengubah objek
Edit `objects.json`, tambahkan objek dan query pencarian Wikimedia. Rotasi harian ditentukan
berdasarkan tanggal sehingga tidak memerlukan database.

## Catatan konten
- Judul, deskripsi, dan hashtag dibuat otomatis.
- Deskripsi menyertakan judul sumber, nama kreator, lisensi, dan tautan halaman file.
- Periksa hasil pertama secara manual sebelum membiarkan workflow berjalan rutin.
- Audio/narasi belum ditambahkan pada versi awal.
