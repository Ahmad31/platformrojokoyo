"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import Shell from "../../../../../components/Shell";
import { api } from "../../../../../lib/api";

const JENIS = ["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"];
const hariIni = () => new Date().toLocaleDateString("sv-SE");

export default function ManajemenJadam() {
  const { id } = useParams<{ id: string }>();
  const [batch, setBatch] = useState<any[]>([]);
  const [aplikasi, setAplikasi] = useState<any[]>([]);
  const [rencana, setRencana] = useState<any>(null);
  const [evaluasi, setEvaluasi] = useState<any>(null);
  const [ringkasanStok, setRingkasanStok] = useState<any>(null);
  const [rencanaProduksi, setRencanaProduksi] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [b, setB] = useState({ jenis: "JMS", nama_batch: "", volume_liter: "20", tanggal_produksi: hariIni(), perkiraan_siap: "", batas_pakai: "", kondisi_simpan: "", catatan: "" });
  const [a, setA] = useState({ batch_id: "", volume_batch_liter: "", jenis: "JMS", tanggal: hariIni(), volume_liter: "5", pengenceran: "", sasaran: "", dasar_aplikasi: "", cuaca: "", hasil_pengamatan: "", catatan: "" });

  const muat = useCallback(async () => {
    try {
      const [bs, aps, rp, ev, stok, orders] = await Promise.all([
        api<any[]>(`/proyek/${id}/jadam/batch`),
        api<any[]>(`/proyek/${id}/jadam/aplikasi`),
        api<any>(`/proyek/${id}/jadam/rencana`),
        api<any>(`/proyek/${id}/jadam/evaluasi`),
        api<any>(`/proyek/${id}/jadam/ringkasan-stok`),
        api<any[]>(`/inventori/jadam/rencana-produksi/daftar`)
      ]);
      setBatch(bs); setAplikasi(aps); setRencana(rp); setEvaluasi(ev); setRingkasanStok(stok); setRencanaProduksi(orders.filter((x: any) => x.status !== "selesai" && x.status !== "dibatalkan")); setErr("");
    } catch (e: any) { setErr(e.message); }
  }, [id]);

  useEffect(() => { muat(); }, [muat]);

  const simpanBatch = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      await api(`/proyek/${id}/jadam/batch`, { method: "POST", body: JSON.stringify({
        ...b, volume_liter: Number(b.volume_liter),
        tanggal_produksi: b.tanggal_produksi || null,
        perkiraan_siap: b.perkiraan_siap || null,
        batas_pakai: b.batas_pakai || null
      }) });
      setB({ ...b, nama_batch: "", catatan: "" }); await muat();
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  };

  const tandaiLayak = async (x: any) => {
    setBusy(true); setErr("");
    try {
      await api(`/proyek/${id}/jadam/batch/${x.id}`, { method: "PATCH", body: JSON.stringify({
        jenis: x.jenis, nama_batch: x.nama_batch, volume_liter: x.volume_liter,
        tanggal_produksi: x.tanggal_produksi, perkiraan_siap: x.perkiraan_siap,
        tanggal_siap: hariIni(), batas_pakai: x.batas_pakai,
        status_mutu: "layak", kondisi_simpan: x.kondisi_simpan, catatan: x.catatan
      }) });
      await muat();
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  };

  const simpanAplikasi = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      await api(`/proyek/${id}/jadam/aplikasi`, { method: "POST", body: JSON.stringify({
        ...a, batch_id: a.batch_id ? Number(a.batch_id) : null,
        volume_batch_liter: a.batch_id ? Number(a.volume_batch_liter) : null,
        volume_liter: Number(a.volume_liter)
      }) });
      setA({ ...a, volume_liter: "5", hasil_pengamatan: "", catatan: "" }); await muat();
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  };

  const siap = batch.filter((x) => x.status === "siap_digunakan");
  return (
    <Shell>
      <p><Link href={`/pertanian/${id}`}>← Kembali ke detail projek</Link></p>
      <h2>Manajemen input JADAM</h2>
      <p className="muted">Catat batch yang benar-benar telah diproduksi, pemeriksaan mutu, dan penggunaan input. Aplikasi tidak menetapkan umur simpan universal: isi tanggal siap dan batas pakai berdasarkan bahan, proses, kondisi simpan, serta pemeriksaan aktual.</p>
      {err && <p className="err">{err}</p>}

      {rencana && <div className="card">
        <h3>Rencana JADAM otomatis untuk proyek</h3>
        <p className="muted">{rencana.proyek.tanaman} · {rencana.proyek.luas_m2} m² · mulai {rencana.proyek.tanggal_mulai}</p>
        <p><b>Status kalibrasi:</b> {rencana.kalibrasi.status === "terkalibrasi" ? "Terkalibrasi untuk seluruh aplikasi" : rencana.kalibrasi.status === "terkalibrasi_per_fase" || rencana.kalibrasi.status === "terkalibrasi_per_input" ? "Terkalibrasi per input/fase" : "Belum terkalibrasi"}</p>
        <p className="muted">{rencana.kalibrasi.panduan}</p>
        <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input</th><th>Mode</th><th>Volume kerja</th><th>Konsentrat</th><th>Batch & bahan produksi</th><th>Waktu</th><th>Status resep</th></tr></thead>
          <tbody>{rencana.input.map((x: any) => <tr key={x.kode}>
            <td><b>{x.kode}</b><div className="muted">{x.nama}</div><div className="muted">{x.fungsi}</div></td>
            <td>{x.mode === "terjadwal" ? "Terjadwal" : x.mode === "pendamping_aplikasi" ? "Pendamping" : x.mode === "multi_fase" ? "Multi fase" : "Berdasarkan pengamatan"}</td>
            <td>{x.estimasi_total_larutan_liter == null ? "Belum terhitung" : `${x.estimasi_total_larutan_liter} L total`}</td>
            <td>{x.total_konsentrat_terjadwal_liter == null ? "Belum dapat dihitung" : `${x.total_konsentrat_terjadwal_liter} L total`}</td>
            <td>{x.jumlah_batch_penuh == null ? "Menunggu kalibrasi / resep" : `${x.jumlah_batch_penuh} batch · ${x.volume_produksi_batch_penuh_liter} L`}{x.bahan_batch_penuh?.map((b: any) => <div className="muted" key={b.bahan}>{b.bahan}: {b.jumlah} {b.satuan}</div>)}</td>
            <td>{x.tanggal_mulai_produksi ? `Produksi mulai: ${x.tanggal_mulai_produksi}` : "Tanggal produksi belum ditentukan"}<div className="muted">Penggunaan: {x.tanggal_penggunaan_pertama || "berdasarkan pengamatan"}</div></td>
            <td>{x.status_resep}<div className="muted">{x.sumber_referensi?.map((url: string) => <a key={url} href={url} target="_blank" rel="noreferrer">Sumber JADAM</a>)}</div></td>
          </tr>)}</tbody>
        </table></div>
        {rencana.input.map((x: any) => x.detail_fase?.length > 1 && <details key={x.kode} style={{ marginTop: 10 }}>
          <summary><b>{x.kode}</b> · rincian kebutuhan per fase</summary>
          <div style={{ overflowX: "auto" }}><table>
            <thead><tr><th>Fase</th><th>Jadwal</th><th>Volume/aplikasi</th><th>Total larutan</th><th>Total konsentrat</th></tr></thead>
            <tbody>{x.detail_fase.map((fase: any, i: number) => <tr key={i}>
              <td>{fase.fase}</td><td>{fase.mode} · hari {fase.hari_pertama}–{fase.hari_terakhir}<div className="muted">{fase.jumlah_aplikasi_terjadwal == null ? "Kondisional" : `${fase.jumlah_aplikasi_terjadwal} kali`}</div></td>
              <td>{fase.volume_larutan_per_aplikasi_liter == null ? "Belum dikalibrasi" : `${fase.volume_larutan_per_aplikasi_liter} L`}</td>
              <td>{fase.total_larutan_liter == null ? "—" : `${fase.total_larutan_liter} L`}</td>
              <td>{fase.total_konsentrat_liter == null ? "—" : `${fase.total_konsentrat_liter} L`}</td>
            </tr>)}</tbody>
          </table></div>
        </details>)}
        <p className="muted">{rencana.dasar_perhitungan}</p>
        {rencana.input.map((x: any) => x.jumlah_batch_penuh != null && <p className="muted" key={x.kode}><b>{x.kode}:</b> kebutuhan terhitung {x.total_konsentrat_terjadwal_liter} L; ekuivalen {x.jumlah_batch_penuh} batch penuh ({x.volume_produksi_batch_penuh_liter} L), potensi sisa {x.potensi_sisa_batch_liter} L. Bahan untuk batch penuh: {x.bahan_batch_penuh?.map((v: any) => `${v.bahan} ${v.jumlah} ${v.satuan}`).join(", ") || "belum ada resep tervalidasi"}.</p>)}
        <ul>{rencana.peringatan.map((x: string) => <li key={x}>{x}</li>)}</ul>
        <button type="button" disabled={busy} onClick={async () => {
          setBusy(true); setErr("");
          try { await api<any>(`/proyek/${id}/jadam/rencana/refresh`, { method: "POST" }); await muat(); }
          catch (e: any) { setErr(e.message); }
          finally { setBusy(false); }
        }}>Perbarui rencana dari Data Master</button>
      </div>}

      <div className="card">
        <h3>Rekomendasi produksi berdasarkan stok</h3>
        <p className="muted">Kebutuhan rencana dibandingkan dengan stok batch yang sudah dinyatakan layak dan masih dapat digunakan.</p>
        {!ringkasanStok || !ringkasanStok.per_input?.length ? <p className="muted">Ringkasan stok belum tersedia.</p> : <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input</th><th>Kebutuhan</th><th>Stok layak</th><th>Kekurangan</th><th>Produksi disarankan</th><th>Status</th></tr></thead>
          <tbody>{ringkasanStok.per_input.map((x: any) => <tr key={x.kode}>
            <td><b>{x.kode}</b><div className="muted">{x.nama}</div></td>
            <td>{x.kebutuhan_konsentrat_liter == null ? "Belum dapat dihitung" : `${x.kebutuhan_konsentrat_liter} L`}</td>
            <td>{x.stok_layak_tersedia_liter} L</td>
            <td>{x.kekurangan_liter == null ? "—" : `${x.kekurangan_liter} L`}</td>
            <td>{x.jumlah_batch_tambahan == null ? "Belum dapat dihitung" : `${x.jumlah_batch_tambahan} batch · ${x.volume_produksi_disarankan_liter ?? 0} L`}{x.bahan_produksi_disarankan?.map((b: any) => <div className="muted" key={b.bahan}>{b.bahan}: {b.jumlah} {b.satuan}</div>)}{x.volume_produksi_disarankan_liter > 0 && <button type="button" disabled={busy} onClick={async () => {
              setBusy(true); setErr("");
              try {
                const start = hariIni();
                const ready = x.tanggal_mulai_produksi_rencana || "";
                const payload = {
                  jenis: x.kode,
                  resep_key: ["JLF", "JHS"].includes(x.kode) ? "" : "referensi_jadam",
                  volume_rencana_liter: Number(x.volume_produksi_disarankan_liter),
                  jumlah_batch: Math.max(1, Number(x.jumlah_batch_tambahan || 1)),
                  tanggal_mulai_rencana: ready && ready >= start ? ready : start,
                  tanggal_target_siap: null,
                  alasan: "Dari rekomendasi produksi berdasarkan stok",
                  catatan: "Rencana persediaan saja. Belum merupakan batch aktual atau izin memulai produksi."
                };
                await api("/inventori/jadam/rencana-produksi/rencanakan", { method: "POST", body: JSON.stringify(payload) });
                await muat();
              } catch (e: any) { setErr(e.message); }
              finally { setBusy(false); }
            }}>Gunakan rekomendasi</button>}</td>
            <td>{x.status === "stok_mencukupi" ? "Stok mencukupi" : x.status === "perlu_produksi" ? "Perlu produksi" : x.status === "resep_batch_belum_tersedia" ? "Resep/batch belum tersedia" : "Belum dapat dihitung"}</td>
          </tr>)}</tbody>
        </table></div>}
      </div>

      <div className="card">
        <h3>Rencana produksi</h3>
        <p className="muted">Rencana dari rekomendasi stok. Menyimpan rencana tidak membuat batch aktual. Konfirmasi produksi hanya dilakukan setelah persyaratan operator dan keselamatan dipenuhi.</p>
        {!rencanaProduksi.length ? <p className="muted">Belum ada rencana produksi.</p> : <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input</th><th>Volume rencana</th><th>Jadwal</th><th>Status</th><th>Aksi</th></tr></thead>
          <tbody>{rencanaProduksi.map((x: any) => <tr key={x.id}>
            <td><b>{x.jenis}</b></td><td>{x.volume_rencana_liter} L</td>
            <td>{x.tanggal_mulai_rencana}{x.tanggal_target_siap ? <div className="muted">Target siap: {x.tanggal_target_siap}</div> : null}</td>
            <td>{x.status === "direncanakan" ? "Direncanakan — belum diproduksi" : x.status === "dikonfirmasi" ? "Diizinkan untuk mulai" : x.status === "dalam_proses" ? "Dalam proses" : x.status}</td>
            <td>{x.status === "direncanakan" ? <button type="button" disabled={busy} onClick={async () => {
              setBusy(true); setErr("");
              try { await api(`/inventori/jadam/rencana-produksi/${x.id}/konfirmasi`, { method: "POST" }); await muat(); }
              catch (e: any) { setErr(e.message); } finally { setBusy(false); }
            }}>Konfirmasi izin produksi</button> : x.status === "dikonfirmasi" ? <button type="button" disabled={busy} onClick={async () => {
              setBusy(true); setErr("");
              try { await api(`/inventori/jadam/rencana-produksi/${x.id}/mulai`, { method: "POST" }); await muat(); }
              catch (e: any) { setErr(e.message); } finally { setBusy(false); }
            }}>Mulai produksi</button> : "—"}</td>
          </tr>)}</tbody>
        </table></div>}
      </div>

      <div className="card">
        <h3>Produksi batch aktual</h3>
        <form
          id="jadam-produksi-form"
          onSubmit={simpanBatch}
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 260px), 1fr))",
            gap: 16,
            alignItems: "start",
          }}
        >
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-jenis">Jenis input</label>
            <select id="batch-jenis" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.jenis} onChange={(e) => setB({ ...b, jenis: e.target.value })}>{JENIS.map((x) => <option key={x}>{x}</option>)}</select>
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-nama">Nama / kode batch (opsional)</label>
            <input id="batch-nama" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.nama_batch} onChange={(e) => setB({ ...b, nama_batch: e.target.value })} placeholder="Contoh: JMS-bedeng-utara-01" />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-volume">Volume produksi (liter)</label>
            <input id="batch-volume" type="number" min="0.1" step="0.1" required style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.volume_liter} onChange={(e) => setB({ ...b, volume_liter: e.target.value })} />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-tanggal">Tanggal produksi</label>
            <input id="batch-tanggal" type="date" required style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.tanggal_produksi} onChange={(e) => setB({ ...b, tanggal_produksi: e.target.value })} />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-siap">Perkiraan siap (opsional, bukan otomatis dinyatakan layak)</label>
            <input id="batch-siap" type="date" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.perkiraan_siap} onChange={(e) => setB({ ...b, perkiraan_siap: e.target.value })} />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-batas-pakai">Batas pakai hasil penilaian Anda (opsional)</label>
            <input id="batch-batas-pakai" type="date" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.batas_pakai} onChange={(e) => setB({ ...b, batas_pakai: e.target.value })} />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="batch-kondisi">Kondisi penyimpanan</label>
            <input id="batch-kondisi" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={b.kondisi_simpan} onChange={(e) => setB({ ...b, kondisi_simpan: e.target.value })} placeholder="Contoh: wadah tertutup, teduh" />
          </div>
          <div style={{ minWidth: 0, gridColumn: "1 / -1" }}>
            <label htmlFor="batch-catatan">Catatan bahan / proses</label>
            <textarea id="batch-catatan" rows={4} style={{ display: "block", width: "100%", minHeight: 110, boxSizing: "border-box", resize: "vertical" }} value={b.catatan} onChange={(e) => setB({ ...b, catatan: e.target.value })} placeholder="Catat bahan baku, kondisi proses, perubahan, atau hasil pengamatan..." />
          </div>
          <div style={{ gridColumn: "1 / -1", display: "flex", justifyContent: "flex-start", alignItems: "center" }}>
            <button type="submit" disabled={busy} style={{ minWidth: 160, minHeight: 42, padding: "10px 20px", whiteSpace: "nowrap" }}>Simpan batch</button>
          </div>
        </form>
      </div>

      <div className="card">
        <h3>2. Stok dan pemeriksaan batch</h3>
        {batch.length === 0 ? <p className="muted">Belum ada batch yang dicatat.</p> : <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Batch</th><th>Produksi / volume</th><th>Stok tersedia</th><th>Status</th><th>Tanggal siap / batas pakai</th><th>Aksi</th></tr></thead>
          <tbody>{batch.map((x) => <tr key={x.id}>
            <td><b>{x.jenis}</b><div className="muted">{x.nama_batch || `Batch #${x.id}`}</div></td>
            <td>{x.tanggal_produksi}<div className="muted">{x.volume_liter} L diproduksi</div></td>
            <td><b>{x.volume_tersedia_liter ?? x.volume_liter} L</b><div className="muted">tersedia</div></td>
            <td>{x.status === "siap_digunakan" ? "Siap digunakan" : x.status === "tidak_layak" ? "Tidak layak" : x.status === "melewati_batas_pakai" ? "Lewat batas pakai" : "Menunggu pemeriksaan"}</td>
            <td>{x.tanggal_siap || "—"}<div className="muted">Batas: {x.batas_pakai || "belum ditentukan"}</div></td>
            <td>{x.status === "menunggu_pemeriksaan" && <button type="button" disabled={busy} onClick={() => tandaiLayak(x)}>Periksa & tandai layak</button>}</td>
          </tr>)}</tbody>
        </table></div>}
        <p className="muted">Tombol pemeriksaan di atas mencatat batch layak pada tanggal hari ini. Gunakan hanya setelah pemeriksaan mutu nyata; jangan hanya berdasarkan umur fermentasi.</p>
      </div>

      <div className="card">
        <h3>3. Catat aplikasi ke lahan</h3>
        <form
          onSubmit={simpanAplikasi}
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(min(100%, 260px), 1fr))",
            gap: 16,
            alignItems: "start",
          }}
        >
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-jenis">Jenis input</label>
            <select id="aplikasi-jenis" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.jenis} onChange={(e) => setA({ ...a, jenis: e.target.value, batch_id: "" })}>{JENIS.map((x) => <option key={x}>{x}</option>)}</select>
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-batch">Batch sumber (opsional)</label>
            <select id="aplikasi-batch" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.batch_id} onChange={(e) => {
              const x = siap.find((v) => String(v.id) === e.target.value);
              setA({ ...a, batch_id: e.target.value, volume_batch_liter: "", jenis: x?.jenis || a.jenis });
            }}>
              <option value="">Tidak memilih batch</option>
              {siap.map((x) => <option key={x.id} value={x.id}>{x.jenis} · {x.nama_batch || `#${x.id}`} · tersedia {x.volume_tersedia_liter} L</option>)}
            </select>
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-tanggal">Tanggal aplikasi</label>
            <input id="aplikasi-tanggal" type="date" required style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.tanggal} onChange={(e) => setA({ ...a, tanggal: e.target.value })} />
          </div>
          {a.batch_id && <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-volume-batch">Volume konsentrat yang diambil dari batch (liter)</label>
            <input id="aplikasi-volume-batch" type="number" min="0.001" step="0.001" required style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.volume_batch_liter} onChange={(e) => setA({ ...a, volume_batch_liter: e.target.value })} />
            <p className="muted">Mengurangi stok batch. Isikan volume konsentrat yang benar-benar diambil, bukan volume larutan setelah diencerkan.</p>
          </div>}
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-volume">Volume larutan kerja yang diaplikasikan (liter)</label>
            <input id="aplikasi-volume" type="number" min="0.1" step="0.1" required style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.volume_liter} onChange={(e) => setA({ ...a, volume_liter: e.target.value })} />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-pengenceran">Pengenceran / dosis</label>
            <input id="aplikasi-pengenceran" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.pengenceran} onChange={(e) => setA({ ...a, pengenceran: e.target.value })} placeholder="Catat sesuai panduan input dan uji lokal" />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-sasaran">Sasaran aplikasi</label>
            <input id="aplikasi-sasaran" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.sasaran} onChange={(e) => setA({ ...a, sasaran: e.target.value })} placeholder="Tanah, daun, hama yang teramati, dll." />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-dasar">Dasar keputusan aplikasi</label>
            <input id="aplikasi-dasar" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.dasar_aplikasi} onChange={(e) => setA({ ...a, dasar_aplikasi: e.target.value })} placeholder="Contoh: hasil pengamatan menunjukkan gejala ..." />
          </div>
          <div style={{ minWidth: 0 }}>
            <label htmlFor="aplikasi-cuaca">Cuaca saat aplikasi</label>
            <input id="aplikasi-cuaca" style={{ display: "block", width: "100%", minHeight: 42, boxSizing: "border-box" }} value={a.cuaca} onChange={(e) => setA({ ...a, cuaca: e.target.value })} />
          </div>
          <div style={{ minWidth: 0, gridColumn: "1 / -1" }}>
            <label htmlFor="aplikasi-hasil">Hasil pengamatan setelah aplikasi</label>
            <textarea id="aplikasi-hasil" rows={4} style={{ display: "block", width: "100%", minHeight: 110, boxSizing: "border-box", resize: "vertical" }} value={a.hasil_pengamatan} onChange={(e) => setA({ ...a, hasil_pengamatan: e.target.value })} placeholder="Contoh: perubahan kondisi tanaman, respons sasaran, atau gejala yang masih terlihat..." />
          </div>
          <div style={{ minWidth: 0, gridColumn: "1 / -1" }}>
            <label htmlFor="aplikasi-catatan">Catatan tambahan</label>
            <textarea id="aplikasi-catatan" rows={4} style={{ display: "block", width: "100%", minHeight: 110, boxSizing: "border-box", resize: "vertical" }} value={a.catatan} onChange={(e) => setA({ ...a, catatan: e.target.value })} placeholder="Informasi tambahan yang perlu disimpan..." />
          </div>
          <div style={{ gridColumn: "1 / -1", display: "flex", justifyContent: "flex-start", alignItems: "center" }}>
            <button type="submit" disabled={busy} style={{ minWidth: 190, minHeight: 42, padding: "10px 20px", whiteSpace: "nowrap" }}>Simpan catatan aplikasi</button>
          </div>
        </form>
      </div>

      <div className="card">
        <h3>4. Evaluasi penggunaan JADAM</h3>
        {!evaluasi || evaluasi.per_input.length === 0 ? <p className="muted">Belum ada data aplikasi untuk dievaluasi.</p> : <>
          <p className="muted">{evaluasi.catatan}</p>
          <div style={{ overflowX: "auto" }}><table>
            <thead><tr><th>Input</th><th>Aplikasi</th><th>Rencana larutan</th><th>Realisasi larutan</th><th>Selisih</th><th>Realisasi konsentrat</th><th>Aplikasi terakhir</th></tr></thead>
            <tbody>{evaluasi.per_input.map((x: any) => <tr key={x.jenis}>
              <td><b>{x.jenis}</b></td><td>{x.jumlah_aplikasi}</td>
              <td>{x.rencana_larutan_kerja_liter == null ? "—" : `${x.rencana_larutan_kerja_liter} L`}</td>
              <td>{x.total_larutan_kerja_liter} L<div className="muted">{x.persentase_realisasi_larutan == null ? "Persentase belum tersedia" : `${x.persentase_realisasi_larutan}% dari rencana`}</div></td>
              <td>{x.selisih_larutan_kerja_liter == null ? "—" : `${x.selisih_larutan_kerja_liter} L`}</td>
              <td>{x.total_konsentrat_keluar_liter} L<div className="muted">Rencana: {x.rencana_konsentrat_liter == null ? "—" : `${x.rencana_konsentrat_liter} L`}</div></td>
              <td>{x.tanggal_aplikasi_terakhir || "—"}</td>
            </tr>)}</tbody>
          </table></div>
          {evaluasi.per_input.map((x: any) => x.pengamatan.length > 0 && <div key={x.jenis}>
            <h4>Pengamatan {x.jenis}</h4>
            <ul>{x.pengamatan.map((v: any, i: number) => <li key={i}>{v.tanggal}: {v.hasil}{v.sasaran ? ` · Sasaran: ${v.sasaran}` : ""}</li>)}</ul>
          </div>)}
        </>}
      </div>

      <div className="card">
        <h3>5. Riwayat aplikasi</h3>
        {aplikasi.length === 0 ? <p className="muted">Belum ada aplikasi tercatat.</p> : <table><thead><tr><th>Tanggal</th><th>Input / batch</th><th>Konsentrat keluar</th><th>Larutan kerja</th><th>Dasar / hasil pengamatan</th></tr></thead>
          <tbody>{aplikasi.map((x) => <tr key={x.id}><td>{x.tanggal}</td><td>{x.jenis}<div className="muted">{x.nama_batch || (x.batch_id ? `Batch #${x.batch_id}` : "Tanpa batch tercatat")}</div></td><td>{x.volume_batch_liter == null ? "—" : `${x.volume_batch_liter} L`}</td><td>{x.volume_liter} L<div className="muted">{x.pengenceran}</div></td><td>{x.dasar_aplikasi || "—"}<div className="muted">{x.hasil_pengamatan}</div></td></tr>)}</tbody>
        </table>}
      </div>
    </Shell>
  );
}
