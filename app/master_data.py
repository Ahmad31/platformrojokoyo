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
        "fungsi": "Kultur mikroorganisme untuk mendukung aktivitas biologis tanah/media.",
        "kategori": "biologi",
        "batch_acuan_liter": 500,
        "bahan_resep": [
            {"bahan": "Air", "jumlah": 500, "satuan": "liter"},
            {"bahan": "Leaf mold soil / tanah humus hutan", "jumlah": 0.5, "satuan": "kg"},
            {"bahan": "Garam laut", "jumlah": 0.5, "satuan": "kg"},
            {"bahan": "Pati kentang", "jumlah": 0.5, "satuan": "kg"},
        ],
        "status_resep": "referensi_dasar_jadam_perlu_adaptasi_air_dan_suhu",
        "proses": "Acuan dasar 500 L air dengan bahan di atas; kultur tanpa pemanasan dilaporkan sekitar 48 jam pada contoh lapangan. Waktu dapat berubah menurut suhu, kualitas air, bahan, aerasi/keadaan kultur dan inokulum. Jangan gunakan waktu sebagai satu-satunya indikator.",
        "waktu_proses_hari_min": 1, "waktu_proses_hari_max": 2,
        "umur_simpan_hari": None,
        "indikator_kesiapan": ["Busa/aktivitas kultur berkembang sesuai SOP", "Tidak ada kontaminasi yang tidak diinginkan", "Catat suhu dan waktu; bandingkan dengan batch referensi lokal"],
        "penyimpanan": "Gunakan segera sesuai praktik setempat; umur simpan tidak ditetapkan universal. Catat tanggal dan kondisi batch.",
        "rasio_konsentrat_air": {"bagian_konsentrat": 1, "bagian_air": 20, "status": "contoh_master_perlu_validasi"},
        "apd": "Kebersihan wadah dan alat; gunakan air yang sesuai kebutuhan metode JADAM.",
        "sumber_referensi": ["https://en.jadam.kr/news/articleView.html?idxno=11228", "https://en.jadam.kr/news/articleView.html?idxno=11171"],
    },
    "JLF": {
        "nama": "JADAM Liquid Fertilizer",
        "fungsi": "Pupuk cair dari bahan organik lokal; formulasi menyesuaikan bahan baku dan tujuan nutrisi.",
        "kategori": "nutrisi",
        "batch_acuan_liter": None,
        "bahan_resep": [],
        "status_resep": "resep_per_bahan_baku_wajib_dibuat",
        "proses": "Tidak ada satu resep tunggal untuk semua JLF. Buat subresep per bahan (misalnya gulma, ikan, residu tanaman) dengan berat bahan, volume air, wadah, lama proses dan hasil akhir dicatat. Hindari menganggap semua JLF setara kandungan nutrisinya.",
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None,
        "indikator_kesiapan": ["Bahan baku dan tanggal tercatat", "Proses sesuai resep bahan", "Tidak ada kontaminasi tak diinginkan", "Uji fitotoksisitas/dosis pada petak kecil"],
        "penyimpanan": "Simpan tertutup dengan pelepasan gas yang aman bila proses masih menghasilkan gas; catat suhu dan perubahan batch. Tetapkan batas pakai dari uji stabilitas.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_resep_dan_uji"},
        "apd": "Sarung tangan dan kebersihan kerja; jangan menutup rapat wadah yang masih menghasilkan gas tanpa desain pelepas tekanan.",
        "sumber_referensi": ["https://en.jadam.kr/com/com-1.html", "https://en.jadam.kr/news/articleView.html?idxno=9546"],
    },
    "JS": {
        "nama": "JADAM Sulfur",
        "fungsi": "Input sulfur untuk sasaran penyakit tertentu; penggunaannya wajib mengikuti SOP dan uji kompatibilitas/fitotoksisitas.",
        "kategori": "perlindungan_kondisional",
        "batch_acuan_liter": 10,
        "bahan_resep": [
            {"bahan": "Sulfur", "jumlah": 2.5, "satuan": "kg"},
            {"bahan": "Natrium hidroksida (NaOH)", "jumlah": 2, "satuan": "kg"},
            {"bahan": "Garam laut atau garam batu", "jumlah": 0.25, "satuan": "kg"},
            {"bahan": "Air awal", "jumlah": 5, "satuan": "liter"},
            {"bahan": "Air tambahan", "jumlah": 3.2, "satuan": "kg"},
        ],
        "status_resep": "referensi_resmi_dengan_bahaya_kimia_tinggi_wajib_sop",
        "proses": "Resep acuan JADAM untuk sekitar 10 L. Sistem hanya menghitung bahan berdasarkan skala batch; tidak memberikan instruksi pencampuran otomatis. Produksi hanya oleh operator terlatih dengan SOP kimia, pengendalian panas/reaksi, wadah kompatibel dan SDS.",
        "waktu_proses_hari_min": None, "waktu_proses_hari_max": None,
        "umur_simpan_hari": None,
        "indikator_kesiapan": ["Komposisi dan batch diverifikasi operator terlatih", "Wadah kompatibel, tertutup dan berlabel", "Uji campuran, konsentrasi dan fitotoksisitas sebelum penggunaan"],
        "penyimpanan": "Ikuti SDS/SOP, simpan terkunci, terpisah dari asam, pangan, pakan dan jangkauan anak; gunakan wadah kompatibel.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_label_dan_uji_tanaman"},
        "apd": "Risiko korosif serius dari NaOH. Pelindung wajah, goggles, sarung tangan tahan bahan kimia, apron dan fasilitas pencuci darurat wajib sesuai SDS. Jangan mencampur dengan asam.",
        "sumber_referensi": ["https://en.jadam.kr/news/articleView.html?idxno=10905", "https://en.jadam.kr/news/articleView.html?idxno=10879"],
    },
    "JHS": {
        "nama": "JADAM Herbal Solution",
        "fungsi": "Ekstrak herbal untuk sasaran organisme pengganggu tertentu; hanya berdasarkan pemantauan.",
        "kategori": "perlindungan_kondisional",
        "batch_acuan_liter": 14,
        "bahan_resep": [
            {"bahan": "Herbal segar pilihan (mis. daun/bagian tanaman yang ditentukan)", "jumlah": 1, "satuan": "kg"},
            {"bahan": "Air lunak (varian pressure pot)", "jumlah": 20, "satuan": "liter"},
        ],
        "status_resep": "referensi_ekstraksi_jadam_perlu_pilih_varian_herbal",
        "proses": "Acuan JADAM: 1 kg herbal segar per 20 L air untuk pressure pot atau 25 L untuk panci biasa; perebusan sekitar 4 jam (pressure pot) atau 5 jam (panci biasa), hasil cairan sekitar 70% volume awal. Jenis herbal dan efektivitas harus dipilih sesuai sasaran serta diuji lokal.",
        "waktu_proses_hari_min": 0, "waktu_proses_hari_max": 1,
        "umur_simpan_hari": None,
        "indikator_kesiapan": ["Identitas dan berat herbal tercatat", "Waktu ekstraksi dan volume hasil tercatat", "Tidak ada kontaminasi", "Uji fitotoksisitas pada beberapa tanaman sebelum aplikasi luas"],
        "penyimpanan": "Sumber JADAM menganjurkan pembotolan saat cairan masih panas, botol tertutup rapat dan penyimpanan sejuk/teduh. Validasi keamanan proses pembotolan panas dan stabilitas lokal; jangan menetapkan tanggal kedaluwarsa tanpa uji.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_sasaran_dan_uji"},
        "apd": "Sarung tangan tahan panas saat ekstraksi/pembotolan dan pelindung mata.",
        "sumber_referensi": ["https://en.jadam.kr/news/articleView.html?idxno=10339", "https://en.jadam.kr/news/articleView.html?idxno=8425"],
    },
    "JWA": {
        "nama": "JADAM Wetting Agent",
        "fungsi": "Surfaktan/pembasah untuk membantu pemerataan dan pembasahan larutan; bukan otomatis pestisida mandiri.",
        "kategori": "bahan_pendukung",
        "batch_acuan_liter": 100,
        "bahan_resep": [
            {"bahan": "Air awal", "jumlah": 2.5, "satuan": "liter"},
            {"bahan": "Kalium hidroksida (KOH)", "jumlah": 3.2, "satuan": "kg"},
            {"bahan": "Minyak kanola", "jumlah": 18, "satuan": "liter"},
            {"bahan": "Air tahap pelarutan 1", "jumlah": 20, "satuan": "liter"},
            {"bahan": "Air tahap pelarutan 2", "jumlah": 60, "satuan": "liter"},
        ],
        "status_resep": "referensi_resmi_dengan_bahaya_kimia_tinggi_wajib_sop",
        "proses": "Acuan JADAM no-heating. Tahap curing sekitar 3 hari lalu pengenceran/pelarutan akhir dapat memerlukan sekitar 24 jam. Hasil batch bergantung pengukuran, suhu dan kelarutan. Jangan jalankan proses otomatis.",
        "waktu_proses_hari_min": 3, "waktu_proses_hari_max": 4,
        "umur_simpan_hari": None,
        "indikator_kesiapan": ["Emulsi dan pelarutan akhir homogen sesuai SOP", "Tidak ada pemisahan yang tidak normal", "Kompatibilitas campuran dan uji fitotoksisitas"],
        "penyimpanan": "Sumber JADAM menyebut penyimpanan rapat; tetap catat kondisi dan lakukan pemeriksaan batch berkala.",
        "rasio_konsentrat_air": {"bagian_konsentrat": None, "bagian_air": None, "status": "wajib_dikonfigurasi_berdasarkan_label_dan_uji"},
        "apd": "KOH bersifat korosif dan pelarutannya menghasilkan panas. Goggles, pelindung wajah, sarung tangan tahan alkali, apron dan SOP keadaan darurat wajib.",
        "sumber_referensi": ["https://en.jadam.kr/news/articleView.html?idxno=10336", "https://en.jadam.kr/news/articleView.html?idxno=8340"],
    },
}


