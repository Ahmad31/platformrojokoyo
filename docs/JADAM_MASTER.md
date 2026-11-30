# Data Master JADAM — Platform Rojokoyo

## Tujuan

Data Master JADAM memisahkan tiga hal:

1. **Profil input**: fungsi, bahan resep, ukuran batch acuan, waktu proses, indikator kesiapan, penyimpanan, rasio pengenceran, APD, dan sumber.
2. **Kalibrasi tanaman**: volume larutan kerja per hektare dan fase/hari aplikasi untuk tiap jenis tanaman.
3. **Rencana proyek**: snapshot hasil perhitungan saat proyek dibuat. Snapshot proyek lama dapat diperbarui dari halaman Manajemen JADAM.

## Formula perhitungan

- Luas hektare = luas proyek (m²) / 10.000.
- Volume larutan per aplikasi = volume hasil kalibrasi (L/ha) × luas (ha).
- Fraksi konsentrat = bagian konsentrat / (bagian konsentrat + bagian air).
- Konsentrat per aplikasi = volume larutan per aplikasi × fraksi konsentrat.
- Total konsentrat terjadwal = konsentrat per aplikasi × jumlah kejadian terjadwal.
- Skala resep = total konsentrat yang dibutuhkan / volume batch acuan.
- Kebutuhan bahan = jumlah bahan pada resep acuan × skala resep.

Perhitungan konsentrat hanya aktif jika rasio memiliki status `tervalidasi`. Volume aplikasi harus dikalibrasi di lahan menggunakan alat, pola semprot/siram, dan fase pertumbuhan yang sesuai. Nilai kosong (`null`) berarti belum tersedia; aplikasi tidak boleh mengarang nilai.

## Profil input yang tersedia

- **JMS**: resep acuan 500 L air, 0,5 kg leaf mold soil, 0,5 kg garam laut, dan 0,5 kg pati kentang. Contoh kultur tanpa pemanasan dilaporkan sekitar 48 jam; kesiapan tetap harus diperiksa, bukan ditentukan dari jam saja.
- **JLF**: tidak ada resep tunggal untuk semua bahan. Buat resep khusus menurut bahan baku (gulma, ikan, residu tanaman, dan sebagainya), catat bobot, air, waktu proses, hasil, dan uji tanaman.
- **JS**: resep acuan 10 L tercatat sebagai referensi, tetapi mengandung NaOH yang sangat korosif. Sistem hanya menskalakan daftar bahan; tidak memberikan instruksi pencampuran. Produksi harus mengikuti SOP keselamatan, SDS, dan operator terlatih.
- **JHS**: acuan ekstraksi 1 kg herbal dengan 20 L air untuk pressure pot atau 25 L untuk panci biasa; waktu perebusan dan hasil akhir mengikuti varian. Jenis herbal dan sasaran wajib dipilih.
- **JWA**: resep acuan no-heating berbasis KOH dan minyak kanola. KOH korosif; produksi memerlukan SOP, APD, dan wadah yang sesuai. JWA adalah bahan pembasah/pendukung aplikasi, bukan otomatis pestisida mandiri.

Angka resep merupakan referensi dari materi JADAM, bukan jaminan bahwa setiap bahan lokal, air, varietas, dan kondisi Indonesia akan menghasilkan hasil yang identik.

## Aturan penjadwalan

- JMS/JLF dapat memiliki jadwal budidaya jika fase dan intervalnya telah diatur pada data master tanaman.
- JS/JHS berstatus **berdasarkan pengamatan**; tidak dibuat menjadi jadwal semprot otomatis.
- JWA berstatus **pendamping aplikasi** dan hanya relevan ketika larutan pasangan benar-benar digunakan.
- Tanggal mulai produksi dihitung dari tanggal penggunaan pertama dikurangi batas atas waktu proses. Sistem juga menampilkan batas mulai terakhir dari batas bawah waktu proses.
- Tugas produksi dan pemeriksaan batch dimasukkan ke agenda jika waktu proses sudah dikonfigurasi.
- Umur simpan tidak diisi secara universal. Catat batas pakai setelah uji stabilitas dan SOP penyimpanan.

## Kalibrasi lapangan

1. Pilih area ukur yang diketahui luasnya.
2. Gunakan alat dan pola aplikasi yang akan dipakai di lahan.
3. Ukur volume air yang dibutuhkan untuk membasahi target secara merata tanpa limpasan berlebihan.
4. Ulangi pengukuran pada fase tajuk berbeda bila kebutuhan berubah.
5. Simpan nilai L/ha pada Admin → Data Master JADAM → Kalibrasi aplikasi tanaman.
6. Uji rasio pengenceran dan fitotoksisitas skala kecil. Setelah ada SOP yang disetujui, ubah status rasio menjadi `tervalidasi`.

## Pengelolaan

Admin dapat mengubah profil dan kalibrasi pada halaman **Admin → Data Master JADAM**. Perubahan master tidak menimpa snapshot proyek lama secara diam-diam. Buka proyek terkait, masuk ke **Manajemen JADAM**, lalu pilih **Perbarui rencana dari Data Master**.

## Pengujian

Jalankan unit test dari root repository:

```bash
python -m unittest discover -s tests
```


## Siklus batch dan mutasi stok

- Perencanaan menampilkan kebutuhan konsentrat terjadwal, jumlah batch penuh (dibulatkan ke atas), volume produksi, potensi sisa, dan estimasi bahan untuk batch penuh. Nilai ini hanya tersedia jika volume aplikasi, rasio, dan ukuran resep acuan telah terisi/tervalidasi.
- Volume larutan kerja yang disemprot/disiram **berbeda** dari volume konsentrat yang diambil dari batch. Saat aplikasi memakai batch, isi keduanya secara terpisah.
- Setiap aplikasi yang memilih batch dan mencatat volume konsentrat membuat satu mutasi stok keluar. Sisa stok = volume produksi batch − seluruh mutasi keluar.
- Penghapusan catatan aplikasi menghapus mutasi yang terkait sehingga stok kembali. Riwayat aplikasi menampilkan batch sumber, konsentrat keluar, dan volume larutan kerja.
- Aplikasi lama tanpa batch tetap ditampilkan sebagai riwayat, tetapi tidak mengurangi stok karena sumber batch dan volume konsentratnya tidak diketahui. Catatan lama tidak diubah otomatis.
- Sistem menolak pengeluaran yang melebihi stok tersedia. Untuk menghindari ketidakakuratan, operator harus mencatat konsentrat aktual yang diambil, bukan volume air/larutan akhir.
- Stok saat ini adalah ledger pengeluaran, belum mencakup koreksi stok manual, tumpah/rusak, pemindahan antarproyek, maupun retur. Fitur penyesuaian stok dan evaluasi biaya per batch dapat menjadi iterasi berikutnya.
