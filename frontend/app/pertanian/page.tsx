"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

const hariIni = () => new Date().toLocaleDateString("sv-SE");

export default function Pertanian() {
  const router = useRouter();
  const [tanaman, setTanaman] = useState<any[]>([]);
  const [proyek, setProyek] = useState<any[]>([]);
  const [f, setF] = useState({
    nama: "", jenis: "", tanaman: "", luas_m2: "", sumber_air: "milik_sendiri",
    tanggal_mulai: hariIni(), lokasi: "", jenis_tanah: "", drainase: "",
    ph_tanah: "", riwayat_tanaman: ""
  });
  const [rekomendasi, setRekomendasi] = useState<any>(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  const muatProyek = () => api<any[]>("/proyek").then(setProyek).catch((e) => setErr(e.message));

  useEffect(() => {
    api<any[]>("/master/tanaman").then(setTanaman).catch((e) => setErr(e.message));
    muatProyek();
  }, []);

  const jenisList = Array.from(new Set(tanaman.map((t) => t.jenis)));
  const pilihan = tanaman.filter((t) => t.jenis === f.jenis);
  const upd = (k: string) => (e: React.ChangeEvent<any>) => {
    setF((old) => ({ ...old, [k]: e.target.value, ...(k === "jenis" ? { tanaman: "" } : {}) }));
    setRekomendasi(null);
  };

  const dataLahan = () => ({
    lokasi: f.lokasi.trim() || null,
    jenis_tanah: f.jenis_tanah || null,
    drainase: f.drainase || null,
    ph_tanah: f.ph_tanah.trim() ? Number(f.ph_tanah) : null,
    riwayat_tanaman: f.riwayat_tanaman.trim() || null,
  });

  async function analisisAwal(e: React.FormEvent) {
    e.preventDefault();
    setErr(""); setBusy(true); setRekomendasi(null);
    try {
      const hasil = await api<any>("/proyek/rekomendasi", {
        method: "POST",
        body: JSON.stringify({
          nama_tanaman: f.tanaman, luas_m2: Number(f.luas_m2),
          sumber_air: f.sumber_air, tanggal_mulai: f.tanggal_mulai || null,
          data_lahan: dataLahan()
        }),
      });
      setRekomendasi(hasil);
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  }

  async function konfirmasi() {
    setErr(""); setBusy(true);
    try {
      const p = await api<any>("/proyek", {
        method: "POST",
        body: JSON.stringify({
          nama: f.nama, jenis_tanaman: f.jenis, nama_tanaman: f.tanaman,
          luas_m2: Number(f.luas_m2), sumber_air: f.sumber_air,
          tanggal_mulai: f.tanggal_mulai || null, data_lahan: dataLahan(),
          jadwal_dikonfirmasi: true
        }),
      });
      if (!Number.isInteger(p?.id) || p.id <= 0) throw new Error("Backend tidak mengembalikan ID proyek yang valid.");
      router.push(`/pertanian/${p.id}`);
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  }

  return (
    <Shell>
      <h2>Projek Pertanian</h2>
      <div className="card">
        <h3>Buat projek — rekomendasi terlebih dahulu</h3>
        <p className="muted">Masukkan informasi dasar yang diketahui. Rojo Koyo akan menghitung jadwal awal berdasarkan data master tanaman. Tanggal semai dan pindah tanam tidak perlu diisi manual.</p>
        <form onSubmit={analisisAwal}>
          <label>Nama projek</label><input value={f.nama} onChange={upd("nama")} required />
          <label>Jenis tanaman</label>
          <select value={f.jenis} onChange={upd("jenis")} required>
            <option value="">— pilih —</option>
            {jenisList.map((j) => <option key={j}>{j}</option>)}
          </select>
          <label>Nama tanaman / varietas master</label>
          <select value={f.tanaman} onChange={upd("tanaman")} required disabled={!f.jenis}>
            <option value="">— pilih —</option>
            {pilihan.map((t) => <option key={t.kunci} value={t.kunci}>{t.nama}</option>)}
          </select>
          <label>Luas lahan (m²)</label><input type="number" min="1" step="any" value={f.luas_m2} onChange={upd("luas_m2")} required />
          <label>Sumber air</label>
          <select value={f.sumber_air} onChange={upd("sumber_air")}>
            <option value="milik_sendiri">Sumber air sendiri</option>
            <option value="beli">Membeli air</option>
          </select>
          <label>Tanggal mulai rencana (tanggal acuan persiapan, opsional)</label>
          <input type="date" value={f.tanggal_mulai} onChange={upd("tanggal_mulai")} />
          <p className="muted">Jika dibiarkan kosong, sistem menggunakan tanggal hari ini. Ini bukan tanggal semai atau tanggal pindah tanam.</p>
          <details>
            <summary><b>Informasi lahan tambahan (opsional)</b></summary>
            <p className="muted">Isi hanya data yang diketahui. Anda dapat melanjutkan tanpa pengukuran pH atau identifikasi jenis tanah.</p>
            <label>Lokasi / nama area lahan</label><input value={f.lokasi} onChange={upd("lokasi")} placeholder="Contoh: Dusun..., Desa..." />
            <label>Jenis / tekstur tanah</label>
            <select value={f.jenis_tanah} onChange={upd("jenis_tanah")}>
              <option value="">Belum diketahui</option><option value="berpasir">Berpasir</option><option value="lempung_berpasir">Lempung berpasir</option><option value="lempung">Lempung</option><option value="liat">Liat</option><option value="lainnya">Lainnya / campuran</option>
            </select>
            <label>Kondisi drainase</label>
            <select value={f.drainase} onChange={upd("drainase")}>
              <option value="">Belum diketahui</option><option value="cepat">Cepat mengalir</option><option value="baik">Baik</option><option value="lambat">Lambat / mudah tergenang</option>
            </select>
            <label>pH tanah (hanya jika sudah diukur)</label><input type="number" min="0" max="14" step="0.1" value={f.ph_tanah} onChange={upd("ph_tanah")} placeholder="Belum diukur? Kosongkan" />
            <label>Riwayat tanaman sebelumnya</label><input value={f.riwayat_tanaman} onChange={upd("riwayat_tanaman")} placeholder="Contoh: jagung, cabai, lahan baru" />
          </details>
          {err && <p className="err">{err}</p>}
          <button disabled={busy || !f.tanaman}>{busy ? "Menganalisis…" : "Analisis & berikan rekomendasi"}</button>
        </form>
      </div>

      {rekomendasi && <div className="card">
        <h3>Rekomendasi Rojo Koyo</h3>
        <p><b>{rekomendasi.tanaman.nama}</b> · {f.luas_m2} m²</p>
        <h4>Jadwal budidaya awal</h4>
        <table><tbody>
          <tr><td>Mulai persiapan</td><td>{rekomendasi.jadwal.tanggal_mulai_persiapan}</td></tr>
          {rekomendasi.jadwal.tanggal_semai && <tr><td>Perkiraan semai</td><td>{rekomendasi.jadwal.tanggal_semai}</td></tr>}
          <tr><td>{rekomendasi.jadwal.metode_tanam === "semai" ? "Perkiraan pindah tanam" : "Perkiraan tanam langsung"}</td><td><b>{rekomendasi.jadwal.tanggal_tanam}</b></td></tr>
          <tr><td>Perkiraan panen perdana</td><td>{rekomendasi.jadwal.tanggal_panen_perdana}</td></tr>
          <tr><td>Perkiraan panen selesai</td><td>{rekomendasi.jadwal.tanggal_panen_selesai}</td></tr>
        </tbody></table>
        <p className="muted">{rekomendasi.jadwal.dasar}</p>
        <h4>Informasi lahan</h4>
        <p>{rekomendasi.analisis_lahan.data_tersedia.join(" · ") || "Belum ada data tambahan"}</p>
        {rekomendasi.analisis_lahan.data_opsional_belum_tersedia.length > 0 && <p className="muted">Belum tersedia (opsional): {rekomendasi.analisis_lahan.data_opsional_belum_tersedia.join(", ")}.</p>}
        <p className="muted">{rekomendasi.analisis_lahan.catatan}</p>
        <h4>Estimasi input JADAM — satu siklus sampai panen</h4>
        <p className="muted">Sistem meninjau seluruh fase budidaya. Angka konsentrat hanya muncul jika volume aplikasi dan rasio sudah tervalidasi. Fase kondisional adalah pengingat pengamatan, bukan instruksi aplikasi.</p>
        <div style={{ display: "grid", gap: 12 }}>
          {(rekomendasi.rencana_jadam?.input || []).map((x: any) => <div key={x.kode} style={{ border: "1px solid var(--bd)", borderRadius: 8, padding: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <b>{x.kode} — {x.nama}</b>
              <b>{x.total_konsentrat_terjadwal_liter == null ? "Perlu kalibrasi" : `${x.total_konsentrat_terjadwal_liter} L / siklus`}</b>
            </div>
            <p className="muted">{x.instruksi}</p>
            {(x.detail_fase || []).map((fase: any, i: number) => <div key={i} style={{ paddingTop: 8, borderTop: "1px solid var(--bd)" }}>
              <b>{fase.fase}</b> <span className="muted">· {fase.mode === "terjadwal" ? "Terjadwal" : fase.mode === "berdasarkan_pengamatan" ? "Berdasarkan pengamatan" : "Pendamping bila diperlukan"}</span>
              <div className="muted">Perkiraan waktu tinjau: {fase.tanggal_tinjau_kesiapan || fase.tanggal_penggunaan_pertama || "Belum ditentukan"}</div>
              {fase.tanggal_mulai_produksi && <div>Mulai persiapan: <b>{fase.tanggal_mulai_produksi}</b></div>}
              {fase.total_konsentrat_liter != null && <div>Perkiraan kebutuhan fase: {fase.total_konsentrat_liter} L konsentrat</div>}
              {fase.mode === "terjadwal" && !fase.tanggal_mulai_produksi && <div className="muted">Waktu proses belum tersedia; tanggal mulai produksi belum bisa ditentukan.</div>}
            </div>)}
          </div>)}
        </div>
        {rekomendasi.jadwal_persiapan_jadam && <div>
          <h4>Persiapan lahan JADAM — JMS</h4>
          {rekomendasi.jadwal_persiapan_jadam.jumlah_aplikasi_referensi_min != null
            ? <p>Referensi jumlah aplikasi soil foundation sebelum pindah tanam: {rekomendasi.jadwal_persiapan_jadam.jumlah_aplikasi_referensi_min}–{rekomendasi.jadwal_persiapan_jadam.jumlah_aplikasi_referensi_max} kali.</p>
            : <p>Jadwal soil foundation perlu aturan khusus untuk metode tanam langsung.</p>}
          <p className="muted">{rekomendasi.jadwal_persiapan_jadam.catatan}</p>
          <p className="muted">Tanggal aplikasi belum dibuat otomatis karena interval kalender per tanaman belum dikonfigurasi dan divalidasi.</p>
        </div>}
        <h4>Program dasar JADAM — acuan 3.300 m²</h4>
        <p className="muted">Perhitungan awal menggunakan program Soil Foundation Builder dan Basic Additional Fertilizer dari JADAM Organic Farming (Youngsang Cho, 2016), hlm. 214–217. Angka per aplikasi diskalakan menurut luas proyek. Frekuensi Basic Additional harus diatur setelah proyek dibuat.</p>
        {(rekomendasi.rencana_jadam?.program_dasar_jadam?.program || []).map((program: any) => (
          <div key={program.kode} style={{ marginBottom: 12 }}>
            <b>{program.nama}</b> — {program.jumlah_aplikasi == null ? "frekuensi belum diatur" : program.jumlah_aplikasi + " kali"}
            <table><thead><tr><th>Input</th><th>Per aplikasi</th><th>Total awal</th></tr></thead><tbody>
              {(program.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.per_aplikasi} {x.satuan}</td><td>{x.total_siklus == null ? "Atur frekuensi di Panduan JADAM" : x.total_siklus + " " + x.satuan}</td></tr>)}
            </tbody></table>
          </div>
        ))}
        <p className="muted">Rumus: kuantitas referensi × (luas proyek / 3.300 m²) × jumlah aplikasi. Ini adalah estimasi program tanah, bukan dosis semprot daun.</p>
        <h4>Estimasi program dasar tanah</h4>
        {(rekomendasi.rencana_jadam?.program_dasar_jadam?.program || []).map((program: any) => <div key={program.kode} style={{ marginBottom: 10 }}>
          <b>{program.nama}</b> · {program.jumlah_aplikasi == null ? "Frekuensi belum diatur" : program.jumlah_aplikasi + " kali"}
          <table><thead><tr><th>Input</th><th>Per aplikasi</th><th>Total siklus</th></tr></thead><tbody>{(program.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.per_aplikasi} {x.satuan}</td><td>{x.total_siklus == null ? "Atur frekuensi" : x.total_siklus + " " + x.satuan}</td></tr>)}</tbody></table>
        </div>)}
        <h4>Estimasi semprot daun</h4>
        <p className="muted">Rentang per aplikasi; JS/JHS berdasarkan pengamatan. Asumsi cakupan 500 L/3.300 m².</p>
        <table><thead><tr><th>Input</th><th>Rentang per aplikasi</th></tr></thead><tbody>{(rekomendasi.rencana_jadam?.estimasi_referensi_jadam?.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.per_aplikasi_min_liter}–{x.per_aplikasi_max_liter} L</td></tr>)}</tbody></table>
        <p className="muted">JWA khusus campuran JMS foliar: {rekomendasi.rencana_jadam?.estimasi_referensi_jadam?.jwa_khusus_jms_foliar_liter ?? 0} L.</p>
        <h4>Proyeksi stok gudang pusat</h4>
        <p className="muted">Perbandingan awal ini belum mengalokasikan stok antarproyek.</p>
        <table><tbody>{(rekomendasi.pasokan_gudang_pusat || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.kekurangan_terhitung_liter == null ? "Menunggu kalibrasi" : x.kekurangan_terhitung_liter + " L kekurangan"}</td><td>{x.status}</td></tr>)}</tbody></table>
        <p className="muted">{rekomendasi.catatan}</p>
        <button type="button" disabled={busy || !f.nama.trim()} onClick={konfirmasi}>{busy ? "Menyimpan…" : "Konfirmasi rencana & buat projek"}</button>
        <button type="button" className="link" onClick={() => setRekomendasi(null)}>Kembali mengubah informasi</button>
      </div>}

      <div className="card">
        <h3>Projek saya</h3>
        {proyek.length === 0 && <p className="muted">Belum ada projek.</p>}
        <table><tbody>{proyek.map((p) => (
          <tr key={p.id}>
            <td><Link href={`/pertanian/${p.id}`}>{p.nama}</Link></td>
            <td>{p.nama_tanaman.replaceAll("_", " ")}</td>
            <td className="num">{p.luas_m2} m²</td>
          </tr>
        ))}</tbody></table>
      </div>
    </Shell>
  );
}
