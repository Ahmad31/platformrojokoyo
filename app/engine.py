"""Mesin analisis: murni fungsi (tanpa database) agar mudah dites dan di-debug."""
from datetime import date, timedelta

from .bibit import hitung_bibit


def _rp(n: float) -> str:
    return "Rp " + f"{round(n):,}".replace(",", ".")


def analisis(luas_m2: float, sumber_air: str, tanggal_mulai: date, crop: dict, params: dict,
             bibit: dict | None = None, ket_tanam: str = "bawaan tanaman") -> dict:
    ha = luas_m2 / 10_000
    tanam = tanggal_mulai + timedelta(days=crop["hari_persiapan"])
    panen_mulai = tanam + timedelta(days=crop["hari_ke_panen"])
    panen_selesai = panen_mulai + timedelta(days=crop["durasi_panen"])

    # 1. Kebutuhan bahan (diskalakan dengan luas)
    # Input JADAM dihitung terpisah dari master resep + kalibrasi aplikasi.
    # Hindari menampilkan angka stok per hektare lama yang belum berbasis volume aplikasi.
    kode_jadam = ("JMS", "JLF", "JS", "JHS", "JWA")
    kebutuhan = [
        {**k, "jumlah": round(k["per_ha"] * ha, 2)}
        for k in crop["kebutuhan"]
        if not any(kode in k.get("nama", "").upper() for kode in kode_jadam)
    ]

    # 2. Langkah kerja dengan tanggal
    langkah = [
        {"tanggal": (tanggal_mulai + timedelta(days=l["hari"])).isoformat(), "hari_ke": l["hari"],
         "fase": l["fase"], "tugas": l["tugas"], "ulang_hari": l.get("ulang_hari", 0),
         "sampai_tanggal": (tanggal_mulai + timedelta(days=l.get("sampai_hari", 0))).isoformat()}
        for l in sorted(crop["langkah"], key=lambda x: x["hari"])
        # Produksi/pemeriksaan JADAM dijadwalkan dari planner berdasarkan lead time,
        # bukan sebagai langkah generik pada hari ke-0 di master tanaman.
        if str(l.get("fase", "")).strip().lower()
        not in ("produksi input jadam", "pemeriksaan input jadam")
    ]

    # 3. Hasil panen & biaya benih: dari populasi nyata (kalkulator bibit) bila tersedia
    harga = crop["harga_kg"]
    susut = crop.get("susut_persen", 0) / 100
    pasca = crop.get("biaya_pascapanen_per_kg", 0)
    kg_normal = crop["hasil_kg_per_ha"] * ha          # cadangan jika kalkulator tidak tersedia
    biaya_benih = crop["biaya_benih_per_ha"] * ha
    dasar = [{"label": "Pengaturan tanam", "nilai": ket_tanam}]
    cfg = crop.get("tanam")
    ref = None
    if bibit and cfg:
        try:
            ref = hitung_bibit(10_000, cfg)  # acuan: 1 ha dengan pengaturan bawaan tanaman
        except ValueError:
            ref = None
    if bibit and ref:
        pop_acuan, gram_acuan = ref["populasi"]["tanaman"], ref["bibit"]["gram"]
        tanaman, pop_ha = bibit["populasi"]["tanaman"], bibit["populasi"]["per_ha"]
        elas = cfg.get("elastisitas_hasil", 0.6)
        per_tanaman_acuan = crop["hasil_kg_per_ha"] / pop_acuan
        faktor = (pop_ha / pop_acuan) ** (elas - 1)  # makin rapat, hasil per tanaman turun
        kg_normal = tanaman * per_tanaman_acuan * faktor
        harga_gram = crop["biaya_benih_per_ha"] / gram_acuan
        biaya_benih = harga_gram * bibit["bibit"]["gram"]
        dasar += [
            {"label": "Populasi tanaman", "nilai": f"{tanaman:,} ({pop_ha:,}/ha; acuan {pop_acuan:,}/ha)".replace(",", ".")},
            {"label": "Hasil per tanaman", "nilai": f"{kg_normal / tanaman:.2f} kg (acuan {per_tanaman_acuan:.2f} kg x faktor kepadatan {faktor:.3f}, elastisitas {elas:g})"},
            {"label": "Benih", "nilai": f"{bibit['bibit']['gram']} g x {_rp(harga_gram)}/g = {_rp(biaya_benih)}"},
        ]
    else:
        dasar.append({"label": "Hasil panen", "nilai": f"hasil per ha x luas ({crop['hasil_kg_per_ha']:,} kg/ha)".replace(",", ".")})

    # 4. Biaya tetap
    air_m3 = crop["air_m3_per_ha"] * ha
    tarif_air = params["harga_air_beli_m3"] if sumber_air == "beli" else params["biaya_air_sendiri_m3"]
    tetap = {
        "Benih": biaya_benih,
        "Input JADAM (JMS, JLF, JS, JHS, JWA, kompos)": crop["biaya_input_per_ha"] * ha,
        "Tenaga kerja": crop["hok_per_ha"] * ha * params["upah_hok"],
        f"Air ({'beli' if sumber_air == 'beli' else 'milik sendiri'}, {air_m3:.1f} m3)": air_m3 * tarif_air,
    }
    sub_tetap = sum(tetap.values())
    cont = params["contingency"]

    # 5. Tiga skenario: hasil, harga, dan biaya pascapanen ikut berubah
    bulan = max((panen_selesai - tanggal_mulai).days / 30, 1)
    fh_p, fp_p = params.get("hasil_pesimis", 0.7), params.get("harga_pesimis", 0.8)
    fh_o, fp_o = params.get("hasil_optimis", 1.2), params.get("harga_optimis", 1.15)
    skenario, normal = {}, None
    for nama, fh, fp in (("pesimis", fh_p, fp_p), ("normal", 1.0, 1.0), ("optimis", fh_o, fp_o)):
        kg = kg_normal * fh
        kg_jual = kg * (1 - susut)
        harga_s = harga * fp
        var = kg * pasca
        total_s = (sub_tetap + var) * (1 + cont)
        pendapatan = kg_jual * harga_s
        laba = pendapatan - total_s
        skenario[nama] = {
            "panen_kg": round(kg, 1), "terjual_kg": round(kg_jual, 1), "harga_kg": round(harga_s),
            "pendapatan": round(pendapatan), "biaya": round(total_s), "laba": round(laba),
            "roi_persen": round(laba / total_s * 100, 1) if total_s else 0,
            "laba_per_bulan": round(laba / bulan),
        }
        if nama == "normal":
            normal = (kg_jual, var, total_s)
    kg_jual_n, var_n, total_n = normal
    rincian = dict(tetap)
    if var_n > 0:
        rincian["Pascapanen (angkut, kemasan)"] = var_n
    tak_terduga = (sub_tetap + var_n) * cont

    # 6. Limbah & dasar perhitungan
    limbah = [{**l, "nilai_estimasi": round(l["nilai_per_ha"] * ha)} for l in crop["limbah"]]
    dasar += [
        {"label": "Susut / afkir panen", "nilai": f"{susut * 100:g}%"},
        {"label": "Harga jual normal", "nilai": f"{_rp(harga)}/kg; harga impas {_rp(total_n / kg_jual_n) if kg_jual_n else '-'}/kg terjual"},
        {"label": "Biaya pascapanen", "nilai": f"{_rp(pasca)}/kg dipanen"},
        {"label": "Faktor skenario pesimis / optimis", "nilai": f"hasil x{fh_p:g} / x{fh_o:g}; harga x{fp_p:g} / x{fp_o:g}"},
        {"label": "Durasi untuk laba per bulan", "nilai": f"{bulan:.1f} bulan (mulai persiapan sampai panen selesai)"},
        {"label": "Potensi pendapatan limbah (belum masuk laba)", "nilai": _rp(sum(l["nilai_estimasi"] for l in limbah))},
    ]

    return {
        "tanaman": {"nama": crop["nama"], "jenis": crop["jenis"]},
        "jadwal": {
            "mulai": tanggal_mulai.isoformat(), "tanam": tanam.isoformat(),
            "panen_perdana": panen_mulai.isoformat(), "panen_selesai": panen_selesai.isoformat(),
        },
        "persiapan": {
            "pupuk": [k for k in kebutuhan if k["kategori"] == "pupuk"],
            "pestisida": [k for k in kebutuhan if k["kategori"] == "pestisida"],
            "lahan": [k for k in kebutuhan if k["kategori"] == "lahan"],
        },
        "langkah": langkah,
        "biaya": {
            "rincian": {k: round(v) for k, v in rincian.items()},
            "tak_terduga": round(tak_terduga),
            "pascapanen": round(var_n),
            "total": round(total_n),
            "harga_jual_per_kg": harga,
            "titik_impas_kg": round(total_n / harga, 1),
        },
        "keuntungan": skenario,
        "limbah": limbah,
        "pasca_panen": crop["pasca_panen"],
        "dasar": dasar,
        "catatan": "Estimasi dari data master dan pengaturan tanam projek. Validasi dengan harga dan kondisi lahan Anda.",
    }
