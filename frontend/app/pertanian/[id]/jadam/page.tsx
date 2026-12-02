"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Shell from "../../../../components/Shell";
import { api } from "../../../../lib/api";

const fmt = (value?: string | null) => value
  ? new Date(value + "T00:00:00").toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })
  : "Belum ditentukan";
const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const angka = (v: number) => Number(v || 0).toLocaleString("id-ID", { maximumFractionDigits: 3 });

export default function PanduanJadam() {
  const { id } = useParams<{ id: string }>();
  const [rencana, setRencana] = useState<any>(null);
  const [analisis, setAnalisis] = useState<any>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [aiError, setAiError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [rp, ap] = await Promise.all([
        api<any>(`/proyek/${id}/jadam/rencana`),
        api<any>(`/proyek/${id}/analisis`),
      ]);
      setRencana(rp);
      setAnalisis(ap);
      setError("");
    } catch (e: any) {
      setError(e.message || "Gagal memuat rencana JADAM.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const events = useMemo(() => {
    if (!rencana) return [];
    const result: any[] = [];
    for (const item of rencana.input || []) {
      for (const phase of item.detail_fase || []) {
        const useDate = phase.tanggal_penggunaan_pertama;
        const date = phase.mode === "terjadwal"
          ? phase.tanggal_mulai_produksi || useDate
          : phase.tanggal_tinjau_kesiapan || useDate;
        result.push({
          date,
          title: phase.mode === "terjadwal"
            ? `Persiapan ${item.kode} — ${phase.fase}`
            : `Pengamatan ${item.kode} — ${phase.fase}`,
          detail: phase.mode === "terjadwal"
            ? `${item.nama}. Periksa mutu batch sebelum penggunaan.`
            : `${item.nama}. Catat kondisi tanaman; ini bukan perintah produksi atau aplikasi.`,
          code: item.kode,
          status: phase.mode === "terjadwal" ? "Persiapan terencana" : "Keputusan berdasarkan pengamatan",
        });
      }
    }
    for (const step of analisis?.analisis?.langkah || []) {
      const title = String(step.fase || "");
      const task = String(step.tugas || "");
      if (/jadam|jlf|jms|jhs|js|jwa|pupuk|hama|penyakit|pengamatan/i.test(title + " " + task)) {
        result.push({ date: step.tanggal || null, title: title || "Kegiatan budidaya", detail: task, code: "Budidaya", status: "SOP tanaman" });
      }
    }
    return result.filter(x => x.date).sort((a, b) => a.date.localeCompare(b.date));
  }, [rencana, analisis]);

  const upcoming = events.filter(e => e.date >= today()).slice(0, 8);
  const todayTasks = events.filter(e => e.date === today());

  const refresh = async () => {
    setBusy(true);
    setError("");
    try {
      await api(`/proyek/${id}/jadam/rencana/refresh`, { method: "POST" });
      await load();
    } catch (e: any) {
      setError(e.message || "Gagal memperbarui rencana.");
    } finally {
      setBusy(false);
    }
  };

  const ask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (question.trim().length < 3) return;
    setBusy(true); setAiError(""); setAnswer("");
    try {
      const result = await api<any>(`/proyek/${id}/jadam/asisten`, {
        method: "POST", body: JSON.stringify({ pertanyaan: question.trim() }),
      });
      setAnswer(result.jawaban || "Asisten tidak mengembalikan jawaban.");
    } catch (err: any) {
      setAiError(err.message || "Asisten AI belum dapat dihubungi.");
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <Shell><p className="muted">Menyiapkan panduan JADAM…</p></Shell>;
  if (error && !rencana) return <Shell><p className="err">{error}</p><Link href={`/pertanian/${id}`}>Kembali ke proyek</Link></Shell>;

  const programs = rencana?.program_dasar_jadam?.program || [];
  const inputs = rencana?.input || [];

  return (
    <Shell>
      <p><Link href={`/pertanian/${id}`}>← Kembali ke proyek</Link></p>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <div>
          <h2 style={{ marginBottom: 4 }}>Rencana JADAM</h2>
          <p className="muted" style={{ marginTop: 0 }}>{rencana.proyek.tanaman} · {rencana.proyek.luas_m2} m² · mulai {fmt(rencana.proyek.tanggal_mulai)}</p>
        </div>
        <Link href={`/pertanian/${id}/jadam/manajemen`}>Stok & produksi →</Link>
      </div>
      {error && <p className="err">{error}</p>}

      <div className="card">
        <h3 style={{ marginTop: 0 }}>Ringkasan kebutuhan</h3>
        <p className="muted">Sistem mengambil resep dan aturan dari Data Master JADAM, lalu menghitung angka berdasarkan luas proyek. Pengukuran lapangan hanya diperlukan untuk parameter yang berubah menurut alat, tanaman, atau kondisi lahan.</p>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(145px, 1fr))", gap: 10 }}>
          <div><div className="muted">Luas proyek</div><b>{angka(rencana.proyek.luas_m2)} m²</b></div>
          <div><div className="muted">Input dalam master</div><b>{inputs.length} jenis</b></div>
          <div><div className="muted">Program referensi</div><b>{programs.length} program</b></div>
          <div><div className="muted">Status kalibrasi</div><b>{rencana.kalibrasi?.status === "terkalibrasi" ? "Tersedia" : "Sebagian perlu ukur"}</b></div>
        </div>
      </div>

      <div className="card">
        <h3>Apa yang perlu dilakukan hari ini?</h3>
        {todayTasks.length ? <ul>{todayTasks.map((x, i) => <li key={i}><b>{x.title}</b> — {x.detail}</li>)}</ul>
          : <p>Belum ada tugas khusus yang dijadwalkan hari ini. Tetap lakukan pengamatan rutin sesuai SOP tanaman.</p>}
        <p className="muted">Pengamatan membantu menentukan apakah input kondisional benar-benar diperlukan. Pengingat bukan perintah otomatis untuk membuat atau mengaplikasikan input.</p>
      </div>

      <div className="card">
        <h3>Program dasar JADAM</h3>
        <p className="muted">Kebutuhan per aplikasi dihitung otomatis dari angka referensi dan luas lahan. Frekuensi yang tidak ditetapkan secara universal tidak dipaksakan oleh sistem.</p>
        {programs.map((program: any) => (
          <div key={program.kode} style={{ paddingTop: 12, marginTop: 12, borderTop: "1px solid var(--bd)" }}>
            <b>{program.nama}</b>
            <div className="muted">{program.fase}</div>
            {program.jumlah_aplikasi_min && program.jumlah_aplikasi_max
              ? <p><b>Rentang referensi: {program.jumlah_aplikasi_min}–{program.jumlah_aplikasi_max} aplikasi</b></p>
              : <p className="muted">Jumlah aplikasi mengikuti kebutuhan tanaman dan catatan pelaksanaan; tidak ada angka universal yang dipaksakan.</p>}
            <div style={{ overflowX: "auto" }}>
              <table><thead><tr><th>Bahan/input</th><th className="num">Per aplikasi</th><th className="num">Total referensi</th></tr></thead>
                <tbody>{(program.input || []).map((x: any) => (
                  <tr key={x.kode}>
                    <td><b>{x.kode}</b></td>
                    <td className="num">{angka(x.per_aplikasi)} {x.satuan}</td>
                    <td className="num">{x.total_siklus_min != null
                      ? `${angka(x.total_siklus_min)}–${angka(x.total_siklus_max)} ${x.satuan}`
                      : "Per aplikasi; catat total aktual"}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
            <p className="muted">{program.catatan}</p>
          </div>
        ))}
        <p className="muted">{rencana.program_dasar_jadam?.catatan_skala} · Sumber: {rencana.program_dasar_jadam?.sumber}</p>
      </div>

      <div className="card">
        <h3>Input JADAM per fase tanaman</h3>
        <p className="muted">Status membedakan kebutuhan terjadwal, input berdasarkan pengamatan, dan bahan pendamping. Angka konsentrat hanya muncul bila volume aplikasi dan rasio pengenceran mempunyai dasar tervalidasi.</p>
        {inputs.map((item: any) => (
          <details key={item.kode} style={{ borderTop: "1px solid var(--bd)", padding: "12px 0" }}>
            <summary style={{ cursor: "pointer" }}>
              <b>{item.kode} — {item.nama}</b>
              <span className="muted"> · {item.status_rencana === "siap_dihitung" ? "Dapat dihitung" : item.status_rencana === "kondisional" ? "Berdasarkan pengamatan" : item.status_rencana === "pendamping_kondisional" ? "Pendamping bila perlu" : "Menunggu kalibrasi"}</span>
            </summary>
            <p>{item.fungsi}</p>
            <p className="muted">{item.instruksi}</p>
            <table><tbody>
              <tr><td>Kebutuhan konsentrat terjadwal</td><td className="num"><b>{item.total_konsentrat_terjadwal_liter == null ? "Belum dihitung" : `${angka(item.total_konsentrat_terjadwal_liter)} L`}</b></td></tr>
              <tr><td>Ukuran batch acuan</td><td className="num">{item.batch_acuan_liter == null ? "Belum ditetapkan" : `${angka(item.batch_acuan_liter)} L`}</td></tr>
              <tr><td>Waktu proses</td><td className="num">{item.waktu_proses_hari_min == null ? "Ikuti SOP resep" : `${item.waktu_proses_hari_min}–${item.waktu_proses_hari_max} hari`}</td></tr>
            </tbody></table>
            {(item.bahan_resep || []).length > 0 && <>
              <h4>Bahan resep master</h4>
              <table><tbody>{item.bahan_resep.map((b: any, i: number) => <tr key={i}><td>{b.bahan}</td><td className="num">{angka(b.jumlah)} {b.satuan}</td></tr>)}</tbody></table>
            </>}
            {(item.bahan_produksi_estimasi || []).length > 0 && <>
              <h4>Estimasi bahan untuk kebutuhan proyek</h4>
              <table><tbody>{item.bahan_produksi_estimasi.map((b: any, i: number) => <tr key={i}><td>{b.bahan}</td><td className="num">{angka(b.jumlah)} {b.satuan}</td></tr>)}</tbody></table>
            </>}
            <h4>Tahapan/fase</h4>
            {(item.detail_fase || []).map((phase: any, i: number) => (
              <div key={i} style={{ padding: "8px 0", borderTop: "1px solid var(--bd)" }}>
                <b>{phase.fase}</b>
                <div className="muted">{phase.mode === "terjadwal" ? "Terjadwal" : phase.mode === "berdasarkan_pengamatan" ? "Berdasarkan pengamatan" : "Pendamping bila diperlukan"}</div>
                <div>{phase.total_konsentrat_liter == null ? "Tidak ada angka aplikasi otomatis." : `Konsentrat: ${angka(phase.total_konsentrat_liter)} L`}</div>
                <div className="muted">Tinjau: {fmt(phase.tanggal_tinjau_kesiapan || phase.tanggal_penggunaan_pertama)}{phase.tanggal_mulai_produksi ? ` · Persiapan produksi: ${fmt(phase.tanggal_mulai_produksi)}` : ""}</div>
              </div>
            ))}
            <h4>Proses, penyimpanan, dan keselamatan</h4>
            <p>{item.proses || "Ikuti SOP resep yang sudah diverifikasi."}</p>
            <p className="muted">{item.penyimpanan}</p>
            <p className="muted"><b>Keselamatan:</b> {item.apd}</p>
            {(item.sumber_referensi || []).length > 0 && <p className="muted">Referensi: {(item.sumber_referensi || []).map((url: string, i: number) => <span key={url}>{i > 0 ? " · " : ""}<a href={url} target="_blank" rel="noreferrer">JADAM {i + 1}</a></span>)}</p>}
          </details>
        ))}
        <p className="muted">{rencana.kalibrasi?.panduan}</p>
      </div>

      <div className="card">
        <h3>Jadwal persiapan dan pengamatan</h3>
        {!upcoming.length ? <p className="muted">Belum ada kegiatan bertanggal ke depan.</p> : (
          <div style={{ display: "grid", gap: 12 }}>
            {upcoming.map((x, i) => <div key={i} style={{ display: "grid", gridTemplateColumns: "minmax(112px, 150px) 1fr", gap: 12, paddingBottom: 10, borderBottom: "1px solid var(--bd)" }}>
              <div><b>{fmt(x.date)}</b><div className="muted">{x.code}</div></div>
              <div><b>{x.title}</b><div>{x.detail}</div><div className="muted">{x.status}</div></div>
            </div>)}
          </div>
        )}
      </div>

      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
          <div><h3 style={{ margin: 0 }}>Data dan perhitungan</h3><p className="muted">Rencana proyek memakai snapshot master. Perbarui secara sengaja jika master JADAM berubah.</p></div>
          <button type="button" disabled={busy} onClick={refresh}>{busy ? "Memperbarui…" : "Perbarui dari Data Master"}</button>
        </div>
      </div>

      <div className="card">
        <h3>Asisten AI JADAM</h3>
        <p className="muted">Tanyakan cara membaca rencana atau langkah pengamatan. Mesin perhitungan tetap menjadi sumber angka; AI hanya membantu menjelaskan.</p>
        <form onSubmit={ask}>
          <label htmlFor="jadam-question">Pertanyaan</label>
          <textarea id="jadam-question" rows={3} value={question} onChange={e => setQuestion(e.target.value)} placeholder="Contoh: Bagaimana cara mengamati kebutuhan nutrisi tomat?" />
          <button disabled={busy || question.trim().length < 3}>{busy ? "Sedang menjawab…" : "Tanyakan kepada Asisten JADAM"}</button>
        </form>
        {aiError && <p className="err">{aiError}</p>}
        {answer && <div style={{ marginTop: 14, padding: 12, borderRadius: 8, background: "var(--bg)", whiteSpace: "pre-wrap" }}>{answer}</div>}
        <p className="muted">AI opsional menggunakan Ollama lokal. Ikuti referensi, SOP, SDS, dan pemeriksaan lapangan.</p>
      </div>
    </Shell>
  );
}
