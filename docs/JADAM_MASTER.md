# Data Master JADAM — Platform Rojokoyo

## Tujuan

Data Master JADAM memisahkan tiga hal:

1. **Profil input**: fungsi, bahan resep, ukuran batch acuan, waktu proses, indikator kesiapan, penyimpanan, rasio pengenceran, APD, dan sumber.
2. **Kalibrasi tanaman**: volume larutan kerja per hektare dan fase/hari aplikasi untuk tiap jenis tanaman.
3. **Rencana proyek**: snapshot hasil perhitungan saat proyek dibuat. Snapshot proyek lama dapat diperbarui dari halaman Manajemen JADAM.

## Kalkulator program dasar JADAM berbasis referensi

Kalkulator menambahkan program tanah yang dirujuk dari Youngsang Cho, *JADAM Organic Farming* (2016), bagian Soil Management, hlm. 214–217. Acuan kuantitas program pada buku adalah untuk 0,33 ha (3.300 m²), lalu diskalakan proporsional ke luas proyek.

### Soil Foundation Builder

Per paket program per 3.300 m²:
- JMS: 500 L
- Garam laut: 1,5 kg
- Phyllite solution: 60 L
- GC-JLF: 60 L

Buku menyebut pengulangan 3–4 kali dalam konteks persiapan tanah sebelum pindah tanam/pembungaan. Platform menyediakan pilihan 3 atau 4 kali. Pilihan tersebut bukan interval kalender otomatis dan harus disesuaikan dengan metode tanam serta fase tanaman.

### Basic Additional Fertilizer

Per paket program per 3.300 m²:
- JMS: 500 L
- Air laut: 60 L atau alternatif garam laut 1,5 kg
- Phyllite solution: 60 L
- GC-JLF: 30 L

Buku menyebut penggunaan berlanjut selama pertumbuhan, tetapi tidak memberikan satu jumlah pengulangan universal untuk semua tanaman. RojoKoyo menampilkan kebutuhan per aplikasi secara otomatis; total musim mengikuti catatan aplikasi aktual, bukan meminta petani menebak frekuensi.

### Rumus skala

`faktor_skala = luas_proyek_m2 / 3300`

`kebutuhan_per_aplikasi = kuantitas_referensi × faktor_skala`

`total_siklus = kebutuhan_per_aplikasi × jumlah_aplikasi`

Contoh lahan 200 m² (faktor 0,060606):
- Soil Foundation per aplikasi: JMS 30,303 L; garam laut 90,9 g; phyllite solution 3,636 L; GC-JLF 3,636 L.
- Basic Additional per aplikasi: JMS 30,303 L; air laut 3,636 L atau garam laut 90,9 g; phyllite solution 3,636 L; GC-JLF 1,818 L.

Angka di atas adalah hasil penskalaan paket program referensi. Soil Foundation menampilkan rentang total 3–4 aplikasi sesuai referensi. Basic Additional ditampilkan per aplikasi; total musim direkap dari pelaksanaan aktual. Kuantitas tersebut juga tidak boleh dicampur dengan konsentrasi semprot JS/JHS/JWA atau volume larutan semprot daun.

### Pengaturan pada platform

- Endpoint `GET /proyek/{id}/jadam/rencana` menyajikan program dasar dan kuantitas per aplikasi.
- Sistem menghitung kebutuhan per aplikasi dan rentang Soil Foundation 3–4 aplikasi dari master referensi.
- Basic Additional tidak meminta jumlah aplikasi baku karena referensi tidak menetapkan frekuensi universal; totalnya direkap dari catatan aplikasi aktual.
- Endpoint lama tetap tersedia untuk kompatibilitas data proyek yang sudah ada, tetapi bukan lagi alur utama antarmuka petani.
- Referensi: Youngsang Cho, *JADAM Organic Farming* (2016), hlm. 214–217. Situs penerbit/organisasi JADAM: https://en.jadam.kr/ .