# Kalibrasi aplikasi per tanaman. Isi setelah uji alat dan metode aplikasi di lapangan.
# None berarti belum dapat dihitung; sistem tidak mengasumsikan volume semprot/ha.
JADAM_KALIBRASI_TANAMAN = {
    "cabai_rawit": {
        "volume_larutan_liter_per_ha": None,
        "metode_kalibrasi": "Ukur volume air yang benar-benar dibutuhkan untuk membasahi area uji dengan alat dan pola aplikasi yang akan dipakai.",
        "aplikasi": {
            "JMS": {"fases": [
                {"fase": "Evaluasi soil foundation sebelum pindah tanam; fase pembungaan aktual", "hari_pertama": 0, "ulang_hari": 0, "hari_terakhir": 30, "mode": "berdasarkan_pengamatan"},
                {"fase": "Evaluasi soil foundation pada fase pembungaan aktual", "hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "berdasarkan_pengamatan"},
                {"fase": "Perlakuan akar bibit sebelum pindah tanam (opsional)", "hari_pertama": 30, "ulang_hari": 0, "hari_terakhir": 30, "mode": "berdasarkan_pengamatan"},
            ]},
            "JLF": {"hari_pertama": 37, "ulang_hari": 0, "hari_terakhir": 150, "mode": "berdasarkan_pengamatan"},
            "JS": {"hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "berdasarkan_pengamatan"},
            "JHS": {"hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "berdasarkan_pengamatan"},
            "JWA": {"hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 150, "mode": "pendamping_aplikasi"},
        },
    },
    "kangkung": {
        "volume_larutan_liter_per_ha": None,
        "metode_kalibrasi": "Ukur volume air aktual untuk luas bedeng yang diuji; jangan menyalin angka tanaman lain.",
        "aplikasi": {
            "JMS": {"hari_pertama": 10, "ulang_hari": 0, "hari_terakhir": 14, "mode": "berdasarkan_pengamatan"},
            "JLF": {"hari_pertama": 21, "ulang_hari": 0, "hari_terakhir": 35, "mode": "berdasarkan_pengamatan"},
            "JHS": {"hari_pertama": 21, "ulang_hari": 0, "hari_terakhir": 35, "mode": "berdasarkan_pengamatan"},
            "JWA": {"hari_pertama": 21, "ulang_hari": 0, "hari_terakhir": 35, "mode": "pendamping_aplikasi"},
        },
    },
    "tomat": {
        "volume_larutan_liter_per_ha": None,
        "metode_kalibrasi": "Kalibrasi volume semprot pada fase vegetatif dan generatif; tajuk berubah sehingga catat kondisi saat pengukuran.",
        "aplikasi": {
            "JMS": {"fases": [
                {"fase": "Evaluasi soil foundation sebelum pindah tanam; fase pembungaan aktual", "hari_pertama": 0, "ulang_hari": 0, "hari_terakhir": 30, "mode": "berdasarkan_pengamatan"},
                {"fase": "Evaluasi soil foundation pada fase pembungaan aktual", "hari_pertama": 60, "ulang_hari": 0, "hari_terakhir": 140, "mode": "berdasarkan_pengamatan"},
                {"fase": "Perlakuan akar bibit sebelum pindah tanam (opsional)", "hari_pertama": 30, "ulang_hari": 0, "hari_terakhir": 30, "mode": "berdasarkan_pengamatan"},
            ]},
            "JLF": {"hari_pertama": 37, "ulang_hari": 0, "hari_terakhir": 140, "mode": "berdasarkan_pengamatan"},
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
            {"kategori": "pupuk", "nama": "Kompos / pupuk kandang matang", "per_ha": 10_000, "satuan": "kg", "catatan": "Pupuk dasar; gunakan bahan matang dan sesuaikan dengan kondisi tanah."},
            {"kategori": "lahan", "nama": "Jerami / mulsa organik", "per_ha": 3_000, "satuan": "kg", "catatan": "Menekan gulma dan menjaga kelembapan."}
        ],
        "langkah": [
            (0, "Persiapan lahan", "Bersihkan gulma dan kumpulkan sebagai bahan JLF. Olah minimum (cangkul/rotary dangkal), jaga struktur tanah."),
            (5, "Semai", "Semai di tray menggunakan media pembibitan yang matang, bersih, gembur, dan memiliki drainase baik. Jaga kelembapan; lama semai sekitar 25 hari sesuai kondisi bibit."),
            (20, "Bedengan & pupuk dasar", "Buat bedengan lebar 100 cm, tinggi 30 cm. Tebar kompos matang dan pasang mulsa jerami. Evaluasi soil foundation JADAM sebelum pindah tanam; bila dipilih, program dapat melibatkan JMS, JLF, air, garam laut, dan rock dust melalui irigasi. Tentukan metode dan volume melalui validasi lokal, bukan dosis otomatis."),
            (30, "Pindah tanam", "Pindahkan bibit sehat 4-5 daun dengan jarak 50x60 cm. Siapkan tanah dengan kompos matang; perlakuan akar menggunakan leaf mold water atau JMS encer bersifat opsional setelah uji lokal, bukan syarat pindah tanam."),
            (37, "Pemeliharaan awal", "Sulam bibit mati, bersihkan gulma."),
            (37, "Evaluasi kebutuhan nutrisi (JLF)", "Amati pertumbuhan, warna daun, kondisi tanah, dan riwayat pemupukan. Bila diperlukan, gunakan JLF dengan resep khusus sesuai bahan baku dan tujuan nutrisi; tentukan pengenceran melalui uji skala kecil. Catat bahan, dosis, dan hasil aplikasi aktual."),
            (45, "Ajir & pemangkasan", "Pasang ajir. Pangkas tunas air di bawah cabang pertama."),
            (60, "Pemantauan hama dan penyakit", "Periksa bagian bawah daun, pucuk, bunga, dan buah. Identifikasi organisme pengganggu dan tingkat serangan. Gunakan JS atau JHS hanya jika sasaran sesuai; lakukan uji campuran, konsentrasi, dan fitotoksisitas pada sebagian kecil tanaman. Tambahkan JWA hanya bila diperlukan dan kompatibel."),
            (115, "Panen perdana", "Petik buah matang secara rutin 2-3 kali seminggu. Catat hasil panen, mutu buah, serangan hama/penyakit, dan kondisi tanaman untuk evaluasi input musim berikutnya."),
        ],
        "limbah": [
            {"limbah": "Batang dan daun pasca panen", "pengolahan": "Cacah, jadikan kompos 45-60 hari atau mulsa.", "nilai_per_ha": 800_000},
            {"limbah": "Buah afkir/busuk", "pengolahan": "Fermentasi jadi bahan JHS (pestisida nabati).", "nilai_per_ha": 200_000},
        ],
        "pasca_panen": [
            "Cabut sisa tanaman, cacah, kembalikan ke lahan sebagai kompos atau mulsa.",
            "Tanam pupuk hijau/legum (kacang tanah, koro, turi) 40-60 hari untuk mengikat nitrogen.",
            "Hindari tanam famili Solanaceae (cabai/tomat/terong) di bedeng yang sama minimal 1 musim.",
            "Tambah kompos matang sebelum musim berikutnya. JMS dapat dipertimbangkan setelah kalibrasi dan uji lokal; jangan menganggap rasio contoh sebagai dosis baku.",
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
            {"kategori": "pupuk", "nama": "Kompos / pupuk kandang matang", "per_ha": 5_000, "satuan": "kg", "catatan": "Pupuk dasar; sesuaikan dengan kondisi tanah."}
        ],
        "langkah": [
            (0, "Persiapan lahan", "Bersihkan gulma (bahan JLF), cangkul ringan, buat bedengan lebar 100 cm."),
            (10, "Pupuk dasar", "Tebar kompos matang dan ratakan sebelum tebar benih. Evaluasi soil foundation JADAM; bila dipilih, program dapat melibatkan JMS, JLF, air, garam laut, dan rock dust melalui irigasi sesuai metode serta validasi lokal."),
            (14, "Tebar benih", "Tebar/larik benih rapat, tutup tanah tipis, siram rutin."),
            (21, "Evaluasi kebutuhan nutrisi (JLF)", "Amati pertumbuhan, warna daun, kondisi tanah, dan riwayat pemupukan. Bila diperlukan, gunakan JLF dengan resep khusus sesuai bahan baku dan tujuan nutrisi; tentukan pengenceran melalui uji skala kecil. Periksa bawah daun dan pucuk; lakukan pengendalian hanya setelah hama/kerusakan teridentifikasi."),
            (42, "Panen", "Cabut atau potong saat tinggi 25-30 cm, sebelum berbunga."),
        ],
        "limbah": [
            {"limbah": "Akar dan batang tua", "pengolahan": "Pakan ternak (itik, kambing, ikan) atau kompos.", "nilai_per_ha": 600_000},
        ],
        "pasca_panen": [
            "Sisa akar dibenamkan atau dikomposkan; bedengan tidak perlu diolah dalam.",
            "Rotasi ke tanaman buah (cabai/tomat) agar nutrisi dan hama bergantian.",
            "Tambah kompos matang sebelum tanam berikutnya. JMS dapat dipertimbangkan setelah kalibrasi dan uji lokal.",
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
            {"kategori": "pupuk", "nama": "Kompos / pupuk kandang matang", "per_ha": 12_000, "satuan": "kg", "catatan": "Pupuk dasar; sesuaikan dengan kondisi tanah."},
            {"kategori": "pupuk", "nama": "Kapur dolomit / tepung cangkang", "per_ha": 500, "satuan": "kg", "catatan": "Gunakan berdasarkan hasil uji pH dan kebutuhan kalsium; bukan otomatis untuk semua lahan."},
            {"kategori": "lahan", "nama": "Jerami / mulsa organik", "per_ha": 3_000, "satuan": "kg", "catatan": "Mencegah percikan tanah dan membantu menjaga kelembapan."},
            {"kategori": "lahan", "nama": "Turus bambu", "per_ha": 20_000, "satuan": "batang", "catatan": "Satu turus per tanaman; dapat dipakai ulang."}
        ],
        "langkah": [
            (0, "Persiapan lahan", "Bersihkan gulma (bahan JLF), olah minimum, pastikan drainase baik."),
            (5, "Semai", "Semai di tray menggunakan media pembibitan yang matang, bersih, gembur, dan memiliki drainase baik. Jaga kelembapan; lama semai sekitar 21-25 hari sesuai kondisi bibit."),
            (20, "Bedengan & pupuk dasar", "Bedengan lebar 100 cm; tebar kompos matang + kapur/cangkang hanya sesuai kebutuhan tanah; pasang mulsa. Evaluasi soil foundation JADAM sebelum pindah tanam; bila dipilih, program dapat melibatkan JMS, JLF, air, garam laut, dan rock dust melalui irigasi. Validasi metode dan volume secara lokal."),
            (30, "Pindah tanam", "Pindahkan bibit sehat 4-5 daun dengan jarak 50x70 cm. Siapkan tanah dengan kompos matang; perlakuan akar menggunakan leaf mold water atau JMS encer bersifat opsional setelah uji lokal, bukan syarat pindah tanam."),
            (37, "Pemeliharaan awal", "Sulam bibit mati dan bersihkan gulma."),
            (37, "Evaluasi kebutuhan nutrisi (JLF)", "Amati pertumbuhan, warna daun, kondisi tanah, dan riwayat pemupukan. Bila diperlukan, gunakan JLF dengan resep khusus sesuai bahan baku dan tujuan nutrisi; tentukan pengenceran melalui uji skala kecil. Catat bahan, dosis, dan hasil aplikasi aktual."),
            (45, "Turus & pemangkasan", "Pasang turus, ikat batang, buang tunas air (wiwilan)."),
            (55, "Pemantauan hama dan penyakit", "Periksa gejala penyakit dan keberadaan hama pada daun, batang, bunga, dan buah. Identifikasi sasaran sebelum memilih JS atau JHS. Lakukan uji campuran, konsentrasi, dan fitotoksisitas; gunakan JWA hanya bila diperlukan dan kompatibel."),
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
            "Tambah kompos matang sebelum musim berikutnya. JMS dapat dipertimbangkan setelah kalibrasi dan uji lokal." ,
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
