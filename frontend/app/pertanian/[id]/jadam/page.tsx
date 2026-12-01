"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Shell from "../../../../components/Shell";
import { api } from "../../../../lib/api";

const fmt = (value?: string | null) => value
  ? new Date(value + "T00:00:00").toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })
  : "Belum ditentukan";
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const plusDays = (value: string, days: number) => {
  const d = new Date(value + "T00:00:00"); d.setDate(d.getDate() + days); return iso(d);
};
const today = () => iso(new Date());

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
      setRencana(rp); setAnalisis(ap); setError("");
    } catch (e: any) { setError(e.message || "Gagal memuat panduan proyek."); }
    finally { setLoading(false); }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const events = useMemo(() => {
    if (!rencana) return [];
    const result: any[] = [];
    for (const item of rencana.input || []) {
      for (const phase of item.detail_fase || []) {
        const useDate = phase.tanggal_penggunaan_pertama;
        if (!useDate) continue;
        const lead = item.waktu_proses_hari_max ?? phase.waktu_proses_hari_max;
        if (phase.mode === "terjadwal") {
          const productionDate = phase.tanggal_mulai_produksi || (lead != null ? plusDays(useDate, -Number(lead)) : null);
          result.push({ date: productionDate, title: `Mulai persiapan ${item.kode}`, detail: `${item.nama}. Target penggunaan fase: ${fmt(useDate)}.`, type: "produksi", status: productionDate ? "Tanggal berdasarkan parameter proses master" : "Waktu proses belum ditentukan", code: item.kode });
        } else if (phase.mode === "berdasarkan_pengamatan") {
          const reviewDate = lead != null ? plusDays(useDate, -Number(lead)) : useDate;
          result.push({ date: reviewDate, title: `Periksa kesiapan ${item.kode}`, detail: `${item.nama}. Periksa stok dan resep sebelum fase ${phase.fase}. Produksi/aplikasi hanya bila dibutuhkan.`, type: "pengamatan", status: lead != null ? "Pengingat kesiapan, bukan perintah aplikasi" : "Tanggal fase tanaman; waktu produksi belum tervalidasi", code: item.kode });
        } else if (phase.mode === "pendamping_aplikasi") {
          result.push({ date: useDate, title: "Tinjau kebutuhan JWA", detail: "JWA hanya dipertimbangkan sebagai pembasah/pendamping bila larutan utama memerlukannya dan campurannya kompatibel.", type: "kondisional", status: "Tidak diproduksi atau diaplikasikan otomatis", code: item.kode });
        }
      }
    }
    for (const step of analisis?.analisis?.langkah || []) {
      const title = String(step.fase || ""), task = String(step.tugas || "");
      if (/jadam|jlf|jms|jhs|js|jwa|pupuk|hama|penyakit|pengamatan/i.test(title + " " + task)) {
        result.push({ date: step.tanggal || null, title: title || "Kegiatan budidaya", detail: task, type: "budidaya", status: "Kegiatan budidaya dari data master tanaman", code: "" });
      }
    }
    return result.sort((a, b) => (a.date || "9999").localeCompare(b.date || "9999"));
  }, [rencana, analisis]);

  const upcoming = events.filter((e) => e.date && e.date >= today()).slice(0, 8);
  const todayTasks = events.filter((e) => e.date === today());

  const ask = async (e: React.FormEvent) => {
    e.preventDefault(); if (question.trim().length < 3) return;
    setBusy(true); setAiError(""); setAnswer("");
    try {
      const result = await api<any>(`/proyek/${id}/jadam/asisten`, { method: "POST", body: JSON.stringify({ pertanyaan: question.trim() }) });
      setAnswer(result.jawaban || "Asisten tidak mengembalikan jawaban.");
    } catch (err: any) { setAiError(err.message || "Asisten AI belum dapat dihubungi."); }
    finally { setBusy(false); }
  };

  if (loading) return <Shell><p className="muted">Menyiapkan panduan JADAM…</p></Shell>;
  if (error) return <Shell><p className="err">{error}</p><Link href={`/pertanian/${id}`}>Kembali ke proyek</Link></Shell>;

  return (
    <Shell>
      <p><Link href={`/pertanian/${id}`}>← Kembali ke proyek</Link></p>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <div><h2 style={{ marginBottom: 4 }}>Panduan Kegiatan JADAM</h2><p className="muted" style={{ marginTop: 0 }}>{rencana.proyek.tanaman} · {rencana.proyek.luas_m2} m² · mulai {fmt(rencana.proyek.tanggal_mulai)}</p></div>
        <Link href={`/pertanian/${id}/jadam/manajemen`}>Manajemen stok & batch →</Link>
      </div>

      <div className="card" style={{ borderLeft: "5px solid var(--g)" }}>
        <h3 style={{ marginTop: 0 }}>Apa yang perlu dilakukan hari ini?</h3>
        {todayTasks.length ? <ul>{todayTasks.map((x, i) => <li key={i}><b>{x.title}</b> — {x.detail}</li>)}</ul>
          : <p>Belum ada kegiatan khusus JADAM yang jatuh pada hari ini menurut kalender proyek. Lihat persiapan terdekat di bawah dan tetap lakukan pemantauan rutin tanaman.</p>}
        <p className="muted">Panduan ini adalah pengingat kegiatan. Keputusan aplikasi tetap mengikuti kondisi tanaman, hasil pengamatan, dan pemeriksaan keamanan input.</p>
      </div>

      <div className="card">
        <h3>Jadwal persiapan dan kegiatan berikutnya</h3>
        <p className="muted">Tanggal produksi ditampilkan jika parameter waktu proses tersedia. Untuk input kondisional, kalender memberi pengingat memeriksa kesiapan, bukan memerintahkan penyemprotan.</p>
        {!upcoming.length ? <p className="muted">Belum ada kegiatan bertanggal di masa mendatang. Perbarui rencana setelah mengubah data master atau tanggal proyek.</p> : (
          <div style={{ display: "grid", gap: 12 }}>
            {upcoming.map((x, i) => <div key={i} style={{ display: "grid", gridTemplateColumns: "minmax(112px, 150px) 1fr", gap: 12, paddingBottom: 10, borderBottom: "1px solid var(--bd)" }}>
              <div><b>{fmt(x.date)}</b><div className="muted">{x.code || "Budidaya"}</div></div>
              <div><b>{x.title}</b><div>{x.detail}</div><div className="muted">{x.status}</div></div>
            </div>)}
          </div>
        )}
      </div>

      <div className="card">
        <h3>Estimasi kebutuhan input untuk proyek ini</h3>
        <p className="muted">Perhitungan mengikuti luas lahan dan profil tanaman. Jika volume atau resep belum tervalidasi, sistem menjelaskan data yang masih diperlukan dan tidak menampilkan angka seolah-olah pasti.</p>
        <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input</th><th>Tujuan</th><th>Estimasi</th><th>Langkah berikutnya</th></tr></thead>
          <tbody>{(rencana.input || []).map((x: any) => {
            const conditional = ["berdasarkan_pengamatan", "multi_fase", "pendamping_aplikasi"].includes(x.mode);
            const qty = x.total_konsentrat_terjadwal_liter;
            return <tr key={x.kode}>
              <td><b>{x.kode}</b><div className="muted">{x.nama}</div></td><td>{x.fungsi}</td>
              <td>{qty == null ? "Belum dapat dihitung" : `${qty} L konsentrat terjadwal`}<div className="muted">{x.jumlah_batch_penuh == null ? x.status_resep : `${x.jumlah_batch_penuh} batch acuan · ${x.volume_produksi_batch_penuh_liter} L`}</div></td>
              <td>{conditional ? "Pantau kebutuhan, identifikasi sasaran, dan cek kesiapan resep/stok." : x.tanggal_mulai_produksi ? `Mulai persiapan ${fmt(x.tanggal_mulai_produksi)}.` : "Kalibrasi volume, rasio, atau waktu proses terlebih dahulu."}</td>
            </tr>;
          })}</tbody>
        </table></div>
        <p className="muted">{rencana.dasar_perhitungan}</p>
        <button type="button" disabled={busy} onClick={async () => { setBusy(true); try { await api(`/proyek/${id}/jadam/rencana/refresh`, { method: "POST" }); await load(); } catch (e: any) { setError(e.message); } finally { setBusy(false); } }}>Perbarui perhitungan dari data master</button>
      </div>

      <div className="card">
        <h3>Asisten AI JADAM</h3>
        <p className="muted">Tanyakan dengan bahasa sehari-hari. Asisten membaca data proyek dan rencana JADAM ini. Perhitungan volume tetap berasal dari mesin aturan; AI membantu menjelaskan dan memberi langkah belajar.</p>
        <form onSubmit={ask}>
          <label htmlFor="jadam-question">Apa yang ingin Anda ketahui?</label>
          <textarea id="jadam-question" rows={3} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Contoh: Saya baru pertama kali menanam cabai. Apa yang perlu saya siapkan minggu ini?" />
          <button disabled={busy || question.trim().length < 3}>{busy ? "Sedang menjawab…" : "Tanyakan kepada Asisten JADAM"}</button>
        </form>
        {aiError && <p className="err">{aiError}</p>}
        {answer && <div style={{ marginTop: 14, padding: 12, borderRadius: 8, background: "var(--bg)", whiteSpace: "pre-wrap" }}>{answer}</div>}
        <p className="muted">AI opsional menggunakan Ollama lokal. Jawaban AI bukan pengganti pemeriksaan lapangan, SOP, atau validasi dosis.</p>
      </div>

      <div className="card"><h3>Kelola stok dan catatan penggunaan</h3><p>Jika Anda sudah siap mengelola batch produksi, pemeriksaan mutu, stok, dan catatan aplikasi, buka halaman manajemen teknis.</p><Link href={`/pertanian/${id}/jadam/manajemen`}><b>Buka Manajemen Input JADAM →</b></Link></div>
    </Shell>
  );
}