Program dalam buku adalah kerangka pengelolaan tanah. Validasi kesesuaian metode, kondisi lahan, kualitas air, tanaman, dan cara aplikasi tetap diperlukan. Kalkulator tidak mengubah angka referensi menjadi jaminan hasil atau rekomendasi pestisida.

## Estimasi referensi semprot daun

Engine menampilkan estimasi terpisah dari program tanah dan dari kebutuhan terkalibrasi:

- JMS foliar: 10–20 L per 500 L larutan akhir.
- JS: 0,5–2 L per 500 L larutan akhir.
- JHS: 3–20 L per 500 L larutan akhir.
- JWA: 3–15 L per 500 L larutan akhir; untuk campuran JMS foliar, acuan khusus JWA adalah 3 L per 500 L.

Untuk estimasi awal luas lahan, platform memakai cakupan ilustratif 500 L larutan akhir untuk sekitar 3.300 m² (sekitar 1.515 L/ha). Volume larutan proyek dihitung proporsional terhadap luas. Ini bukan angka universal: tajuk, jarak tanam, alat, tekanan, dan teknik semprot dapat mengubah kebutuhan. Kalibrasi lapangan harus menggantikan asumsi ini.

Rentang konsentrasi dihitung per aplikasi. Total siklus untuk input kondisional tidak dipaksakan; keputusan aplikasi tetap berdasarkan pengamatan. JS/JHS tetap berbasis pengamatan dan identifikasi sasaran; JWA adalah pendamping bila perlu. Frekuensi yang diisi tidak mengubahnya menjadi instruksi aplikasi wajib atau jadwal otomatis.

Estimasi ini bersumber dari Youngsang Cho, *JADAM Organic Farming* (2016), hlm. 300–301; cakupan aplikasi dibahas pada hlm. 247–249. Sebelum aplikasi lakukan uji campuran, konsentrasi, dan uji tanda/fitotoksisitas pada sebagian kecil tanaman. JS/NaOH dan JWA/KOH memerlukan SOP, SDS, operator terlatih, serta APD. Platform tidak memberi instruksi pencampuran kimia.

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


## Perlakuan benih, semai, dan pindah tanam

- JMS **bukan bahan wajib media semai**. Gunakan media pembibitan yang matang, bersih, berdrainase dan beraerasi baik; jangan menambahkan JMS hanya karena template langkah semai lama pernah menyebutkannya.
- Perlakuan akar bibit sebelum pindah tanam menggunakan leaf mold water atau JMS encer adalah **opsional**, bukan prasyarat. Pilih berdasarkan kondisi bibit, kebersihan bahan, uji skala kecil, dan SOP lokal.
- Jadwal JMS terjadwal pada cabai rawit dan tomat diarahkan ke **persiapan tanah sebelum pindah tanam** (offset hari ke-20 pada template). Perlakuan akar pada hari pindah tanam (offset hari ke-30) dicatat sebagai kegiatan berdasarkan pengamatan/keputusan operator, bukan kebutuhan otomatis.
- Rasio pengenceran JMS di master masih berstatus contoh yang perlu validasi. Sistem tidak boleh menganggap 1:20 sebagai dosis baku atau menghitung kebutuhan konsentrat dari rasio tersebut sebelum kalibrasi dan validasi lokal.
- Kangkung memiliki jadwal JMS pada persiapan bedengan; karena ditanam langsung, tidak ada tahap perlakuan akar bibit tray.

Angka hari pada template adalah titik awal perencanaan, bukan rekomendasi universal untuk semua varietas, media, suhu, dan kondisi lahan. Sesuaikan tanggal pindah tanam dengan umur serta mutu bibit aktual.


## Audit praktik JADAM pada rencana kerja tanaman

Rencana kerja tanaman adalah kerangka budidaya yang menggabungkan praktik agronomi umum dan input JADAM; bukan berarti setiap langkah merupakan resep baku JADAM. Tanggal hari-ke pada template adalah titik pemeriksaan awal dan harus disesuaikan dengan fase tanaman aktual.

