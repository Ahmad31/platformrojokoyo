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
      <Link href="/pertanian">← Semua projek</Link> · <Link href={`/pertanian/${id}/pelaksanaan`}><b>Mulai pelaksanaan →</b></Link> · <Link href={`/pertanian/${id}/laporan`}>Laporan</Link> · <Link href={`/pertanian/${id}/bibit`}>Kalkulator bibit</Link> · <Link href={`/pertanian/${id}/jadam`}><b>Panduan JADAM →</b></Link>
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
              <h3>Estimasi kebutuhan input JADAM satu siklus</h3>
              <p className="muted">Mencakup fase budidaya yang tercatat sampai panen. Kuantitas hanya dihitung dari kalibrasi dan rasio tervalidasi; fase pengamatan tidak dianggap sebagai aplikasi wajib.</p>
              <div style={{ display: "grid", gap: 10 }}>
                {rencanaJadam.input.map((x: any) => <div key={x.kode} style={{ border: "1px solid var(--bd)", borderRadius: 8, padding: 10 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap" }}>
                    <b>{x.kode} — {x.nama}</b>
                    <b>{x.total_konsentrat_terjadwal_liter == null ? "Perlu kalibrasi" : `${x.total_konsentrat_terjadwal_liter} L / siklus`}</b>
                  </div>
                  <div className="muted">{x.instruksi}</div>
                  {(x.detail_fase || []).map((fase: any, i: number) => <div key={i} style={{ marginTop: 8, paddingTop: 8, borderTop: "1px solid var(--bd)" }}>
                    <b>{fase.fase}</b> <span className="muted">· {fase.mode === "terjadwal" ? "Terjadwal" : fase.mode === "berdasarkan_pengamatan" ? "Berdasarkan pengamatan" : "Pendamping bila diperlukan"}</span>
                    <div className="muted">Tinjau kesiapan: {fase.tanggal_tinjau_kesiapan || fase.tanggal_penggunaan_pertama || "Belum ditentukan"}</div>
                    {fase.tanggal_mulai_produksi && <div>Mulai persiapan: <b>{fase.tanggal_mulai_produksi}</b></div>}
                    {fase.total_konsentrat_liter != null && <div>Kebutuhan fase: {fase.total_konsentrat_liter} L konsentrat</div>}
                    {fase.mode === "terjadwal" && !fase.tanggal_mulai_produksi && <div className="muted">Waktu proses belum dikonfigurasi; tanggal produksi belum dapat ditentukan.</div>}
                  </div>)}
                </div>)}
              </div>
              <h4>Program dasar tanah</h4>
              {(rencanaJadam.program_dasar_jadam?.program || []).map((program: any) => <div key={program.kode} style={{ marginBottom: 10 }}><b>{program.nama}</b> · {program.jumlah_aplikasi == null ? "Frekuensi belum diatur" : program.jumlah_aplikasi + " kali"}<table><thead><tr><th>Input</th><th>Per aplikasi</th><th>Total</th></tr></thead><tbody>{(program.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.per_aplikasi} {x.satuan}</td><td>{x.total_siklus == null ? "Atur frekuensi" : x.total_siklus + " " + x.satuan}</td></tr>)}</tbody></table></div>)}
              <h4>Semprot daun · rentang per aplikasi</h4>
              <table><thead><tr><th>Input</th><th>Estimasi</th></tr></thead><tbody>{(rencanaJadam.estimasi_referensi_jadam?.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.per_aplikasi_min_liter}–{x.per_aplikasi_max_liter} L</td></tr>)}</tbody></table>
              <p className="muted">Asumsi 500 L/3.300 m². JS/JHS sesuai pengamatan. JWA JMS foliar: {rencanaJadam.estimasi_referensi_jadam?.jwa_khusus_jms_foliar_liter ?? 0} L.</p>
              <p><Link href={`/pertanian/${id}/jadam`}><b>Buka Panduan Kegiatan JADAM →</b></Link></p>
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
