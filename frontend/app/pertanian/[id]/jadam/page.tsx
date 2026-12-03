"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Shell from "../../../../components/Shell";
import { api } from "../../../../lib/api";

const CODES = ["JMS", "JLF", "JS", "JHS", "JWA"];
const LABELS: Record<string, string> = {
  JMS: "Mikroorganisme untuk persiapan tanah",
  JLF: "Pupuk cair organik",
  JS: "Input sulfur",
  JHS: "Ekstrak herbal",
  JWA: "Bahan pembasah",
};
const fmt = (v?: string | null) => v
  ? new Date(v + "T00:00:00").toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" })
  : "Belum ditentukan";
const num = (v: number) => Number(v || 0).toLocaleString("id-ID", { maximumFractionDigits: 3 });
const today = () => new Date().toLocaleDateString("sv-SE");

export default function PersiapanJadamPage() {
  const { id } = useParams<{ id: string }>();
  const [rencana, setRencana] = useState<any>(null);
  const [stok, setStok] = useState<any>(null);
  const [batch, setBatch] = useState<any[]>([]);
  const [jumlah, setJumlah] = useState<Record<string, string>>({});
  const [tanggal, setTanggal] = useState<Record<string, string>>({});
  const [nama, setNama] = useState<Record<string, string>>({});
  const [pesan, setPesan] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [rp, rs, bs, prep] = await Promise.all([
        api<any>(`/proyek/${id}/jadam/rencana`),
        api<any>(`/proyek/${id}/jadam/ringkasan-stok`),
        api<any[]>(`/proyek/${id}/jadam/batch`),
        api<any>(`/proyek/${id}/jadam/persiapan`),
      ]);
      setRencana(rp);
      setStok(rs);
      setBatch(bs);
      const nextQty: Record<string, string> = {};
      const nextDate: Record<string, string> = {};
      for (const code of CODES) {
        const rec = (rs.rekomendasi_persiapan || []).find((x: any) => x.kode === code);
        const current = (rs.per_input || []).find((x: any) => x.kode === code);
        const saved = prep.jumlah_rencana_liter?.[code];
        const readyStock = Number(current?.stok_layak_tersedia_liter || 0);
        const suggested = rec?.jumlah_rekomendasi_liter == null
          ? null : Math.max(0, Number(rec.jumlah_rekomendasi_liter) - readyStock);
        const value = saved != null ? Number(saved) : suggested;
        nextQty[code] = value == null ? "" : String(Number(value.toFixed(3)));
        nextDate[code] = prep.tanggal_mulai_produksi?.[code] || rec?.tanggal_mulai_produksi || "";
      }
      setJumlah(nextQty);
      setTanggal(nextDate);
      setError("");
    } catch (e: any) {
      setError(e.message || "Gagal memuat rencana persiapan.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const rows = useMemo(() => CODES.map(code => {
    const rec = (stok?.rekomendasi_persiapan || []).find((x: any) => x.kode === code);
    const current = (stok?.per_input || []).find((x: any) => x.kode === code);
    const planned = jumlah[code] === "" || jumlah[code] == null ? null : Number(jumlah[code]);
    return { code, rec, current, planned };
  }), [stok, jumlah]);

  const save = async () => {
    setSaving(true); setError(""); setPesan("");
    try {
      const jumlah_rencana_liter: Record<string, number> = {};
      const tanggal_mulai_produksi: Record<string, string> = {};
      for (const code of CODES) {
        const raw = jumlah[code];
        if (raw === "" || raw == null || !Number.isFinite(Number(raw)) || Number(raw) < 0) {
          throw new Error(`Isi jumlah rencana ${code} dengan angka 0 atau lebih.`);
        }
        jumlah_rencana_liter[code] = Number(raw);
        if (tanggal[code]) tanggal_mulai_produksi[code] = tanggal[code];
      }
      await api(`/proyek/${id}/jadam/persiapan`, {
        method: "PUT",
        body: JSON.stringify({ jumlah_rencana_liter, tanggal_mulai_produksi }),
      });
      setPesan("Rencana persiapan berhasil disimpan. Jumlah dan tanggal pilihan Anda sudah tersimpan.");
      await load();
    } catch (e: any) {
      setError(e.message || "Gagal menyimpan rencana.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Shell><p className="muted">Memuat rencana persiapan JADAM…</p></Shell>;

  return <Shell>
    <p><Link href={`/pertanian/${id}`}>← Kembali ke proyek</Link></p>
    <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
      <div>
        <h2 style={{ marginBottom: 4 }}>Persiapan Input JADAM</h2>
        <p className="muted" style={{ marginTop: 0 }}>{rencana?.proyek?.tanaman} · {num(rencana?.proyek?.luas_m2 || 0)} m² · mulai {fmt(rencana?.proyek?.tanggal_mulai)}</p>
      </div>
      <Link href={`/pertanian/${id}/jadam/manajemen`}>Stok dan pelaksanaan produksi →</Link>
    </div>

    <div className="card">
      <h3 style={{ marginTop: 0 }}>Jumlah yang perlu disiapkan</h3>
      <p>Sistem sudah mengisi rekomendasi awal berdasarkan luas lahan dan acuan JADAM. Periksa jumlahnya, lalu ubah jika diperlukan. Stok yang sudah layak digunakan otomatis mengurangi jumlah yang perlu diproduksi.</p>
      {error && <p className="err">{error}</p>}
      {pesan && <p style={{ color: "green" }}>{pesan}</p>}
      <div style={{ display: "grid", gap: 14 }}>
        {rows.map(({ code, rec, current, planned }) => {
          const recommendation = rec?.jumlah_rekomendasi_liter;
          const stock = Number(current?.stok_layak_tersedia_liter || 0);
          const firstUse = rec?.tanggal_penggunaan_pertama;
          const lead = rec?.lead_time_hari_max;
          const hasQty = recommendation != null;
          return <div key={code} style={{ borderTop: "1px solid var(--bd)", paddingTop: 12 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap" }}>
              <div>
                <b>{code}</b>
                <div className="muted">{LABELS[code]}</div>
              </div>
              <div style={{ textAlign: "right" }}>
                <div className="muted">Rekomendasi awal</div>
                <b>{hasQty ? `${num(recommendation)} L` : "Belum ada angka acuan"}</b>
              </div>
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))", gap: 10, marginTop: 10 }}>
              <div>
                <div className="muted">Stok layak tersedia</div>
                <b>{num(stock)} L</b>
              </div>
              <div>
                <label htmlFor={`qty-${code}`}>Jumlah yang akan disiapkan (liter)</label>
                <input id={`qty-${code}`} type="number" min="0" step="0.001" value={jumlah[code] ?? ""} onChange={e => setJumlah(v => ({ ...v, [code]: e.target.value }))} placeholder="Masukkan jumlah" />
              </div>
              <div>
                <label htmlFor={`date-${code}`}>Mulai persiapan/produksi</label>
                <input id={`date-${code}`} type="date" value={tanggal[code] || ""} onChange={e => setTanggal(v => ({ ...v, [code]: e.target.value }))} />
              </div>
            </div>
            <div className="muted" style={{ marginTop: 6 }}>
              {firstUse ? `Dibutuhkan mulai sekitar ${fmt(firstUse)}.` : "Waktu penggunaan mengikuti pemantauan dan kebutuhan tanaman."}
              {rec?.tanggal_mulai_produksi ? ` Mulai persiapan disarankan ${fmt(rec.tanggal_mulai_produksi)}.` : " Waktu proses belum ditetapkan di Data Master; tanggal persiapan dapat Anda isi setelah jadwal lokal ditentukan."}
            </div>
            {code === "JLF" && <div className="muted">Pilih subresep sesuai bahan baku (gulma, ikan, atau residu tanaman) sebelum produksi. Jumlah di atas adalah cadangan volume, bukan resep campuran.</div>}
            {code === "JS" && <div className="muted">Cadangan satu aplikasi referensi. Produksi aktual hanya boleh dilakukan oleh operator terlatih sesuai SOP kimia, SDS, dan APD.</div>}
            {code === "JHS" && <div className="muted">Cadangan satu aplikasi referensi. Jenis herbal ditentukan berdasarkan sasaran dan hasil pengamatan.</div>}
            {code === "JWA" && <div className="muted">Cadangan satu aplikasi referensi sebagai bahan pendamping, bukan aplikasi mandiri.</div>}
            {code === "JMS" && <div className="muted">Jumlah awal mengikuti acuan Soil Foundation Builder sebanyak tiga aplikasi. Sesuaikan metode dan kebutuhan aktual sebelum aplikasi.</div>}
          </div>;
        })}
      </div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 16 }}>
        <button type="button" disabled={saving} onClick={save}>{saving ? "Menyimpan…" : "Simpan rencana persiapan"}</button>
        <button type="button" disabled={saving} onClick={load}>Muat ulang rekomendasi</button>
      </div>
    </div>

    <div className="card">
      <h3 style={{ marginTop: 0 }}>Ringkasan persiapan</h3>
      <p>Rencana ini membantu memperkirakan persediaan sebelum dibutuhkan. Menyimpan rencana tidak berarti batch sudah diproduksi atau input harus langsung diaplikasikan.</p>
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead><tr><th>Input</th><th>Jumlah rencana</th><th>Stok layak</th><th>Perlu disiapkan</th></tr></thead>
          <tbody>{rows.map(({ code, current, planned }) => {
            const stock = Number(current?.stok_layak_tersedia_liter || 0);
            return <tr key={code}>
              <td><b>{code}</b></td>
              <td>{planned == null || !Number.isFinite(planned) ? "—" : `${num(planned)} L`}</td>
              <td>{num(stock)} L</td>
              <td>{planned == null || !Number.isFinite(planned) ? "—" : `${num(Math.max(0, planned - stock))} L`}</td>
            </tr>;
          })}</tbody>
        </table>
      </div>
      <p className="muted">Perhitungan JS, JHS, dan JWA menggunakan cadangan satu aplikasi dari rentang referensi, bukan kepastian bahwa aplikasi tersebut diperlukan. Jangan mengaplikasikan tanpa identifikasi sasaran, pengamatan, dan uji lokal.</p>
      <Link href={`/pertanian/${id}/jadam/manajemen`}>Lihat stok batch, pemeriksaan mutu, dan catatan aplikasi →</Link>
    </div>
  </Shell>;
}