### Prinsip penjadwalan input

- **JMS / soil foundation:** tempatkan sebagai evaluasi pengelolaan biologi tanah sebelum pindah tanam dan pada fase pertumbuhan penting seperti menjelang pembungaan. Jangan otomatis menjadwalkan jumlah aplikasi atau volume yang sama untuk semua tanaman. Catat aplikasi hanya jika metode, kebutuhan, konsentrasi, dan volume sudah ditentukan melalui validasi lokal.
- **Perlakuan benih/akar:** leaf mold water atau JMS encer dapat dipertimbangkan sebagai perlakuan opsional sesuai metode JADAM dan kondisi bibit. JMS bukan bahan wajib campuran media tray.
- **JLF:** tidak ada satu formulasi atau rasio pengenceran universal. Evaluasi kebutuhan nutrisi berdasarkan bahan baku resep, kondisi tanaman, tanah, dan riwayat pemupukan. Aplikasi aktual harus dicatat; jangan membuat pengulangan otomatis setiap 7 hari tanpa dasar uji.
- **JS dan JHS:** gunakan setelah identifikasi sasaran hama/penyakit dan pengamatan lapangan, bukan sebagai semprotan kalender otomatis. Uji campuran, konsentrasi, dan fitotoksisitas pada sebagian kecil tanaman terlebih dahulu.
- **JWA:** bahan pembasah/pendukung. Gunakan hanya jika dibutuhkan dan kompatibel dengan larutan sasaran; bukan input wajib setiap kali penyemprotan.
- **Kompos, mulsa, drainase, rotasi, pemangkasan, ajir, penyiraman, dan panen:** merupakan praktik agronomi umum yang mendukung sistem budidaya; bukan formula khusus JADAM. Sesuaikan dengan jenis tanaman, analisis tanah, iklim, dan kondisi kebun.

### Perilaku Planner dan Checklist

Mode `berdasarkan_pengamatan` menandai jendela evaluasi, bukan perintah untuk melakukan aplikasi otomatis. Sistem tidak menghitung kebutuhan stok atau produksi batch dari fase tersebut sampai operator mencatat aplikasi aktual dan parameter sudah tervalidasi. Mode `pendamping_aplikasi` untuk JWA juga tidak membuat aplikasi mandiri.

Migrasi database memperbarui tugas terbuka dari template lama yang menjadwalkan JLF atau pestisida secara rutin. Tugas yang sudah selesai tetap disimpan sebagai riwayat. Setelah pembaruan master, snapshot proyek perlu diperbarui dari halaman Manajemen JADAM agar rencana input ikut memakai konfigurasi baru.


### Referensi resmi JADAM yang digunakan untuk audit

- Youngsang Cho, **High yield is determined by early root settlement**: pengairan bermuatan JMS, JLF, sea salt, dan rock dust secara intensif sebelum pindah tanam atau pembungaan.
- Youngsang Cho, **JADAM Lecture Part 6 — Soil foundation**: menjelaskan soil foundation sebagai aplikasi JMS, sea salt, rock dust, air, dan JLF melalui irigasi sebelum pindah tanam atau fase sprouting/flowering.
- JADAM, **JADAM, Leaf mold soil** (2025): perlakuan bibit dengan air leaf mold sebelum penanaman.
- Youngsang Cho, **JADAM Natural Pesticide / JNP solutions**: wajib melakukan mixture test, concentration test, dan phytotoxicity/mark test sebelum aplikasi.

Tautan:
- https://en.jadam.kr/news/articleView.html?idxno=10322
- https://en.jadam.kr/news/articleView.html?idxno=10861
- https://en.jadam.kr/news/articleView.html?idxno=10879
- https://en.jadam.kr/news/articleView.html?idxno=10339


### Batas validasi

