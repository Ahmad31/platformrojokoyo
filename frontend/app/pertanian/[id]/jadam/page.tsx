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
  const [soilFrequency, setSoilFrequency] = useState(3);
  const [basicFrequency, setBasicFrequency] = useState("");
  const [sprayFrequency, setSprayFrequency] = useState({ JMS: "0", JS: "0", JHS: "0", JWA: "0" });
  const [frequencySaved, setFrequencySaved] = useState(false);


  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [rp, ap] = await Promise.all([
        api<any>(`/proyek/${id}/jadam/rencana`),
        api<any>(`/proyek/${id}/analisis`),
      ]);
      setRencana(rp); setAnalisis(ap);
      const programs = rp.program_dasar_jadam?.program || [];
      const soil = programs.find((x: any) => x.kode === "soil_foundation");
      const basic = programs.find((x: any) => x.kode === "basic_additional");
      setSoilFrequency(soil?.jumlah_aplikasi ?? 3);
      setBasicFrequency(basic?.jumlah_aplikasi != null ? String(basic.jumlah_aplikasi) : "");
      const foliar = rp.estimasi_referensi_jadam?.frekuensi || {};
      setSprayFrequency({ JMS: String(foliar.JMS ?? 0), JS: String(foliar.JS ?? 0), JHS: String(foliar.JHS ?? 0), JWA: String(foliar.JWA ?? 0) });
      setError("");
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
        const reviewDate = phase.tanggal_tinjau_kesiapan || (useDate && lead != null ? plusDays(useDate, -Number(lead)) : useDate);
        if (phase.mode === "terjadwal") {
          const productionDate = phase.tanggal_mulai_produksi || (useDate && lead != null ? plusDays(useDate, -Number(lead)) : null);
          result.push({ date: productionDate, title: `Mulai persiapan ${item.kode} — ${phase.fase}`, detail: `${item.nama}. Target penggunaan fase: ${fmt(useDate)}.`, type: "produksi", status: productionDate ? "Tanggal dihitung dari waktu proses master" : "Waktu proses belum ditentukan; tanggal produksi tidak ditebak", code: item.kode });
          if (useDate) result.push({ date: useDate, title: `Periksa mutu batch ${item.kode} — ${phase.fase}`, detail: "Pastikan batch siap, lolos pemeriksaan, dan masih dalam batas pakai sebelum digunakan.", type: "pemeriksaan", status: "Pemeriksaan aktual tetap diperlukan", code: item.kode });
        } else if (phase.mode === "berdasarkan_pengamatan") {
          result.push({ date: reviewDate, title: `Tinjau kebutuhan ${item.kode} — ${phase.fase}`, detail: `${item.nama}. Amati tanaman dan identifikasi kebutuhan. Produksi/aplikasi hanya bila hasil pengamatan mendukung.`, type: "pengamatan", status: "Pengingat pengamatan, bukan perintah produksi atau aplikasi", code: item.kode });
        } else if (phase.mode === "pendamping_aplikasi") {
          result.push({ date: useDate, title: `Tinjau kebutuhan ${item.kode} — ${phase.fase}`, detail: "Pertimbangkan hanya bila larutan utama memerlukan pembasah dan uji kompatibilitas mendukung.", type: "kondisional", status: "Tidak diproduksi atau diaplikasikan otomatis", code: item.kode });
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
        <h3>Jadwal persiapan input dan kegiatan budidaya</h3>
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
        <h3>Estimasi kebutuhan input satu siklus</h3>
        <p className="muted">Perhitungan mencakup seluruh fase dalam rencana sampai panen. Angka hanya ditampilkan jika volume aplikasi dan rasio telah tervalidasi. Fase kondisional menjadi pengingat pengamatan, bukan kebutuhan aplikasi otomatis.</p>
        <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input / fase</th><th>Estimasi siklus</th><th>Persiapan</th><th>Status</th></tr></thead>
          <tbody>{(rencana.input || []).flatMap((x: any) => (x.detail_fase || []).map((fase: any, i: number) => <tr key={`${x.kode}-${i}`}>
            <td><b>{x.kode} — {fase.fase}</b><div className="muted">{x.nama}</div></td>
            <td>{x.total_konsentrat_terjadwal_liter == null ? "Belum dapat dihitung" : `${x.total_konsentrat_terjadwal_liter} L total terjadwal`}</td>
            <td>{fase.mode === "terjadwal" ? (fase.tanggal_mulai_produksi ? `Mulai ${fmt(fase.tanggal_mulai_produksi)}` : "Waktu proses belum ditentukan") : `Tinjau ${fmt(fase.tanggal_tinjau_kesiapan || fase.tanggal_penggunaan_pertama)}`}</td>
            <td>{fase.mode === "terjadwal" ? "Persiapan dan pemeriksaan batch" : fase.mode === "berdasarkan_pengamatan" ? "Pengamatan; aplikasi sesuai kebutuhan" : "Pendamping bila perlu"}</td>
          </tr>))}</tbody>
        </table></div>
        <p className="muted">{rencana.dasar_perhitungan}</p>
        <button type="button" disabled={busy} onClick={async () => { setBusy(true); try { await api(`/proyek/${id}/jadam/rencana/refresh`, { method: "POST" }); await load(); } catch (e: any) { setError(e.message); } finally { setBusy(false); } }}>Perbarui perhitungan dari data master</button>
      </div>

      <div className="card">
        <h3>Kalkulator program dasar JADAM</h3>
        <p className="muted">Acuan: JADAM Organic Farming, Youngsang Cho (2016), hlm. 214–217. Formula tanah diturunkan proporsional dari luas referensi 3.300 m². Frekuensi Soil Foundation mengikuti rentang 3–4 kali yang disebut dalam program; frekuensi Basic Additional harus Anda tentukan karena buku tidak menetapkan angka universal.</p>
        <div style={{ display: "grid", gap: 10, maxWidth: 420 }}>
          <label>Pengulangan Soil Foundation Builder (3–4 kali)</label>
          <select value={soilFrequency} onChange={(e) => { setSoilFrequency(Number(e.target.value)); setFrequencySaved(false); }}>
            <option value={3}>3 kali</option><option value={4}>4 kali</option>
          </select>
          <label>Basic Additional Fertilizer — jumlah aplikasi sepanjang pertumbuhan</label>
          <input type="number" min="1" max="100" value={basicFrequency} onChange={(e) => { setBasicFrequency(e.target.value); setFrequencySaved(false); }} placeholder="Isi jumlah aplikasi" />
          <button type="button" disabled={busy || !basicFrequency || Number(basicFrequency) < 1 || Number(basicFrequency) > 100} onClick={async () => {
            setBusy(true); setError(""); setFrequencySaved(false);
            try {
              await api("/proyek/" + id + "/jadam/program-dasar", { method: "POST", body: JSON.stringify({ soil_foundation: soilFrequency, basic_additional: Number(basicFrequency), semprot_jms: Number(sprayFrequency.JMS), semprot_js: Number(sprayFrequency.JS), semprot_jhs: Number(sprayFrequency.JHS), semprot_jwa: Number(sprayFrequency.JWA) }) });
              await load(); setFrequencySaved(true);
            } catch (e: any) { setError(e.message || "Gagal menyimpan frekuensi."); }
            finally { setBusy(false); }
          }}>{busy ? "Menyimpan…" : "Simpan frekuensi & hitung ulang"}</button>
          <h4>Frekuensi semprot daun (opsional)</h4>
          <p className="muted">Isi sebagai skenario kebutuhan. JS/JHS tetap berdasarkan pengamatan.</p>
          {(["JMS", "JS", "JHS", "JWA"] as const).map((kode) => <div key={kode} style={{ display: "grid", gridTemplateColumns: "1fr 110px", gap: 10, alignItems: "center" }}><label htmlFor={"freq-" + kode}>{kode} · kali/siklus</label><input id={"freq-" + kode} type="number" min="0" max="100" value={sprayFrequency[kode]} onChange={(e) => { setSprayFrequency(old => ({ ...old, [kode]: e.target.value })); setFrequencySaved(false); }} /></div>)}
          {frequencySaved && <p className="muted">Frekuensi tersimpan.</p>}
        </div>
        {(rencana.program_dasar_jadam?.program || []).map((program: any) => (
          <div key={program.kode} style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--bd)" }}>
            <b>{program.nama}</b> — {program.fase}
            <p className="muted">Jumlah aplikasi: {program.jumlah_aplikasi == null ? "Belum diatur" : program.jumlah_aplikasi + " kali"}. {program.catatan}</p>
            <div style={{ overflowX: "auto" }}><table><thead><tr><th>Input</th><th>Per aplikasi</th><th>Total sesuai frekuensi</th></tr></thead><tbody>
              {(program.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}</td><td>{x.per_aplikasi} {x.satuan}</td><td>{x.total_siklus == null ? "Atur frekuensi dahulu" : x.total_siklus + " " + x.satuan}</td></tr>)}
            </tbody></table></div>
          </div>
        ))}
        <details style={{ marginTop: 12 }}>
          <summary>Estimasi semprot daun</summary>
          <p className="muted">Asumsi awal: 500 L larutan akhir untuk sekitar 3.300 m². Sesuaikan dengan tajuk dan kalibrasi alat.</p>
          <table><thead><tr><th>Input</th><th>Per aplikasi</th><th>Total siklus</th></tr></thead><tbody>
            {(rencana.estimasi_referensi_jadam?.input || []).map((x: any) => <tr key={x.kode}><td>{x.kode}<div className="muted">{x.status === "berdasarkan_pengamatan" ? "Pengamatan" : x.status === "pendamping_aplikasi" ? "Pendamping" : "Opsional"}</div></td><td>{x.per_aplikasi_min_liter}–{x.per_aplikasi_max_liter} L</td><td>{x.total_siklus_min_liter == null ? "Belum diatur" : String(x.total_siklus_min_liter) + "–" + String(x.total_siklus_max_liter) + " L"}</td></tr>) }
          </tbody></table>
          <p className="muted">JWA untuk campuran JMS foliar: {rencana.estimasi_referensi_jadam?.jwa_khusus_jms_foliar_liter ?? 0} L per aplikasi.</p>
        </details>
        <p className="muted">{rencana.program_dasar_jadam?.rumus}</p>
        <a href="https://en.jadam.kr/" target="_blank" rel="noreferrer">Referensi JADAM</a>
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
