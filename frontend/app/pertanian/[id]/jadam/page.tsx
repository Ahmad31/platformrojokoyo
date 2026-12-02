"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Shell from "../../../../components/Shell";
import { api } from "../../../../lib/api";

const KODE = ["JMS", "JLF", "JS", "JHS", "JWA"];
const fmt = (value?: string | null) => value
  ? new Date(value + "T00:00:00").toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" })
  : "Belum ditentukan";
const angka = (v: number) => Number(v || 0).toLocaleString("id-ID", { maximumFractionDigits: 3 });
const today = () => new Date().toLocaleDateString("sv-SE");
const minusHari = (dateText: string, days: number) => {
  const d = new Date(dateText + "T00:00:00");
  d.setDate(d.getDate() - days);
  return d.toLocaleDateString("sv-SE");
};

export default function PanduanJadam() {
  const { id } = useParams<{ id: string }>();
  const [rencana, setRencana] = useState<any>(null);
  const [stok, setStok] = useState<any>(null);
  const [batch, setBatch] = useState<any[]>([]);
  const [volume, setVolume] = useState<Record<string, string>>({});
  const [target, setTarget] = useState<Record<string, string>>({});
  const [tanggal, setTanggal] = useState<Record<string, string>>({});
  const [namaBatch, setNamaBatch] = useState<Record<string, string>>({});
  const [safety, setSafety] = useState<Record<string, boolean>>({});
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [rp, rs, bs, prep] = await Promise.all([
        api<any>(`/proyek/${id}/jadam/rencana`),
        api<any>(`/proyek/${id}/jadam/ringkasan-stok`),
        api<any[]>(`/proyek/${id}/jadam/batch`),
        api<any>(`/proyek/${id}/jadam/persiapan`),
      ]);
      setRencana(rp); setStok(rs); setBatch(bs);
      setTarget(prev => { const next = { ...prev }; for (const code of KODE) if (next[code] === undefined && prep.target_stok?.[code] != null) next[code] = String(prep.target_stok[code]); return next; });
      const next: Record<string, string> = {};
      for (const code of KODE) {
        const item = (rs.per_input || []).find((x: any) => x.kode === code);
        next[code] = item?.volume_produksi_disarankan_liter != null
          ? String(item.volume_produksi_disarankan_liter) : "";
      }
      setVolume(prev => ({ ...next, ...prev }));
      setError("");
    } catch (e: any) {
      setError(e.message || "Gagal memuat persiapan input JADAM.");
    } finally { setLoading(false); }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  const rows = useMemo(() => KODE.map(code => {
    const plan = (rencana?.input || []).find((x: any) => x.kode === code);
    const stock = (stok?.per_input || []).find((x: any) => x.kode === code);
    const readyDates = (plan?.detail_fase || [])
      .map((x: any) => x.tanggal_penggunaan_pertama)
      .filter(Boolean).sort();
    const firstUse = readyDates[0] || null;
    const leadMax = plan?.waktu_proses_hari_max;
    const leadMin = plan?.waktu_proses_hari_min;
    const productionStart = firstUse && leadMax != null ? minusHari(firstUse, leadMax) : null;
    const latestStart = firstUse && leadMin != null ? minusHari(firstUse, leadMin) : null;
    return { code, plan, stock, firstUse, leadMax, leadMin, productionStart, latestStart };
  }), [rencana, stok]);

  const simpanTarget = async () => {
    setBusy("target"); setError("");
    try {
      const target_stok: Record<string, number | null> = {};
      for (const code of KODE) {
        const raw = target[code];
        const value = raw === undefined || raw.trim() === "" ? null : Number(raw);
        if (value !== null && (!Number.isFinite(value) || value < 0)) throw new Error(`Target stok ${code} harus angka nol atau lebih.`);
        target_stok[code] = value;
      }
      await api(`/proyek/${id}/jadam/persiapan`, { method: "PUT", body: JSON.stringify({ target_stok }) });
      await load();
    } catch (e: any) { setError(e.message || "Gagal menyimpan target persediaan."); }
    finally { setBusy(null); }
  };

  const simpanBatch = async (row: any) => {
    const code = row.code;
    const qty = Number(volume[code]);
    if (!Number.isFinite(qty) || qty <= 0) {
      setError(`Isi volume produksi ${code} lebih besar dari 0 liter.`); return;
    }
    const productionDate = tanggal[code] || row.productionStart || today();
    if (["JS", "JWA"].includes(code) && !safety[code]) {
      setError(`Konfirmasi operator terlatih, SOP, SDS, APD, dan fasilitas keselamatan sebelum mencatat produksi ${code}.`); return;
    }
    if (code === "JLF" && (!row.plan?.batch_acuan_liter || !(row.plan?.bahan_resep || []).length)) {
      setError("JLF belum dapat diproduksi dari planner: admin perlu mengatur subresep bahan baku dan ukuran batch terlebih dahulu."); return;
    }
    setBusy(code); setError("");
    try {
      await api(`/proyek/${id}/jadam/batch`, { method: "POST", body: JSON.stringify({
        jenis: code,
        nama_batch: namaBatch[code] || `${code}-${today()}`,
        volume_liter: qty,
        tanggal_produksi: productionDate,
        perkiraan_siap: row.leadMax != null ? minusHari(productionDate, -row.leadMax) : null,
        batas_pakai: null,
        kondisi_simpan: "",
        catatan: "Volume disesuaikan petani dari Persiapan Input JADAM Proyek. Periksa mutu sebelum menandai layak."
      }) });
      await load();
    } catch (e: any) { setError(e.message || `Gagal mencatat batch ${code}.`); }
    finally { setBusy(null); }
  };

  if (loading) return <Shell><p className="muted">Memuat persiapan input JADAM…</p></Shell>;
  if (error && !rencana) return <Shell><p className="err">{error}</p><Link href={`/pertanian/${id}`}>Kembali ke proyek</Link></Shell>;

  return <Shell>
    <p><Link href={`/pertanian/${id}`}>← Kembali ke proyek</Link></p>
    <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
      <div>
        <h2 style={{ marginBottom: 4 }}>Persiapan Input JADAM Proyek</h2>
        <p className="muted" style={{ marginTop: 0 }}>{rencana?.proyek?.tanaman} · {angka(rencana?.proyek?.luas_m2)} m² · mulai {fmt(rencana?.proyek?.tanggal_mulai)}</p>
      </div>
      <Link href={`/pertanian/${id}/jadam/manajemen`}>Riwayat stok & aplikasi →</Link>
    </div>
    {error && <p className="err">{error}</p>}

    <div className="card">
      <h3 style={{ marginTop: 0 }}>Apa yang sistem siapkan?</h3>
      <p>Sistem menampilkan kelima jenis input sebagai daftar kesiapan awal. Jumlah produksi dihitung dari rencana yang memiliki dasar terukur, dikurangi stok batch yang sudah layak digunakan. Anda dapat mengubah volume produksi sebelum mencatat batch.</p>
      <p className="muted">Penting: menyiapkan persediaan tidak berarti semua input wajib diaplikasikan. Aplikasi tetap mengikuti SOP, pengamatan tanaman, sasaran, dan hasil uji lokal. Nilai yang belum bisa dihitung tidak akan diisi dengan angka perkiraan palsu.</p>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(130px, 1fr))", gap: 10 }}>
        <div><div className="muted">Jenis input disiapkan</div><b>5 jenis</b></div>
        <div><div className="muted">Stok layak tercatat</div><b>{batch.filter(x => x.status === "siap_digunakan").length} batch</b></div>
        <div><div className="muted">Lokasi stok</div><b>Gudang proyek</b></div>
      </div>
    </div>

    <div className="card">
      <h3>Rencana kebutuhan dan produksi</h3>
      <div style={{ overflowX: "auto" }}>
        <table>
          <thead><tr><th>Input</th><th>Kebutuhan rencana</th><th>Stok layak</th><th>Kekurangan</th><th>Waktu persiapan</th><th>Status</th></tr></thead>
          <tbody>{rows.map(row => {
            const s = row.stock || {};
            const configured = s.kebutuhan_konsentrat_liter != null;
            return <tr key={row.code}>
              <td><b>{row.code}</b><div className="muted">{row.plan?.nama || ""}</div></td>
              <td>{configured ? `${angka(s.kebutuhan_konsentrat_liter)} L` : "Belum dapat dihitung"}</td>
              <td>{angka(s.stok_layak_tersedia_liter)} L</td>
              <td>{s.kekurangan_liter == null ? "—" : `${angka(s.kekurangan_liter)} L`}</td>
              <td>{row.firstUse ? <><div>Penggunaan pertama: {fmt(row.firstUse)}</div><div className="muted">{row.productionStart ? `Mulai produksi: ${fmt(row.productionStart)}` : "Lead time belum dikonfigurasi"}</div></> : "Jadwal penggunaan belum ditetapkan"}</td>
              <td>{s.status === "stok_mencukupi" ? "Stok mencukupi" : s.status === "perlu_produksi" ? "Perlu produksi" : row.code === "JLF" ? "Menunggu subresep" : "Menunggu kalibrasi / SOP"}</td>
            </tr>;
          })}</tbody>
        </table>
      </div>
    </div>

    <div className="card">
    <div className="card">
      <h3>Atur target persediaan untuk satu siklus</h3>
      <p>Masukkan jumlah cadangan yang ingin tersedia untuk proyek ini. Sistem membandingkannya dengan kebutuhan terjadwal dan stok layak, lalu menghitung kekurangan serta batch produksi. Kosongkan bila target tambahan tidak ingin ditetapkan; kebutuhan terjadwal yang sudah tervalidasi tetap dihitung.</p>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 12 }}>
        {rows.map(row => <div key={row.code}>
          <label htmlFor={`target-${row.code}`}>{row.code} — target persediaan (L)</label>
          <input id={`target-${row.code}`} type="number" min="0" step="0.001" value={target[row.code] ?? ""} onChange={e => setTarget(v => ({ ...v, [row.code]: e.target.value }))} placeholder="Belum ditetapkan" />
        </div>)}
      </div>
      <button type="button" disabled={busy !== null} onClick={simpanTarget}>{busy === "target" ? "Menyimpan…" : "Simpan target & hitung ulang"}</button>
      <p className="muted">Target persediaan bukan dosis aplikasi. Input kondisional tetap disiapkan sebagai stok antisipasi bila target ditetapkan, tetapi tidak otomatis diaplikasikan.</p>
    </div>

      <h3>Catat produksi batch sesuai kekurangan stok</h3>
      <p className="muted">Volume awal mengikuti rekomendasi kekurangan stok. Anda dapat mengubah volume batch aktual sebelum mencatat produksi. Untuk mengubah target persediaan proyek, gunakan bagian di atas.</p>
      <div style={{ display: "grid", gap: 16 }}>
        {rows.map(row => {
          const code = row.code, plan = row.plan, stock = row.stock || {};
          const calculated = stock.volume_produksi_disarankan_liter;
          const recipeReady = code !== "JLF" || (plan?.batch_acuan_liter && (plan?.bahan_resep || []).length);
          const hazardous = ["JS", "JWA"].includes(code);
          const blocked = !recipeReady;
          return <div key={code} style={{ borderTop: "1px solid var(--bd)", paddingTop: 14 }}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 8, flexWrap: "wrap" }}>
              <b>{code} — {plan?.nama || code}</b>
              <span className="muted">{calculated == null ? "Estimasi belum tersedia" : `Saran produksi: ${angka(calculated)} L`}</span>
            </div>
            {calculated == null && <p className="muted">Admin perlu melengkapi kalibrasi kebutuhan dan rasio yang tervalidasi. Jangan menebak jumlah produksi dari luas lahan saja.</p>}
            {code === "JLF" && blocked && <p className="muted">JLF memerlukan subresep terpisah berdasarkan bahan baku (misalnya gulma, ikan, atau residu tanaman). Admin perlu mengatur resep, ukuran batch, dan waktu proses sebelum produksi dapat direncanakan.</p>}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: 10 }}>
              <div><label htmlFor={`qty-${code}`}>Volume produksi (liter)</label><input id={`qty-${code}`} type="number" min="0.001" step="0.001" value={volume[code] || ""} onChange={e => setVolume(v => ({ ...v, [code]: e.target.value }))} placeholder={calculated == null ? "Belum ada estimasi" : "Sesuaikan volume"} /></div>
              <div><label htmlFor={`date-${code}`}>Tanggal mulai produksi</label><input id={`date-${code}`} type="date" value={tanggal[code] || row.productionStart || today()} onChange={e => setTanggal(v => ({ ...v, [code]: e.target.value }))} /></div>
              <div><label htmlFor={`name-${code}`}>Nama batch (opsional)</label><input id={`name-${code}`} value={namaBatch[code] || ""} onChange={e => setNamaBatch(v => ({ ...v, [code]: e.target.value }))} placeholder={`${code}-${today()}`} /></div>
            </div>
            {hazardous && <div style={{ marginTop: 10, padding: 10, border: "1px solid var(--bd)", borderRadius: 8 }}>
              <p><b>Keselamatan wajib — {code}</b>: produksi hanya oleh operator terlatih dengan SOP yang diverifikasi, SDS tersedia, APD sesuai, wadah kompatibel, dan fasilitas tanggap darurat. KOH/NaOH bersifat korosif; proses dapat menghasilkan panas.</p>
              <label><input type="checkbox" checked={!!safety[code]} onChange={e => setSafety(v => ({ ...v, [code]: e.target.checked }))} /> Saya memastikan seluruh persyaratan keselamatan tersedia sebelum mencatat batch.</label>
            </div>}
            <button type="button" disabled={busy !== null || blocked} onClick={() => simpanBatch(row)}>{busy === code ? "Menyimpan…" : `Catat produksi ${code}`}</button>
          </div>;
        })}
      </div>
    </div>

    <div className="card">
      <h3>Stok batch yang sudah tercatat</h3>
      {!batch.length ? <p className="muted">Belum ada batch produksi. Setelah mencatat batch, lakukan pemeriksaan mutu pada halaman Manajemen Input JADAM sebelum batch dihitung sebagai stok layak.</p> : <div style={{ overflowX: "auto" }}><table>
        <thead><tr><th>Input</th><th>Volume</th><th>Tanggal produksi</th><th>Status mutu</th><th>Stok tersedia</th></tr></thead>
        <tbody>{batch.map(x => <tr key={x.id}><td><b>{x.jenis}</b><div className="muted">{x.nama_batch}</div></td><td>{angka(x.volume_liter)} L</td><td>{fmt(x.tanggal_produksi)}</td><td>{x.status === "siap_digunakan" ? "Layak digunakan" : x.status === "tidak_layak" ? "Tidak layak" : "Menunggu pemeriksaan"}</td><td>{angka(x.volume_tersedia_liter ?? x.volume_liter)} L</td></tr>)}</tbody>
      </table></div>}
      <p className="muted">Batch baru tidak otomatis menjadi stok siap pakai. Petani/operator harus memeriksa mutu dan mencatat hasil pemeriksaan di halaman Manajemen Input JADAM.</p>
      <Link href={`/pertanian/${id}/jadam/manajemen`}>Buka pemeriksaan batch dan catatan aplikasi →</Link>
    </div>

    <div className="card">
      <h3>Catatan transparansi perhitungan</h3>
      <ul>
        <li>Kebutuhan hanya ditampilkan sebagai angka bila volume aplikasi, rasio, dan parameter master yang diperlukan sudah tervalidasi.</li>
        <li>JLF belum memiliki resep universal; subresep per bahan baku harus disiapkan oleh admin.</li>
        <li>JS dan JHS tetap kondisional berdasarkan pengamatan. Stok antisipasi bukan instruksi untuk menyemprot.</li>
        <li>JWA adalah bahan pembasah pendamping, bukan pestisida mandiri.</li>
        <li>Waktu proses yang belum tersedia tidak akan ditebak. Tanggal persiapan baru muncul setelah lead time master dikonfigurasi.</li>
      </ul>
      <button type="button" disabled={busy !== null} onClick={load}>Muat ulang perhitungan dan stok</button>
    </div>
  </Shell>;
}