JADAM memberi kerangka pengelolaan tanah dan input, tetapi tidak menetapkan bahwa satu jadwal, konsentrasi, atau volume berlaku untuk semua varietas dan kondisi lahan. Nilai kalibrasi tetap `null` sampai ada pengukuran dan uji lapangan. Gunakan label produk, SOP, SDS, dan operator terlatih untuk input yang mengandung bahan korosif seperti NaOH atau KOH.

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


## Prediksi per fase, rekomendasi stok, dan evaluasi rencana

Kalibrasi tanaman mendukung dua bentuk konfigurasi:

1. **Format lama (kompatibel)**: satu objek jadwal per input, dengan `hari_pertama`, `ulang_hari`, `hari_terakhir`, `mode`, dan opsional `volume_larutan_liter_per_ha`.
2. **Format fase**: objek input memiliki properti `fases` berupa daftar fase. Setiap fase dapat memiliki nama `fase`, rentang hari, interval, mode, dan volume L/ha sendiri. Contoh struktur:

```json
{
  "JMS": {
    "fases": [
      {
        "fase": "Vegetatif",
        "hari_pertama": 20,
        "ulang_hari": 10,
        "hari_terakhir": 40,
        "mode": "terjadwal",
        "volume_larutan_liter_per_ha": 800
      },
      {
        "fase": "Generatif",
        "hari_pertama": 50,
        "ulang_hari": 10,
        "hari_terakhir": 80,
        "mode": "terjadwal",
        "volume_larutan_liter_per_ha": 1200
      }
    ]
  }
}
```

Angka pada contoh JSON hanya ilustrasi struktur, bukan dosis budidaya. Volume L/ha wajib diisi dari kalibrasi alat pada fase dan tajuk yang sesuai. Jika nilai fase kosong, sistem tidak mengarang kebutuhan.

### Ringkasan stok dan rekomendasi produksi

Endpoint `GET /proyek/{id}/jadam/ringkasan-stok` membandingkan total kebutuhan konsentrat pada snapshot rencana dengan stok batch berstatus `siap_digunakan`. Batch menunggu pemeriksaan, tidak layak, atau melewati batas pakai tidak dihitung sebagai stok tersedia.

- Kekurangan = maksimum(0, kebutuhan konsentrat − stok layak).
- Batch tambahan = pembulatan ke atas(kekurangan / ukuran batch acuan).
- Volume produksi disarankan = batch tambahan × ukuran batch acuan.
- Estimasi bahan produksi = bahan resep acuan × batch tambahan.

Jika kebutuhan belum dapat dihitung karena kalibrasi/rasio belum tervalidasi, status ditampilkan sebagai `belum_dapat_dihitung`. JLF yang belum memiliki resep dan ukuran batch tidak akan diberi rekomendasi bahan/batch palsu.

Tombol **Gunakan rekomendasi** mengisi formulir produksi dengan jenis input dan volume produksi yang disarankan. Petani tetap harus mencatat volume aktual yang benar-benar diproduksi dan melakukan pemeriksaan batch.

### Evaluasi rencana dibanding realisasi

Endpoint evaluasi menambahkan rencana volume larutan/konsentrat, selisih realisasi, dan persentase realisasi volume kerja. Catatan aplikasi tanpa batch tidak dapat dihitung sebagai pengeluaran konsentrat; sistem mempertahankan nilai aktual ledger apa adanya.

Perbandingan volume bukan penilaian efektivitas agronomis. Evaluasi hasil tanaman memerlukan pengamatan kondisi tanaman, sasaran gangguan, cuaca, petak pembanding, serta data hasil panen.

### Pengujian tambahan

Jalankan:

```bash
python -m unittest discover -s tests
```

Test mencakup kalkulasi luas/pengenceran, fase dengan volume berbeda, perlakuan rasio belum tervalidasi, jadwal kondisional, serta rekomendasi produksi berdasarkan stok batch layak.


## Recommendation-driven farming dan gudang pusat JADAM

### Alur pembuatan proyek

