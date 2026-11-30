"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import Shell from "../../../components/Shell";
import { api, rp } from "../../../lib/api";

const Bahan = ({ judul, items }: { judul: string; items: any[] }) =>
  items.length === 0 ? null : (
    <div className="card">
      <h3>{judul}</h3>
      <table><tbody>
        {items.map((k) => (
          <tr key={k.nama}>
            <td>{k.nama}<div className="muted">{k.catatan}</div></td>
            <td className="num">{k.jumlah} {k.satuan}</td>
          </tr>
        ))}
      </tbody></table>
    </div>
  );

export default function Detail() {
  const { id } = useParams<{ id: string }>();
  const [d, setD] = useState<any>(null);
  const [rencanaJadam, setRencanaJadam] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!/^\d+$/.test(String(id)) || Number(id) <= 0) {
      setErr(`ID proyek tidak valid: "${id}". Pastikan response POST /proyek mengembalikan id integer dan URL detail menggunakan ID tersebut.`);
      return;
    }
    Promise.all([api(`/proyek/${id}/analisis`), api(`/proyek/${id}/jadam/rencana`)]).then(([analisis, rencana]) => { setD(analisis); setRencanaJadam(rencana); }).catch((e) => setErr(e.message));
  }, [id]);

  const a = d?.analisis;
  return (
    <Shell>
      <Link href="/pertanian">← Semua projek</Link> · <Link href={`/pertanian/${id}/pelaksanaan`}><b>Mulai pelaksanaan →</b></Link> · <Link href={`/pertanian/${id}/laporan`}>Laporan</Link> · <Link href={`/pertanian/${id}/bibit`}>Kalkulator bibit</Link> · <Link href={`/pertanian/${id}/jadam`}><b>Manajemen JADAM →</b></Link>
      {err && <p className="err">{err}</p>}
      {!a ? (
        !err && <p className="muted">Menganalisis…</p>
      ) : (
        <>
          <h2>{d.proyek.nama}</h2>
          <p className="muted">
            {a.tanaman.nama} · {d.proyek.luas_m2} m² · air {d.proyek.sumber_air === "beli" ? "beli" : "milik sendiri"}
          </p>

          <div className="card">
            <h3>Jadwal rekomendasi budidaya</h3>
            {d.jadwal_rekomendasi && <table><tbody>
              <tr><td>Mulai persiapan</td><td>{d.jadwal_rekomendasi.tanggal_mulai_persiapan}</td></tr>
              {d.jadwal_rekomendasi.tanggal_semai && <tr><td>Perkiraan semai</td><td>{d.jadwal_rekomendasi.tanggal_semai}</td></tr>}
              <tr><td>{d.jadwal_rekomendasi.metode_tanam === "semai" ? "Perkiraan pindah tanam" : "Perkiraan tanam langsung"}</td><td><b>{d.jadwal_rekomendasi.tanggal_tanam}</b></td></tr>
              <tr><td>Perkiraan panen perdana</td><td>{d.jadwal_rekomendasi.tanggal_panen_perdana}</td></tr>
              <tr><td>Perkiraan panen selesai</td><td>{d.jadwal_rekomendasi.tanggal_panen_selesai}</td></tr>
            </tbody></table>}
            <p className="muted">{d.jadwal_rekomendasi?.dasar || "Jadwal dihitung dari data master tanaman."}</p>
            <p><b>Status:</b> {d.proyek.jadwal_dikonfirmasi ? "Rencana telah dikonfirmasi" : "Rencana awal belum dikonfirmasi"}</p>
            <h4>Informasi lahan</h4>
            <p>{(d.analisis_lahan?.data_tersedia || []).join(" · ")}</p>
            {(d.analisis_lahan?.data_opsional_belum_tersedia || []).length > 0 && <p className="muted">Data opsional yang belum tersedia: {d.analisis_lahan.data_opsional_belum_tersedia.join(", ")}</p>}
          </div>

          {rencanaJadam && (
            <div className="card">
              <h3>Rencana kebutuhan input JADAM</h3>
              <p className="muted">Status kalibrasi: {rencanaJadam.kalibrasi.status === "terkalibrasi" ? "Terkalibrasi" : "Belum terkalibrasi"}. {rencanaJadam.kalibrasi.panduan}</p>
              <table><thead><tr><th>Input</th><th>Perkiraan konsentrat</th><th>Status</th></tr></thead><tbody>
                {rencanaJadam.input.map((x: any) => <tr key={x.kode}>
                  <td><b>{x.kode}</b><div className="muted">{x.nama}</div></td>
                  <td>{x.konsentrat_per_aplikasi_liter == null ? "Belum dapat dihitung" : `${x.konsentrat_per_aplikasi_liter} L/aplikasi`}<div className="muted">{x.total_konsentrat_terjadwal_liter == null ? "Total belum dihitung" : `Total ${x.total_konsentrat_terjadwal_liter} L`}</div></td>
                  <td>{x.status_rencana}</td>
                </tr>)}
              </tbody></table>
              <p><Link href={`/pertanian/${id}/jadam`}><b>Kelola produksi batch dan aplikasi JADAM →</b></Link></p>
            </div>
          )}

          <Bahan judul="Persiapan pupuk organik" items={a.persiapan.pupuk} />
          <Bahan judul="Persiapan pestisida organik" items={a.persiapan.pestisida} />
          <Bahan judul="Persiapan sebelum olah lahan" items={a.persiapan.lahan} />

          {a.bibit && (
            <div className="card">
              <h3>Kebutuhan bibit (perkiraan)</h3>
              <table><tbody>
                <tr><td>Populasi tanaman</td><td className="num">{a.bibit.populasi.tanaman.toLocaleString("id-ID")} ({a.bibit.populasi.per_ha.toLocaleString("id-ID")}/ha)</td></tr>
                {a.bibit.bibit.siap_tanam != null && <tr><td>Bibit siap tanam (+ sulam)</td><td className="num">{a.bibit.bibit.siap_tanam.toLocaleString("id-ID")}</td></tr>}
                <tr><td>Biji {a.bibit.metode_tanam === "semai" ? "yang disemai" : "yang ditebar"}</td><td className="num">{a.bibit.bibit.biji.toLocaleString("id-ID")} ({a.bibit.bibit.gram} g)</td></tr>
                {a.bibit.bibit.tray != null && <tr><td>Tray semai ({a.bibit.bibit.sel_per_tray} sel)</td><td className="num">{a.bibit.bibit.tray}</td></tr>}
              </tbody></table>
              <p className="muted"><Link href={`/pertanian/${id}/bibit`}>Buka kalkulator bibit: atur jarak tanam dan ukuran lahan →</Link></p>
            </div>
          )}

          <div className="card">
            <h3>Langkah kerja (semai → panen)</h3>
            <table><tbody>
              {a.langkah.map((l: any, i: number) => (
                <tr key={i}><td>{l.tanggal}</td><td><b>{l.fase}</b><div className="muted">{l.tugas}{l.ulang_hari > 0 && ` Diulang tiap ${l.ulang_hari} hari sampai ${l.sampai_tanggal}.`}</div></td></tr>
              ))}
            </tbody></table>
          </div>

          <div className="card">
            <h3>Estimasi biaya</h3>
            <table><tbody>
              {Object.entries(a.biaya.rincian).map(([k, v]) => (
                <tr key={k}><td>{k}</td><td className="num">{rp(v as number)}</td></tr>
              ))}
              <tr><td>Biaya tak terduga</td><td className="num">{rp(a.biaya.tak_terduga)}</td></tr>
              <tr><td><b>Total</b></td><td className="num"><b>{rp(a.biaya.total)}</b></td></tr>
            </tbody></table>
            <p className="muted">Titik impas: {a.biaya.titik_impas_kg} kg pada harga {rp(a.biaya.harga_jual_per_kg)}/kg</p>
          </div>

          <div className="card">
            <h3>Estimasi keuntungan</h3>
            <div style={{ overflowX: "auto" }}><table>
              <thead><tr><th>Skenario</th><th className="num">Panen (kg)</th><th className="num">Terjual (kg)</th><th className="num">Harga/kg</th><th className="num">Pendapatan</th><th className="num">Biaya</th><th className="num">Laba</th><th className="num">ROI</th><th className="num">Laba/bulan</th></tr></thead>
              <tbody>
                {Object.entries(a.keuntungan).map(([k, s]: [string, any]) => (
                  <tr key={k}>
                    <td>{k}</td><td className="num">{s.panen_kg}</td><td className="num">{s.terjual_kg}</td><td className="num">{rp(s.harga_kg)}</td>
                    <td className="num">{rp(s.pendapatan)}</td><td className="num">{rp(s.biaya)}</td>
                    <td className="num"><b>{rp(s.laba)}</b></td><td className="num">{s.roi_persen}%</td><td className="num">{rp(s.laba_per_bulan)}</td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          </div>

          <div className="card">
            <h3>Dasar perhitungan</h3>
            <table><tbody>
              {a.dasar.map((x: any) => <tr key={x.label}><td style={{ whiteSpace: "nowrap" }}>{x.label}</td><td className="muted">{x.nilai}</td></tr>)}
            </tbody></table>
            <p className="muted">Faktor skenario, susut, dan biaya pascapanen dapat diatur di halaman Admin.</p>
          </div>

          <div className="card">
            <h3>Pengolahan limbah</h3>
            <table><tbody>
              {a.limbah.map((l: any) => (
                <tr key={l.limbah}><td><b>{l.limbah}</b><div className="muted">{l.pengolahan}</div></td><td className="num">≈ {rp(l.nilai_estimasi)}</td></tr>
              ))}
            </tbody></table>
          </div>

          <div className="card">
            <h3>Perawatan lahan setelah panen</h3>
            <ul>{a.pasca_panen.map((t: string) => <li key={t}>{t}</li>)}</ul>
          </div>
          <p className="muted">{a.catatan}</p>
        </>
      )}
    </Shell>
  );
}
