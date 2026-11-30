"""Kalkulator populasi & kebutuhan bibit. Fungsi murni: mudah dites dan diaudit."""
import math


def _fl(x: float) -> int:
    return math.floor(x + 1e-9)


def _ce(x: float) -> int:
    return math.ceil(x - 1e-9)


def hitung_bibit(luas_m2: float, t: dict, panjang_m: float | None = None, lebar_m: float | None = None) -> dict:
    """
    t = parameter tanam (lihat master_data). Dua mode:
    - dimensi (panjang & lebar diisi): tata letak bedengan dihitung bulat -> paling akurat
    - luas: memakai efisiensi lahan teoretis dari luas saja
    """
    Lb, Lp = t["lebar_bedeng_cm"], t["lebar_parit_cm"]
    sd, sb, e = t["jarak_dalam_baris_cm"], t["jarak_antar_baris_cm"], t["tepi_bedeng_cm"]
    if Lb - 2 * e < 0:
        raise ValueError("Lebar bedengan lebih kecil dari jarak tepi bedengan")
    if (panjang_m is None) != (lebar_m is None):
        raise ValueError("Isi panjang dan lebar lahan bersamaan, atau kosongkan keduanya")

    baris = _fl((Lb - 2 * e) / sb) + 1
    langkah = [f"Baris per bedengan = floor(({Lb:g} - 2x{e:g}) / {sb:g}) + 1 = {baris}"]
    catatan = ["Hasil adalah perkiraan. Sesuaikan jarak tanam dan daya kecambah dengan varietas dan kondisi lahan Anda."]
    denah = {"baris_per_bedeng": baris, "jumlah_bedeng": None, "panjang_bedeng_m": None, "tanaman_per_baris": None}

    if panjang_m and lebar_m:
        metode = "dimensi"
        n_bed = _fl((lebar_m * 100 + Lp) / (Lb + Lp))
        if n_bed < 1:
            raise ValueError("Lebar lahan lebih kecil dari satu bedengan")
        p_bed = panjang_m - 2 * t["jalur_ujung_m"]
        per_baris = _fl(p_bed * 100 / sd)
        if per_baris < 1:
            raise ValueError("Panjang lahan terlalu pendek untuk satu tanaman")
        titik = n_bed * baris * per_baris
        luas_pakai = panjang_m * lebar_m
        denah.update(jumlah_bedeng=n_bed, panjang_bedeng_m=round(p_bed, 2), tanaman_per_baris=per_baris)
        langkah += [
            f"Jumlah bedengan = floor(({lebar_m:g}x100 + {Lp:g}) / ({Lb:g} + {Lp:g})) = {n_bed}",
            f"Panjang bedengan = {panjang_m:g} - 2x{t['jalur_ujung_m']:g} = {p_bed:g} m",
            f"Tanaman per baris = floor({p_bed:g}x100 / {sd:g}) = {per_baris}",
            f"Titik tanam = {n_bed} x {baris} x {per_baris} = {titik}",
        ]
        if abs(luas_pakai - luas_m2) / luas_m2 > 0.05:
            catatan.append(f"Luas dari panjang x lebar ({luas_pakai:g} m2) berbeda lebih dari 5% dari luas projek ({luas_m2:g} m2). Perhitungan memakai panjang x lebar.")
    else:
        metode = "luas"
        luas_pakai = luas_m2
        eff = 1 - t["persen_tepi_lahan"] / 100
        per_m2 = baris / ((Lb + Lp) / 100 * sd / 100)
        titik = _fl(luas_m2 * eff * per_m2)
        langkah += [
            f"Titik per m2 bersih = {baris} / (({Lb:g}+{Lp:g})/100 x {sd:g}/100) = {per_m2:.3f}",
            f"Titik tanam = floor({luas_m2:g} x {eff:g} x {per_m2:.3f}) = {titik}  (pengurang tepi/pematang {t['persen_tepi_lahan']:g}%)",
        ]
        catatan.append("Isi panjang dan lebar lahan untuk hasil lebih presisi (jumlah bedengan dihitung bulat).")

    tpt = t["tanaman_per_titik"]
    tanaman = titik * tpt
    cad, kec = t["cadangan_persen"] / 100, t["daya_kecambah_persen"] / 100
    langkah.append(f"Populasi tanaman = {titik} x {tpt} = {tanaman}")

    bibit = {"siap_tanam": None, "tumbuh_di_semai": None, "biji": None, "gram": None, "tray": None, "sel_per_tray": None}
    if t["metode"] == "semai":
        hidup = t["persen_hidup_semai"] / 100
        siap = _ce(tanaman * (1 + cad))
        tumbuh = _ce(siap / hidup)
        biji = _ce(tumbuh / kec)
        tray = _ce(biji / t["sel_per_tray"])
        bibit.update(siap_tanam=siap, tumbuh_di_semai=tumbuh, biji=biji, tray=tray, sel_per_tray=t["sel_per_tray"])
        langkah += [
            f"Bibit siap tanam (+{t['cadangan_persen']:g}% sulam) = ceil({tanaman} x {1 + cad:g}) = {siap}",
            f"Bibit yang harus tumbuh di semai = ceil({siap} / {hidup:g}) = {tumbuh}",
            f"Biji ditabur = ceil({tumbuh} / {kec:g}) = {biji}",
            f"Tray = ceil({biji} / {t['sel_per_tray']}) = {tray}",
        ]
    else:
        biji = _ce(tanaman * (1 + cad) / kec)
        bibit["biji"] = biji
        langkah.append(f"Biji tebar langsung = ceil({tanaman} x {1 + cad:g} / {kec:g}) = {biji}")
    bibit["gram"] = round(biji / t["biji_per_gram"], 1)
    langkah.append(f"Berat benih = {biji} / {t['biji_per_gram']:g} biji per gram = {bibit['gram']} g")

    # data untuk simulasi visual. Mode luas: bentuk lahan diasumsikan persegi panjang 2:1 (ilustrasi)
    if metode == "dimensi":
        pj, lb_m, asumsi = panjang_m, lebar_m, False
    else:
        pj = math.sqrt(luas_m2 * 2)
        lb_m, asumsi = luas_m2 / pj, True
    n_s = _fl((lb_m * 100 + Lp) / (Lb + Lp))
    p_s = pj - 2 * t["jalur_ujung_m"]
    pb_s = _fl(p_s * 100 / sd) if p_s > 0 else 0
    simulasi = None
    if n_s >= 1 and pb_s >= 1:
        simulasi = {
            "panjang_m": round(pj, 2), "lebar_m": round(lb_m, 2), "asumsi_bentuk": asumsi,
            "n_bedeng": n_s, "baris": baris, "tanaman_per_baris": pb_s, "titik_total": n_s * baris * pb_s,
            "tanaman_per_titik": tpt, "panjang_bedeng_m": round(p_s, 2),
            "lebar_bedeng_cm": Lb, "lebar_parit_cm": Lp, "jarak_dalam_baris_cm": sd, "jarak_antar_baris_cm": sb,
            "tepi_bedeng_cm": e, "jalur_ujung_m": t["jalur_ujung_m"], "tinggi_bedeng_cm": t.get("tinggi_bedeng_cm", 30),
        }

    return {
        "simulasi": simulasi,
        "metode_hitung": metode,
        "metode_tanam": t["metode"],
        "denah": denah,
        "populasi": {"titik_tanam": titik, "tanaman": tanaman, "per_ha": round(tanaman / luas_pakai * 10_000)},
        "bibit": bibit,
        "langkah_hitung": langkah,
        "catatan": catatan,
    }