1. Petani memasukkan informasi dasar: tanaman, luas lahan, sumber air, dan tanggal acuan mulai persiapan (opsional).
2. Data lahan tambahan seperti lokasi, tekstur tanah, drainase, pH hasil pengukuran, dan riwayat tanaman bersifat opsional.
3. Endpoint `POST /proyek/rekomendasi` mengembalikan estimasi tanggal semai, pindah tanam/tanam langsung, panen, analisis kelengkapan data lahan, rencana JADAM, serta pemeriksaan awal stok pusat.
4. Petani meninjau rekomendasi. Proyek dibuat melalui `POST /proyek` dengan `jadwal_dikonfirmasi=true` setelah petani menyetujuinya.
5. Data pH atau kesuburan tidak pernah disimpulkan dari lokasi/jenis tanah saja. Nilai yang belum diukur tetap kosong.

Tanggal rekomendasi diturunkan dari `hari_persiapan`, metode tanam, dan langkah fase tanaman pada master. Tanggal tersebut adalah estimasi dari data master, bukan prakiraan cuaca atau jaminan bibit siap pindah tanam. Pemeriksaan bibit dan kesiapan lahan tetap dilakukan sebelum pelaksanaan.

Untuk tanaman dengan metode semai, pratinjau proyek menampilkan referensi soil foundation JMS sebanyak 3–4 aplikasi sebelum pindah tanam. Sistem sengaja belum membuat tanggal/interval otomatis karena interval kalender dan volume perlu aturan khusus tanaman serta validasi lokal. Jeda 2–3 hari tidak diperlakukan sebagai aturan universal. Tanaman dengan tanam langsung memerlukan aturan tersendiri dan tidak menyalin jadwal pindah tanam.

### Gudang pusat

- `JadamBatchPusat` menyimpan batch di satu lokasi bersama per akun pengguna.
- `GET /inventori/jadam` menampilkan batch; `POST /inventori/jadam/batch` mencatat batch baru.
- `GET /inventori/jadam/proyeksi` menyusun kebutuhan per tanggal dari fase yang benar-benar terjadwal dan memiliki volume/rasio terhitung.
- Batch dengan status mutu layak dan tanggal siap aktual dihitung sebagai stok siap. Batch yang baru memiliki perkiraan siap ditampilkan sebagai pasokan masa depan, bukan stok siap.
- Fase berdasarkan pengamatan atau kalibrasi yang belum tersedia tidak dipaksakan menjadi kebutuhan kuantitatif.
- Waktu mulai produksi dihitung dari tanggal kebutuhan dikurangi `waktu_proses_hari_max` yang dikonfigurasi pada profil input. Jika lead time belum tersedia, tanggal produksi tidak ditebak.

**Batas implementasi saat ini:** batch pusat dan proyeksi lintas proyek sudah tersedia sebagai fondasi. Reservasi/alokasi batch ke proyek, pengeluaran stok pusat otomatis ketika aplikasi dicatat, retur/koreksi stok, dan penanganan konflik alokasi belum dihubungkan ke ledger aplikasi lama yang masih menyimpan batch per proyek. Jangan mencampur stok pusat dengan stok batch proyek sampai tahap integrasi ledger selesai.

### Migrasi database

Saat aplikasi mulai, kolom `data_lahan` dan `jadwal_dikonfirmasi` ditambahkan secara kompatibel pada tabel proyek SQLite lama. Tabel batch gudang pusat dibuat melalui metadata SQLModel. Untuk deployment database selain SQLite, gunakan migrasi database yang sesuai sebelum deploy.

### Pengujian

Jalankan dari root repository:

```bash
python -m unittest discover -s tests
```


## JADAM Production Rule Engine

### Tujuan dan alur

Engine memisahkan empat hal: prediksi kebutuhan, kebijakan stok, rekomendasi produksi, dan konfirmasi petani. Rekomendasi tidak otomatis menjalankan proses biologis/kimia atau menyatakan input harus diaplikasikan.

