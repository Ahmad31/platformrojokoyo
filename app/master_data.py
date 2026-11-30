"""
DATA MASTER v1 - titik awal konservatif, WAJIB divalidasi dengan data lokal.
Semua angka "per_ha" diskalakan otomatis oleh engine sesuai luas lahan.
Hari (offset) dihitung dari tanggal_mulai (hari 0 = mulai persiapan lahan).
"""

UPAH_HOK = 80_000            # Rp per hari orang kerja
HARGA_AIR_BELI_M3 = 5_000    # Rp per m3 (air beli)
BIAYA_AIR_SENDIRI_M3 = 400   # Rp per m3 (listrik/BBM pompa)
CONTINGENCY = 0.10           # cadangan biaya tak terduga

# Master profil input JADAM. Parameter proses yang belum tervalidasi sengaja None
# agar sistem meminta kalibrasi lokal dan tidak mengarang resep/umur simpan.
JADAM_MASTER = {
    "JMS": {
        "nama": "JADAM Microorganism Solution",
        "fungsi": "Inokulan mikroorganisme untuk mendukung aktivitas biologis tanah/media.",
        "kategori": "biologi",
        "bahan_resep": [],
        "status_resep": "perlu_validasi_lokal",
        "proses": "Metode JADAM menggunakan leaf mold soil dan air lunak; rincian bahan dan rasio harus diisi dari SOP yang dipilih.",
        "indikator_kesiapan": ["Tidak berbau busuk menyengat yang tidak sesuai proses", "Aktivitas/foam dan kondisi kultur dinilai sesuai SOP", "Tidak ada kontaminasi yang terlihat"],
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None, "penyimpanan": "Catat kondisi wadah, suhu, dan tanggal; tentukan batas pakai melalui SOP dan pemeriksaan batch.",
        "rasio_konsentrat_air": {"bagian_konsentrat": 1, "bagian_air": 20, "status": "contoh_master_perlu_validasi"},
        "apd": "Gunakan kebersihan alat dan wadah; hindari kontaminasi silang.",
    },
    "JLF": {
        "nama": "JADAM Liquid Fertilizer",
        "fungsi": "Ekstrak/fermentasi bahan organik lokal sebagai input nutrisi.",
        "kategori": "nutrisi",
        "bahan_resep": [],
        "status_resep": "perlu_validasi_lokal",
        "proses": "Bahan, rasio air, kondisi anaerob, dan lama proses bergantung bahan baku; isi sesuai SOP yang digunakan.",
        "indikator_kesiapan": ["Proses dan bahan tercatat", "Perubahan fisik/odor sesuai SOP bahan", "Tidak ada kontaminasi yang tidak diinginkan"],
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None, "penyimpanan": "Catat wadah, suhu, dan kondisi; jangan menetapkan umur simpan generik.",
        "rasio_konsentrat_air": {"bagian_konsentrat": 1, "bagian_air": 20, "status": "contoh_master_perlu_validasi"},
        "apd": "Gunakan sarung tangan dan kebersihan kerja; hindari wadah tertutup bertekanan.",
    },
    "JS": {
        "nama": "JADAM Sulfur",
        "fungsi": "Input berbasis sulfur untuk sasaran hama/penyakit tertentu sesuai label dan SOP.",
        "kategori": "perlindungan_kondisional",
        "bahan_resep": [],
        "status_resep": "perlu_validasi_dan_sop_keselamatan",
        "proses": "Jangan membuat resep otomatis. Bahan alkali/kaustik dan proses pemanasan memerlukan SOP resmi, APD, dan pengendalian risiko.",
        "indikator_kesiapan": ["Komposisi dan batch sesuai SOP tervalidasi", "Wadah dan label utuh", "Uji kompatibilitas dan fitotoksisitas skala kecil"],
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None, "penyimpanan": "Ikuti SOP tervalidasi dan label keselamatan; simpan terkunci dan terpisah dari pangan/pakan.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_sop"},
        "apd": "APD kimia lengkap sesuai SDS/SOP; jangan campur dengan asam atau bahan lain tanpa verifikasi.",
    },
    "JHS": {
        "nama": "JADAM Herbal Solution",
        "fungsi": "Ekstrak herbal untuk sasaran organisme pengganggu tertentu; hanya berdasarkan hasil pemantauan.",
        "kategori": "perlindungan_kondisional",
        "bahan_resep": [],
        "status_resep": "perlu_validasi_lokal",
        "proses": "Jenis tanaman, bagian tanaman, rasio bahan, ekstraksi, dan stabilitas harus dicatat per resep.",
        "indikator_kesiapan": ["Bahan dan proses teridentifikasi", "Tidak ada kontaminasi", "Uji fitotoksisitas pada beberapa tanaman sebelum penggunaan luas"],
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None, "penyimpanan": "Umur simpan belum ditetapkan; isi setelah uji stabilitas dan SOP penyimpanan.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_sop"},
        "apd": "Sarung tangan dan pelindung mata sesuai bahan ekstrak.",
    },
    "JWA": {
        "nama": "JADAM Wetting Agent",
        "fungsi": "Bahan pembasah/penyebar untuk membantu pemerataan larutan; bukan pestisida mandiri.",
        "kategori": "bahan_pendukung",
        "bahan_resep": [],
        "status_resep": "perlu_validasi_lokal",
        "proses": "Bahan dan konsentrasi harus sesuai SOP; kompatibilitas dengan input lain diuji terpisah.",
        "indikator_kesiapan": ["Larutan homogen sesuai SOP", "Tidak ada pemisahan/kerusakan yang tidak normal", "Uji kompatibilitas campuran"],
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None, "penyimpanan": "Catat wadah, kondisi, dan tanggal; jangan mengasumsikan umur simpan universal.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_sop"},
        "apd": "Gunakan sarung tangan dan hindari kontak mata.",
    },
}