1. Sistem mengumpulkan kebutuhan dari semua proyek.
2. Hanya fase `terjadwal` yang memiliki volume/rasio terhitung masuk forecast kuantitatif.
3. Kebutuhan berbasis pengamatan (JS/JHS dan fase kondisional lain) tidak dipaksakan menjadi jadwal semprot. Petani dapat menetapkan target stok/cadangan agar bahan siap saat diagnosis menunjukkan perlu.
4. Stok siap, pasokan batch mendatang, target stok, dan safety stock dibandingkan per jenis input/resep.
5. Sistem menghitung kekurangan, pembulatan batch, tanggal mulai, dan target siap jika ukuran batch serta lead time tersedia.
6. Petani mengonfirmasi rencana produksi. Order yang dikonfirmasi dapat dimulai sebagai batch aktual yang berstatus belum diperiksa.
7. Batch hanya menjadi stok siap setelah pemeriksaan mutu dan tanggal siap aktual dicatat.

### Kebijakan produksi

Tabel `JadamProductionPolicy` menyimpan:
- `target_stock_liter`: target stok minimum untuk kesiapan operasional.
- `safety_stock_liter`: cadangan yang ditambahkan pada kebutuhan/target.
- `batch_size_liter`: ukuran batch yang ditetapkan pengguna dari kapasitas wadah dan SOP aktual.
- `lead_time_hari`: waktu proses yang ditetapkan/ditinjau pengguna; bila kosong, engine hanya memakai lead time master jika tersedia.
- `buffer_hari`: buffer waktu operasional.
- `horizon_hari`: jendela forecast mulai dari kebutuhan terjadwal terdekat (default 30 hari). Engine tidak mendorong produksi seluruh kebutuhan satu musim pada awal siklus; kebutuhan di luar horizon akan muncul ketika jendela bergeser/forecast diperbarui.
- Untuk JS/JWA: konfirmasi produksi diblokir kecuali operator terlatih, SOP kimia terverifikasi, dan SDS tersedia.

JLF dan JHS wajib dibedakan berdasarkan `resep_key`. Varian JLF dari bahan baku berbeda dan JHS dari herbal berbeda tidak boleh digabung sebagai stok homogen.

### Formula

```text
kebutuhan_terukur = kebutuhan terjadwal dalam horizon forecast
target = max(target_stok, kebutuhan_terukur) + safety_stock
tersedia_proyeksi = stok_siap + pasokan_batch_mendatang
kekurangan = max(0, target - tersedia_proyeksi)
jumlah_batch = ceil(kekurangan / ukuran_batch)
volume_produksi = jumlah_batch * ukuran_batch
tanggal_mulai = max(hari_ini, tanggal_kebutuhan - lead_time - buffer)
```

Jika ukuran batch atau lead time belum diketahui, sistem menampilkan kekurangan tetapi tidak menebak jumlah batch/tanggal mulai. Untuk kebutuhan kondisional tanpa target stok yang dikonfigurasi, engine tidak membuat forecast kuantitatif.

### Endpoint

- `GET /inventori/jadam/kebijakan`: daftar kebijakan produksi.
- `POST /inventori/jadam/kebijakan`: simpan/perbarui kebijakan per jenis dan resep.
- `GET /inventori/jadam/rencana-produksi`: rekomendasi produksi.
- `POST /inventori/jadam/rencana-produksi/konfirmasi`: petani mengonfirmasi rekomendasi menjadi order.
- `GET /inventori/jadam/rencana-produksi/daftar`: daftar order.
- `POST /inventori/jadam/rencana-produksi/{id}/mulai`: mulai order dan membuat batch aktual status belum diperiksa.

### Batas dan keselamatan

- Forecast kuantitatif saat ini menjumlahkan kebutuhan per jenis input dari proyek. Untuk JLF/JHS, resep dipisahkan pada stok dan kebijakan, tetapi pemetaan kebutuhan tanaman ke resep JLF/JHS belum otomatis; beberapa kebijakan resep untuk satu jenis akan diberi status perlu pemetaan resep.
- Pasokan batch masa depan dihitung untuk varian resep yang sama, tetapi kapasitas produksi, ketersediaan bahan baku, tenaga kerja, dan konflik jadwal operator belum dimodelkan.
- Tanggal produksi merupakan target perencanaan, bukan jaminan batch siap. Batch harus melewati pemeriksaan aktual.
- JS memakai NaOH dan JWA memakai KOH. Sistem mensyaratkan operator terlatih, SOP dan SDS sebelum konfirmasi order; ini bukan pengganti penilaian keselamatan kerja atau SOP lokal. Sistem tidak memberikan petunjuk pencampuran kimia.
- Untuk JLF, resep dan lama proses bergantung bahan baku. Jangan menetapkan lead time generik tanpa pencatatan dan validasi batch lokal.
- Umur simpan tidak diasumsikan. Batch yang melewati batas pakai tidak masuk stok siap.


### Siklus batch produksi dan pemeriksaan mutu

- Setelah order dikonfirmasi, tombol **Mulai produksi & buat batch** membuat batch pusat aktual berstatus `belum_diperiksa` dan mengubah order menjadi `dalam_proses`.
- Operator harus menyelesaikan proses berdasarkan SOP input yang dipilih dan mencatat hasil aktual.
- Endpoint `PATCH /inventori/jadam/batch/{batch_id}` digunakan untuk menyimpan hasil pemeriksaan. Status `layak` wajib disertai tanggal siap aktual.
- Batch dari order yang lolos pemeriksaan mengubah order menjadi `selesai`; batch yang dinyatakan tidak layak mengubah order menjadi `gagal_qc`.
- Tombol UI hanya membantu pencatatan. Tanggung jawab pemeriksaan mutu tetap pada operator; klik tombol bukan bukti otomatis bahwa batch aman atau efektif.
- Migrasi SQLite menambahkan kolom `production_order_id` pada tabel batch pusat versi awal dan indeks unik agar satu order tidak menghasilkan batch ganda.


## Panduan Kegiatan JADAM untuk petani

Halaman utama proyek `/pertanian/{id}/jadam` adalah panduan operasional untuk petani. Halaman teknis lama dipindahkan ke `/pertanian/{id}/jadam/manajemen`.

Panduan proyek menampilkan:
- kegiatan JADAM/budidaya dari kalender tanaman;
- tanggal persiapan produksi jika lead time master tersedia;
- pengingat pemeriksaan kesiapan untuk input kondisional (bukan instruksi aplikasi);
- estimasi kebutuhan yang hanya dihitung jika volume aplikasi dan rasio input memiliki dasar tervalidasi;
- tautan ke pengelolaan stok, batch, pemeriksaan mutu, dan catatan aplikasi.

Input kondisional tetap membutuhkan pengamatan untuk keputusan aplikasi. Pengingat persiapan stok tidak berarti input harus langsung diproduksi atau diaplikasikan. Untuk JLF/JHS, resep harus dipilih per bahan/varian. Jika waktu proses belum tervalidasi, sistem tidak membuat tanggal produksi yang seolah pasti.

## Asisten AI JADAM (opsional, Ollama lokal)

Endpoint `POST /proyek/{proyek_id}/jadam/asisten` menerima pertanyaan petani dan mengirimkannya bersama konteks proyek/rencana ke Ollama. Mesin aturan tetap menjadi sumber perhitungan; AI hanya membantu menjelaskan dan menyusun langkah belajar.

Konfigurasi lingkungan:
- `OLLAMA_BASE_URL`: default `http://127.0.0.1:11434`.
- `OLLAMA_MODEL`: default `qwen2.5-coder:7b`.

Pastikan Ollama berjalan pada mesin yang dapat diakses oleh proses backend dan model tersedia (misalnya `ollama pull qwen2.5-coder:7b`). Jika backend berjalan di container/mesin berbeda, sesuaikan `OLLAMA_BASE_URL` agar menunjuk ke host Ollama. Asisten tidak tersedia jika Ollama tidak dapat dijangkau; panduan berbasis rule engine tetap dapat digunakan.