# Kalibrasi aplikasi per tanaman. Isi setelah uji alat dan metode aplikasi di lapangan.
# None berarti belum dapat dihitung; sistem tidak mengasumsikan volume semprot/ha.
JADAM_KALIBRASI_TANAMAN = {
    "cabai_rawit": {
        "volume_larutan_liter_per_ha": None,
        "metode_kalibrasi": "Ukur volume air yang benar-benar dibutuhkan untuk membasahi area uji dengan alat dan pola aplikasi yang akan dipakai.",
        "aplikasi": {
            "JMS": {"hari_pertama": 20, "ulang_hari": 0, "hari_terakhir": 20, "mode": "terjadwal"},
            "JLF": {"hari_pertama": 37, "ulang_hari": 7, "hari_terakhir": 150, "mode": "terjadwal"},
            "JS": {"hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "berdasarkan_pengamatan"},
            "JHS": {"hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "berdasarkan_pengamatan"},
            "JWA": {"hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "pendamping_aplikasi"},
        },
    },
    "kangkung": {
        "volume_larutan_liter_per_ha": None,
        "metode_kalibrasi": "Ukur volume air aktual untuk luas bedeng yang diuji; jangan menyalin angka tanaman lain.",
        "aplikasi": {
            "JMS": {"hari_pertama": 10, "ulang_hari": 0, "hari_terakhir": 10, "mode": "terjadwal"},
            "JLF": {"hari_pertama": 21, "ulang_hari": 7, "hari_terakhir": 35, "mode": "terjadwal"},
            "JHS": {"hari_pertama": 21, "ulang_hari": 0, "hari_terakhir": 35, "mode": "berdasarkan_pengamatan"},
            "JWA": {"hari_pertama": 21, "ulang_hari": 0, "hari_terakhir": 35, "mode": "pendamping_aplikasi"},
        },
    },
    "tomat": {
        "volume_larutan_liter_per_ha": None,
        "metode_kalibrasi": "Kalibrasi volume semprot pada fase vegetatif dan generatif; tajuk berubah sehingga catat kondisi saat pengukuran.",
        "aplikasi": {
            "JMS": {"hari_pertama": 20, "ulang_hari": 0, "hari_terakhir": 20, "mode": "terjadwal"},
            "JLF": {"hari_pertama": 37, "ulang_hari": 7, "hari_terakhir": 140, "mode": "terjadwal"},
            "JS": {"hari_pertama": 55, "ulang_hari": 0, "hari_terakhir": 95, "mode": "berdasarkan_pengamatan"},
            "JHS": {"hari_pertama": 55, "ulang_hari": 0, "hari_terakhir": 95, "mode": "berdasarkan_pengamatan"},
            "JWA": {"hari_pertama": 55, "ulang_hari": 0, "hari_terakhir": 95, "mode": "pendamping_aplikasi"},
        },
    },
}


CROPS = {
    "cabai_rawit": {
        "nama": "Cabai rawit",
        "jenis": "sayuran buah",
        "tanam": {
            "metode": "semai", "lebar_bedeng_cm": 100, "lebar_parit_cm": 40,
            "jarak_dalam_baris_cm": 50, "jarak_antar_baris_cm": 60, "tepi_bedeng_cm": 10,
            "persen_tepi_lahan": 5, "jalur_ujung_m": 1, "tanaman_per_titik": 1,
            "cadangan_persen": 10, "persen_hidup_semai": 90, "daya_kecambah_persen": 85,
            "biji_per_gram": 160, "sel_per_tray": 105, "elastisitas_hasil": 0.6,
        },
        "hari_persiapan": 30,      # tanggal_mulai -> tanam (termasuk semai 25 hari)
        "hari_ke_panen": 85,       # tanam -> panen perdana
        "durasi_panen": 90,        # lama masa panen berulang
        "hasil_kg_per_ha": 8_000,
        "harga_kg": 35_000,
        "susut_persen": 5, "biaya_pascapanen_per_kg": 800,
        "air_m3_per_ha": 5_000,
        "hok_per_ha": 400,
        "biaya_benih_per_ha": 600_000,
        "biaya_input_per_ha": 1_500_000,
        "kebutuhan": [
            {"kategori": "pupuk", "nama": "Kompos / pupuk kandang matang", "per_ha": 10_000, "satuan": "kg",
             "catatan": "Pupuk dasar. Idealnya dari kotoran ternak sendiri."},
            {"kategori": "pupuk", "nama": "JMS (stok)", "per_ha": 100, "satuan": "liter",
             "catatan": "Kultur 3-5 hari dari serasah hutan/bambu + garam laut + kentang rebus."},
            {"kategori": "pupuk", "nama": "JLF (stok)", "per_ha": 250, "satuan": "liter",
             "catatan": "Fermentasi gulma 14-21 hari; disiram/semprot 1:20 tiap 7-10 hari."},
            {"kategori": "pestisida", "nama": "JS (sulfur JADAM)", "per_ha": 10, "satuan": "liter",
             "catatan": "Jamur dan tungau, encer 1:500-1:1000. Pakai APD (soda api)."},
            {"kategori": "pestisida", "nama": "JHS (herbal)", "per_ha": 20, "satuan": "liter",
             "catatan": "Pengusir kutu daun, thrips; campur JWA sebagai perekat."},
            {"kategori": "pestisida", "nama": "JWA (sabun perekat)", "per_ha": 8, "satuan": "liter",
             "catatan": "Sekitar 1:1000 pada larutan semprot."},
            {"kategori": "lahan", "nama": "Jerami / mulsa organik", "per_ha": 3_000, "satuan": "kg",
             "catatan": "Menekan gulma dan menjaga kelembapan."},
        ],
        "langkah": [
            (0, "Persiapan lahan", "Bersihkan gulma dan kumpulkan sebagai bahan JLF. Olah minimum (cangkul/rotary dangkal), jaga struktur tanah."),
            (0, "Produksi input JADAM", "Mulai kultur JMS dan fermentasi JLF (siap 14-21 hari). Siapkan JS dan JHS."),
            (5, "Semai", "Semai di tray dengan media sekam + kompos + JMS encer. Lama semai ~25 hari."),
            (20, "Bedengan & pupuk dasar", "Buat bedengan lebar 100 cm, tinggi 30 cm. Tebar kompos, siram JMS 1:20, pasang mulsa jerami."),
            (30, "Pindah tanam", "Tanam bibit 4-5 daun, jarak 50x60 cm. Siram JMS encer sebagai starter."),
            (37, "Pemeliharaan awal", "Sulam bibit mati, bersihkan gulma."),
            (37, "Siram JLF 1:20", "Siram/semprot JLF 1:20 pada tanah dan daun (interval 7-10 hari).", 7, 150),
            (45, "Ajir & pemangkasan", "Pasang ajir. Pangkas tunas air di bawah cabang pertama."),
            (60, "Semprot JS + JHS + JWA", "Pencegahan jamur dan hama, pagi atau sore (interval 7-10 hari).", 7, 110),
            (115, "Panen perdana", "Petik buah merah, 2-3 kali seminggu. Lanjutkan JLF tiap 10 hari."),
        ],
        "limbah": [
            {"limbah": "Batang dan daun pasca panen", "pengolahan": "Cacah, jadikan kompos 45-60 hari atau mulsa.", "nilai_per_ha": 800_000},
            {"limbah": "Buah afkir/busuk", "pengolahan": "Fermentasi jadi bahan JHS (pestisida nabati).", "nilai_per_ha": 200_000},
        ],
        "pasca_panen": [
            "Cabut sisa tanaman, cacah, kembalikan ke lahan sebagai kompos atau mulsa.",
            "Tanam pupuk hijau/legum (kacang tanah, koro, turi) 40-60 hari untuk mengikat nitrogen.",
            "Hindari tanam famili Solanaceae (cabai/tomat/terong) di bedeng yang sama minimal 1 musim.",
            "Siram JMS 1:20 dan tambah kompos 5 ton/ha sebelum musim berikutnya.",
        ],
    },
    "kangkung": {
        "nama": "Kangkung darat",
        "jenis": "sayuran daun",
        "tanam": {
            "metode": "tebar_langsung", "lebar_bedeng_cm": 100, "lebar_parit_cm": 30,
            "jarak_dalam_baris_cm": 15, "jarak_antar_baris_cm": 20, "tepi_bedeng_cm": 10,
            "persen_tepi_lahan": 5, "jalur_ujung_m": 1, "tanaman_per_titik": 2,
            "cadangan_persen": 5, "persen_hidup_semai": 100, "daya_kecambah_persen": 80,
            "biji_per_gram": 28, "sel_per_tray": 105, "elastisitas_hasil": 0.6,
        },
        "hari_persiapan": 14,
        "hari_ke_panen": 28,
        "durasi_panen": 7,
        "hasil_kg_per_ha": 15_000,
        "harga_kg": 5_000,
        "susut_persen": 5, "biaya_pascapanen_per_kg": 300,
        "air_m3_per_ha": 2_500,
        "hok_per_ha": 250,
        "biaya_benih_per_ha": 1_200_000,
        "biaya_input_per_ha": 800_000,
        "kebutuhan": [
            {"kategori": "pupuk", "nama": "Kompos / pupuk kandang matang", "per_ha": 5_000, "satuan": "kg", "catatan": "Pupuk dasar."},
            {"kategori": "pupuk", "nama": "JMS (stok)", "per_ha": 50, "satuan": "liter", "catatan": "Kultur 3-5 hari."},
            {"kategori": "pupuk", "nama": "JLF (stok)", "per_ha": 120, "satuan": "liter", "catatan": "Siram 1:20 tiap 7 hari."},
            {"kategori": "pestisida", "nama": "JHS (herbal)", "per_ha": 10, "satuan": "liter", "catatan": "Untuk ulat daun dan kutu."},
            {"kategori": "pestisida", "nama": "JWA (sabun perekat)", "per_ha": 4, "satuan": "liter", "catatan": "Perekat semprot."},
        ],
        "langkah": [
            (0, "Persiapan lahan", "Bersihkan gulma (bahan JLF), cangkul ringan, buat bedengan lebar 100 cm."),
            (0, "Produksi input JADAM", "Mulai JMS dan JLF."),
            (10, "Pupuk dasar", "Tebar kompos, siram JMS 1:20, ratakan."),
            (14, "Tebar benih", "Tebar/larik benih rapat, tutup tanah tipis, siram rutin."),
            (21, "Siram JLF 1:20", "Siram JLF 1:20, jaga kelembapan, kendalikan ulat dengan JHS bila perlu.", 7, 35),
            (42, "Panen", "Cabut atau potong saat tinggi 25-30 cm, sebelum berbunga."),
        ],
        "limbah": [
            {"limbah": "Akar dan batang tua", "pengolahan": "Pakan ternak (itik, kambing, ikan) atau kompos.", "nilai_per_ha": 600_000},
        ],
        "pasca_panen": [
            "Sisa akar dibenamkan atau dikomposkan; bedengan tidak perlu diolah dalam.",
            "Rotasi ke tanaman buah (cabai/tomat) agar nutrisi dan hama bergantian.",
            "Tambah kompos 3 ton/ha dan siram JMS sebelum tanam berikutnya.",
        ],
    },
    "tomat": {
        "nama": "Tomat",
        "jenis": "sayuran buah",
        "tanam": {
            "metode": "semai", "lebar_bedeng_cm": 100, "lebar_parit_cm": 40,
            "jarak_dalam_baris_cm": 50, "jarak_antar_baris_cm": 70, "tepi_bedeng_cm": 10,
            "persen_tepi_lahan": 5, "jalur_ujung_m": 1, "tanaman_per_titik": 1,
            "cadangan_persen": 10, "persen_hidup_semai": 90, "daya_kecambah_persen": 85,
            "biji_per_gram": 330, "sel_per_tray": 105, "elastisitas_hasil": 0.6,
        },
        "hari_persiapan": 30,      # termasuk semai ~21-25 hari
        "hari_ke_panen": 70,       # tanam -> panen perdana
        "durasi_panen": 45,
        "hasil_kg_per_ha": 20_000,
        "harga_kg": 8_000,
        "susut_persen": 8, "biaya_pascapanen_per_kg": 500,
        "air_m3_per_ha": 4_500,
        "hok_per_ha": 450,
        "biaya_benih_per_ha": 2_000_000,   # benih OP/lokal; hibrida lebih mahal
        "biaya_input_per_ha": 1_800_000,
        "kebutuhan": [
            {"kategori": "pupuk", "nama": "Kompos / pupuk kandang matang", "per_ha": 12_000, "satuan": "kg", "catatan": "Pupuk dasar."},
            {"kategori": "pupuk", "nama": "Kapur dolomit / tepung cangkang", "per_ha": 500, "satuan": "kg", "catatan": "Sumber kalsium; mencegah busuk ujung buah."},
            {"kategori": "pupuk", "nama": "JMS (stok)", "per_ha": 100, "satuan": "liter", "catatan": "Kultur 3-5 hari."},
            {"kategori": "pupuk", "nama": "JLF (stok)", "per_ha": 250, "satuan": "liter", "catatan": "Siram/semprot 1:20 tiap 7-10 hari."},
            {"kategori": "pestisida", "nama": "JS (sulfur JADAM)", "per_ha": 15, "satuan": "liter", "catatan": "Busuk daun dan jamur, 1:500-1:1000. Pakai APD (soda api)."},
            {"kategori": "pestisida", "nama": "JHS (herbal)", "per_ha": 20, "satuan": "liter", "catatan": "Ulat buah, kutu kebul."},
            {"kategori": "pestisida", "nama": "JWA (sabun perekat)", "per_ha": 8, "satuan": "liter", "catatan": "Sekitar 1:1000 pada larutan semprot."},
            {"kategori": "lahan", "nama": "Jerami / mulsa organik", "per_ha": 3_000, "satuan": "kg", "catatan": "Mencegah percikan tanah penyebab penyakit daun."},
            {"kategori": "lahan", "nama": "Turus bambu", "per_ha": 20_000, "satuan": "batang", "catatan": "Satu turus per tanaman (bisa dipakai ulang)."},
        ],
        "langkah": [
            (0, "Persiapan lahan", "Bersihkan gulma (bahan JLF), olah minimum, pastikan drainase baik."),
            (0, "Produksi input JADAM", "Mulai kultur JMS dan fermentasi JLF. Siapkan JS dan JHS."),
            (5, "Semai", "Semai di tray, media sekam + kompos + JMS encer. Semai 21-25 hari."),
            (20, "Bedengan & pupuk dasar", "Bedengan lebar 100 cm; tebar kompos + kapur/cangkang; siram JMS 1:20; pasang mulsa."),
            (30, "Pindah tanam", "Tanam bibit 4-5 daun, jarak 50x70 cm, siram JMS encer."),
            (37, "Pemeliharaan awal", "Sulam bibit mati dan bersihkan gulma."),
            (37, "Siram JLF 1:20", "Siram/semprot JLF 1:20 pada tanah dan daun (interval 7-10 hari).", 7, 140),
            (45, "Turus & pemangkasan", "Pasang turus, ikat batang, buang tunas air (wiwilan)."),
            (55, "Semprot JS + JHS + JWA", "Cegah busuk daun dan jamur; lebih rapat di musim hujan (interval 7 hari).", 7, 95),
            (100, "Panen perdana", "Petik saat buah mulai merah/oranye, 2-3 kali seminggu."),
        ],
        "limbah": [
            {"limbah": "Batang dan daun", "pengolahan": "Kompos panas; buang bagian yang terserang busuk daun, jangan dikomposkan.", "nilai_per_ha": 1_000_000},
            {"limbah": "Buah afkir/retak", "pengolahan": "Pakan ternak (ayam/ikan/kambing) atau olah saus/pasta untuk nilai tambah.", "nilai_per_ha": 1_500_000},
        ],
        "pasca_panen": [
            "Cabut sisa tanaman; kompos hanya bagian yang sehat.",
            "Jangan tanam Solanaceae (tomat/cabai/terong/kentang) di bedeng yang sama 2-3 musim.",
            "Tanam legum atau jagung 40-60 hari sebagai pupuk hijau/rotasi.",
            "Siram JMS 1:20 dan tambah kompos 5 ton/ha sebelum musim berikutnya.",
        ],
    },
}


# Seed parameter global -> disimpan di database, diedit lewat halaman /admin
PARAMS_DEFAULT = {
    "upah_hok": (UPAH_HOK, "Upah per hari orang kerja (Rp)"),
    "harga_air_beli_m3": (HARGA_AIR_BELI_M3, "Harga air beli per m3 (Rp)"),
    "biaya_air_sendiri_m3": (BIAYA_AIR_SENDIRI_M3, "Biaya air sendiri per m3, listrik/BBM pompa (Rp)"),
    "contingency": (CONTINGENCY, "Cadangan biaya tak terduga (0.10 = 10%)"),
    "hasil_pesimis": (0.7, "Faktor hasil panen skenario pesimis (0.7 = 70% dari normal)"),
    "hasil_optimis": (1.2, "Faktor hasil panen skenario optimis (1.2 = 120% dari normal)"),
    "harga_pesimis": (0.8, "Faktor harga jual skenario pesimis (0.8 = 80% dari harga normal)"),
    "harga_optimis": (1.15, "Faktor harga jual skenario optimis (1.15 = 115% dari harga normal)"),
}


# Parameter tanam bawaan untuk tanaman baru buatan admin (silakan disesuaikan)
TANAM_DEFAULT = {
    "metode": "semai", "lebar_bedeng_cm": 100, "lebar_parit_cm": 40,
    "jarak_dalam_baris_cm": 50, "jarak_antar_baris_cm": 60, "tepi_bedeng_cm": 10,
    "persen_tepi_lahan": 5, "jalur_ujung_m": 1, "tanaman_per_titik": 1,
    "cadangan_persen": 10, "persen_hidup_semai": 90, "daya_kecambah_persen": 85,
    "biji_per_gram": 100, "sel_per_tray": 105, "elastisitas_hasil": 0.6,
}