Prompt AI membatasi pembuatan dosis/resep/umur simpan tanpa data, melarang instruksi pencampuran NaOH/KOH, dan mengarahkan pengguna ke SOP, SDS, operator terlatih, APD, serta uji skala kecil. Jawaban AI tetap perlu ditinjau dan bukan pengganti validasi agronomi.


## Estimasi satu siklus dan checklist per fase

Estimasi kebutuhan input pada pratinjau proyek dan halaman detail mencakup seluruh fase yang dikonfigurasi pada rencana tanaman sampai panen. Total konsentrat hanya tersedia jika volume aplikasi dan rasio konsentrat-air berstatus tervalidasi. Fase berbasis pengamatan dan pendamping tidak ditambahkan sebagai konsumsi terjadwal.

Checklist JADAM disusun per fase:
- Input terjadwal: tugas mulai persiapan hanya dibuat jika waktu proses master tersedia; tugas pemeriksaan mutu batch dibuat pada tanggal penggunaan yang direncanakan.
- Input berbasis pengamatan: checklist mengingatkan petani meninjau kebutuhan dan kondisi tanaman. Ini bukan instruksi memproduksi atau mengaplikasikan input.
- Input pendamping: checklist meminta petani menilai kebutuhan dan kompatibilitas, bukan membuat stok otomatis.
- Bila waktu proses belum tersedia, sistem tidak mengarang tanggal mulai produksi. Lengkapi parameter waktu proses dari SOP dan pencatatan batch lokal.

Tugas terbuka disinkronkan dengan rencana terbaru. Tugas yang telah selesai dipertahankan sebagai riwayat dan tidak dipindahkan saat master diperbarui.

**Batas biaya yang masih berlaku:** RAB itemized proyek dan pengaitan biaya aktual ke item anggaran sudah tersedia. Namun, kuantitas kebutuhan JADAM dari planner belum otomatis diubah menjadi item RAB, dan harga pokok per liter per resep belum dihitung dari biaya bahan, tenaga, energi, wadah, serta hasil batch aktual. Jangan mengubah estimasi volume JADAM menjadi biaya rupiah tanpa data harga dan biaya produksi batch yang tercatat.


## Anggaran rinci proyek dan pengaitan realisasi biaya

Setiap proyek dapat menyimpan rincian anggaran melalui tabel `AnggaranProyek`. Satu item mencatat kategori, fase, nama kebutuhan, kode input JADAM opsional, kuantitas, satuan, harga satuan, dan catatan.

- `GET /proyek/{id}/anggaran`: daftar anggaran beserta total estimasi per item, aktual yang ditautkan, dan selisih.
- `POST /proyek/{id}/anggaran`: menambah item anggaran. Total item = kuantitas × harga satuan.
- `DELETE /anggaran/{item_id}`: menghapus item yang belum dipakai biaya aktual.
- `POST /proyek/{id}/biaya`: biaya aktual dapat dihubungkan ke `anggaran_id`. Sistem memvalidasi kepemilikan proyek dan kesesuaian kategori.
- `GET /proyek/{id}/laporan`: menampilkan rincian estimasi per item, biaya aktual tertaut, dan selisih.

Biaya aktual lama tetap dipertahankan dan `anggaran_id` bernilai kosong sampai pengguna mengaitkannya. Tidak ada penautan otomatis berdasarkan kemiripan nama agar histori biaya tidak salah klasifikasi.

Harga satuan nol diperbolehkan untuk bahan yang tersedia sendiri atau tidak dibeli. Namun, tenaga kerja, transportasi, energi, wadah, dan biaya proses tetap perlu dicatat bila ingin menghitung biaya ekonomi secara penuh. Rincian anggaran ini belum otomatis mengambil kuantitas dari kalkulator kebutuhan input; pengaitan kuantitas dan harga resep JADAM ke RAB otomatis merupakan tahap integrasi berikutnya.
