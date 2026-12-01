"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Shell from "../../../components/Shell";
import { api } from "../../../lib/api";

const JENIS = ["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"];
const hariIni = () => new Date().toLocaleDateString("sv-SE");

export default function InventoriJadam() {
  const [batch, setBatch] = useState<any[]>([]);
  const [proyeksi, setProyeksi] = useState<any>(null);
  const [kebijakan, setKebijakan] = useState<any[]>([]);
  const [rencanaProduksi, setRencanaProduksi] = useState<any>(null);
  const [orderProduksi, setOrderProduksi] = useState<any[]>([]);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [f, setF] = useState({
    jenis: "JMS", resep_key: "", nama_batch: "", volume_liter: "20",
    tanggal_produksi: hariIni(), perkiraan_siap: "", tanggal_siap: "",
    batas_pakai: "", status_mutu: "belum_diperiksa", kondisi_simpan: "", catatan: ""
  });
  const [p, setP] = useState({
    jenis: "JMS", resep_key: "", target_stock_liter: "0", safety_stock_liter: "0",
    batch_size_liter: "", lead_time_hari: "", buffer_hari: "1", horizon_hari: "30", aktif: true,
    operator_terlatih: false, sop_kimia_terverifikasi: false, sds_tersedia: false, catatan: ""
  });

  const muat = useCallback(async () => {
    try {
      const [b, pr, policies, recs, orders] = await Promise.all([
        api<any[]>("/inventori/jadam"),
        api<any>("/inventori/jadam/proyeksi"),
        api<any[]>("/inventori/jadam/kebijakan"),
        api<any>("/inventori/jadam/rencana-produksi"),
        api<any[]>("/inventori/jadam/rencana-produksi/daftar")
      ]);
      setBatch(b); setProyeksi(pr); setKebijakan(policies);
      setRencanaProduksi(recs); setOrderProduksi(orders); setErr("");
    } catch (e: any) { setErr(e.message); }
  }, []);
  useEffect(() => { muat(); }, [muat]);

  const upd = (k: string) => (e: React.ChangeEvent<any>) => setF((old) => ({ ...old, [k]: e.target.value }));

  async function simpanKebijakan(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      await api("/inventori/jadam/kebijakan", { method: "POST", body: JSON.stringify({
        ...p, target_stock_liter: Number(p.target_stock_liter),
        safety_stock_liter: Number(p.safety_stock_liter),
        batch_size_liter: p.batch_size_liter === "" ? null : Number(p.batch_size_liter),
        lead_time_hari: p.lead_time_hari === "" ? null : Number(p.lead_time_hari),
        buffer_hari: Number(p.buffer_hari), horizon_hari: Number(p.horizon_hari)
      }) });
      await muat();
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  }

  async function konfirmasiProduksi(x: any) {
    const volume = Number(x.volume_produksi_disarankan_liter || 0);
    const start = x.tanggal_mulai_produksi || hariIni();
    if (!volume || !x.jumlah_batch_disarankan) {
      setErr("Rekomendasi belum memiliki ukuran batch dan volume yang dapat dikonfirmasi.");
      return;
    }
    setBusy(true); setErr("");
    try {
      await api("/inventori/jadam/rencana-produksi/konfirmasi", { method: "POST", body: JSON.stringify({
        jenis: x.jenis, resep_key: x.resep_key, volume_rencana_liter: volume,
        jumlah_batch: x.jumlah_batch_disarankan,
        tanggal_mulai_rencana: start, tanggal_target_siap: x.tanggal_target_siap,
        alasan: x.dasar, catatan: "Dikonfirmasi dari rekomendasi Production Rule Engine."
      }) });
      await muat();
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setErr("");
    try {
      await api("/inventori/jadam/batch", { method: "POST", body: JSON.stringify({
        ...f, volume_liter: Number(f.volume_liter),
        perkiraan_siap: f.perkiraan_siap || null,
        tanggal_siap: f.tanggal_siap || null,
        batas_pakai: f.batas_pakai || null
      }) });
      setF((old) => ({ ...old, nama_batch: "", catatan: "" }));
      await muat();
    } catch (e: any) { setErr(e.message); }
    finally { setBusy(false); }
  }

  return (
    <Shell>
      <p><Link href="/pertanian">← Projek pertanian</Link></p>
      <h2>Centralized JADAM Inventory</h2>
      <p className="muted">Satu lokasi produksi/gudang bersama untuk seluruh proyek pada akun ini. Batch yang belum diperiksa atau belum memiliki tanggal siap tidak dihitung sebagai stok siap pakai.</p>
      {err && <p className="err">{err}</p>}

      {proyeksi && <div className="card">
        <h3>Proyeksi kebutuhan seluruh proyek</h3>
        <p>{proyeksi.jumlah_proyek} proyek · Lokasi: {proyeksi.lokasi}</p>
        <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input</th><th>Kebutuhan terjadwal</th><th>Stok awal siap</th><th>Defisit proyeksi</th><th>Status</th></tr></thead>
          <tbody>{(proyeksi.per_input || []).map((x: any) => <tr key={x.kode}>
            <td><b>{x.kode}</b></td>
            <td>{x.kebutuhan_terjadwal_liter == null ? "Belum dapat dihitung" : `${x.kebutuhan_terjadwal_liter} L`}</td>
            <td>{x.stok_awal_siap_liter} L</td>
            <td>{x.kekurangan_kumulatif_liter == null ? "—" : `${x.kekurangan_kumulatif_liter} L`}</td>
            <td>{x.status}{x.tanggal_kebutuhan_kritis ? <div className="muted">Kritis: {x.tanggal_kebutuhan_kritis}</div> : null}</td>
          </tr>)}</tbody>
        </table></div>
        <h4>Timeline kebutuhan dan waktu mulai produksi</h4>
        {(proyeksi.timeline || []).length === 0 ? <p className="muted">Belum ada kebutuhan terjadwal yang dapat dihitung. Input berdasarkan pengamatan atau belum terkalibrasi tidak dipaksakan menjadi jadwal.</p> : <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Tanggal kebutuhan</th><th>Input</th><th>Kebutuhan</th><th>Stok proyeksi sebelum</th><th>Defisit</th><th>Mulai produksi paling lambat</th></tr></thead>
          <tbody>{proyeksi.timeline.map((x: any, i: number) => <tr key={i}>
            <td>{x.tanggal_kebutuhan}</td><td>{x.kode}</td><td>{x.kebutuhan_liter} L</td>
            <td>{x.stok_proyeksi_sebelum_liter} L</td><td>{x.kekurangan_liter} L</td>
            <td>{x.mulai_produksi_paling_lambat || "Lead time belum dikonfigurasi"}</td>
          </tr>)}</tbody>
        </table></div>}
        <p className="muted">{proyeksi.catatan}</p>
        <h4>Proyek dalam perhitungan</h4>
        <ul>{(proyeksi.proyek || []).map((p: any) => <li key={p.proyek_id}>{p.nama} · {p.tanaman} · mulai {p.tanggal_mulai} · {p.jadwal_dikonfirmasi ? "dikonfirmasi" : "belum dikonfirmasi"}</li>)}</ul>
      </div>}

      <div className="card">
        <h3>Kebijakan produksi per input / resep</h3>
        <p className="muted">Atur target stok, cadangan, ukuran batch, lead time dan buffer. Angka ini adalah kebijakan operasional milik petani, bukan dosis atau aturan universal JADAM. Untuk JLF dan JHS, resep/varian wajib dipisahkan.</p>
        <form onSubmit={simpanKebijakan}>
          <label>Jenis input</label><select value={p.jenis} onChange={(e) => setP((v) => ({ ...v, jenis: e.target.value, resep_key: "" }))}>{JENIS.map((x) => <option key={x}>{x}</option>)}</select>
          <label>Kunci resep / varian</label><input value={p.resep_key} onChange={(e) => setP((v) => ({ ...v, resep_key: e.target.value }))} placeholder="Wajib untuk JLF/JHS" />
          <label>Target stok minimum (liter)</label><input type="number" min="0" step="any" value={p.target_stock_liter} onChange={(e) => setP((v) => ({ ...v, target_stock_liter: e.target.value }))} />
          <label>Stok cadangan / safety stock (liter)</label><input type="number" min="0" step="any" value={p.safety_stock_liter} onChange={(e) => setP((v) => ({ ...v, safety_stock_liter: e.target.value }))} />
          <label>Ukuran satu batch produksi (liter)</label><input type="number" min="0.001" step="any" value={p.batch_size_liter} onChange={(e) => setP((v) => ({ ...v, batch_size_liter: e.target.value }))} placeholder="Kosong jika belum ditetapkan" />
          <label>Lead time produksi (hari)</label><input type="number" min="0" step="1" value={p.lead_time_hari} onChange={(e) => setP((v) => ({ ...v, lead_time_hari: e.target.value }))} placeholder="Gunakan data tervalidasi / SOP" />
          <label>Buffer waktu (hari)</label><input type="number" min="0" step="1" value={p.buffer_hari} onChange={(e) => setP((v) => ({ ...v, buffer_hari: e.target.value }))} />
          <label>Jendela forecast kebutuhan (hari)</label><input type="number" min="1" max="365" step="1" value={p.horizon_hari} onChange={(e) => setP((v) => ({ ...v, horizon_hari: e.target.value }))} />
          <p className="muted">Sistem merencanakan kebutuhan pada jendela ini mulai dari kebutuhan terjadwal terdekat, agar tidak memproduksi seluruh kebutuhan satu musim terlalu dini.</p>
          {(p.jenis === "JS" || p.jenis === "JWA") && <fieldset>
            <legend>Prasyarat keselamatan kimia (wajib untuk JS/JWA)</legend>
            <label><input type="checkbox" checked={p.operator_terlatih} onChange={(e) => setP((v) => ({ ...v, operator_terlatih: e.target.checked }))} /> Operator sudah terlatih</label>
            <label><input type="checkbox" checked={p.sop_kimia_terverifikasi} onChange={(e) => setP((v) => ({ ...v, sop_kimia_terverifikasi: e.target.checked }))} /> SOP keselamatan kimia sudah diverifikasi</label>
            <label><input type="checkbox" checked={p.sds_tersedia} onChange={(e) => setP((v) => ({ ...v, sds_tersedia: e.target.checked }))} /> SDS bahan tersedia dan dipahami operator</label>
            <p className="muted">Sistem akan menolak konfirmasi rencana produksi JS/JWA jika ketiga prasyarat ini belum dicentang.</p>
          </fieldset>}
          <label>Catatan kebijakan</label><textarea value={p.catatan} onChange={(e) => setP((v) => ({ ...v, catatan: e.target.value }))} />
          <button disabled={busy}>{busy ? "Menyimpan…" : "Simpan kebijakan produksi"}</button>
        </form>
        <h4>Kebijakan aktif</h4>
        {kebijakan.length === 0 ? <p className="muted">Belum ada kebijakan produksi. Buat kebijakan agar sistem dapat menyarankan jadwal produksi.</p> : <table><thead><tr><th>Input/resep</th><th>Target + cadangan</th><th>Ukuran batch</th><th>Lead time</th></tr></thead><tbody>
          {kebijakan.map((x) => <tr key={x.id}><td>{x.jenis}<div className="muted">{x.resep_key || "Umum"}</div></td><td>{x.target_stock_liter} + {x.safety_stock_liter} L</td><td>{x.batch_size_liter ?? "Belum diatur"} L</td><td>{x.lead_time_hari ?? "Profil master / belum tersedia"} hari<div className="muted">Horizon {x.horizon_hari ?? 30} hari</div><div className="muted">{x.jenis === "JS" || x.jenis === "JWA" ? (x.operator_terlatih && x.sop_kimia_terverifikasi && x.sds_tersedia ? "Prasyarat kimia lengkap" : "Prasyarat kimia belum lengkap") : ""}</div></td></tr>)}
        </tbody></table>}
      </div>

      <div className="card">
        <h3>JADAM Production Rule Engine</h3>
        <p className="muted">Sistem membandingkan forecast terukur, target stok, cadangan, stok layak dan pasokan batch mendatang. Rekomendasi tidak otomatis menjalankan produksi.</p>
        {!rencanaProduksi || !rencanaProduksi.rekomendasi?.length ? <p className="muted">Belum ada rekomendasi. Tambahkan kebijakan produksi terlebih dahulu.</p> : <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Input/resep</th><th>Stok siap + mendatang</th><th>Target kebutuhan + cadangan</th><th>Produksi disarankan</th><th>Mulai</th><th>Status/aksi</th></tr></thead>
          <tbody>{rencanaProduksi.rekomendasi.map((x: any, i: number) => <tr key={i}>
            <td><b>{x.jenis}</b><div className="muted">{x.resep_key || "Umum"}</div></td>
            <td>{x.stok_siap_liter} + {x.pasokan_mendatang_liter} L</td>
            <td>{x.target_plus_cadangan_liter} L<div className="muted">Forecast {x.horizon_forecast_hari ?? 30} hari: {x.kebutuhan_terukur_siklus_liter} L</div></td>
            <td>{x.jumlah_batch_disarankan == null ? "Ukuran batch belum diatur" : `${x.jumlah_batch_disarankan} batch · ${x.volume_produksi_disarankan_liter} L`}</td>
            <td>{x.tanggal_mulai_produksi || "Lead time belum diatur"}<div className="muted">Target siap: {x.tanggal_target_siap || "Belum ditentukan"}</div></td>
            <td>{x.status}{x.status === "siap_dikonfirmasi" && <div><button type="button" disabled={busy} onClick={() => konfirmasiProduksi(x)}>Konfirmasi rencana produksi</button></div>}</td>
          </tr>)}</tbody>
        </table></div>}
        <p className="muted">{rencanaProduksi?.catatan}</p>
        <h4>Rencana produksi yang telah dikonfirmasi</h4>
        {orderProduksi.length === 0 ? <p className="muted">Belum ada rencana produksi yang dikonfirmasi.</p> : <table><thead><tr><th>Input/resep</th><th>Volume</th><th>Mulai</th><th>Target siap</th><th>Status</th></tr></thead><tbody>
          {orderProduksi.map((x) => <tr key={x.id}><td>{x.jenis}<div className="muted">{x.resep_key || "Umum"}</div></td><td>{x.volume_rencana_liter} L · {x.jumlah_batch} batch</td><td>{x.tanggal_mulai_rencana}</td><td>{x.tanggal_target_siap || "Belum ditentukan"}</td><td>{x.status}{x.status === "dikonfirmasi" && <div><button type="button" disabled={busy} onClick={async () => { setBusy(true); setErr(""); try { await api(`/inventori/jadam/rencana-produksi/${x.id}/mulai`, { method: "POST" }); await muat(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); } }}>Mulai produksi & buat batch</button></div>}{x.batch_id ? <div className="muted">Batch #{x.batch_id}</div> : null}</td></tr>)}
        </tbody></table>}
      </div>

      <div className="card">
        <h3>Catat batch produksi di gudang pusat</h3>
        <form onSubmit={simpan}>
          <label>Jenis input</label><select value={f.jenis} onChange={upd("jenis")}>{JENIS.map((x) => <option key={x}>{x}</option>)}</select>
          <label>Kunci resep / varian (opsional, wajib dibedakan untuk JLF/JHS yang berbeda)</label><input value={f.resep_key} onChange={upd("resep_key")} placeholder="Contoh: JLF-gulma-01" />
          <label>Nama batch</label><input value={f.nama_batch} onChange={upd("nama_batch")} required />
          <label>Volume batch (liter)</label><input type="number" min="0.001" step="any" value={f.volume_liter} onChange={upd("volume_liter")} required />
          <label>Tanggal produksi</label><input type="date" value={f.tanggal_produksi} onChange={upd("tanggal_produksi")} required />
          <label>Perkiraan siap (opsional)</label><input type="date" value={f.perkiraan_siap} onChange={upd("perkiraan_siap")} />
          <label>Tanggal siap aktual (isi setelah pemeriksaan)</label><input type="date" value={f.tanggal_siap} onChange={upd("tanggal_siap")} />
          <label>Batas pakai (hanya jika sudah ditetapkan melalui SOP/uji stabilitas)</label><input type="date" value={f.batas_pakai} onChange={upd("batas_pakai")} />
          <label>Status mutu</label><select value={f.status_mutu} onChange={upd("status_mutu")}><option value="belum_diperiksa">Belum diperiksa</option><option value="layak">Layak (setelah pemeriksaan)</option><option value="tidak_layak">Tidak layak</option></select>
          <label>Kondisi penyimpanan</label><input value={f.kondisi_simpan} onChange={upd("kondisi_simpan")} />
          <label>Catatan batch</label><textarea value={f.catatan} onChange={upd("catatan")} />
          <button disabled={busy}>{busy ? "Menyimpan…" : "Simpan batch gudang pusat"}</button>
        </form>
      </div>

      <div className="card">
        <h3>Daftar batch gudang pusat</h3>
        {batch.length === 0 ? <p className="muted">Belum ada batch.</p> : <div style={{ overflowX: "auto" }}><table>
          <thead><tr><th>Batch</th><th>Input / resep</th><th>Volume</th><th>Produksi</th><th>Siap</th><th>Status</th></tr></thead>
          <tbody>{batch.map((x: any) => <tr key={x.id}>
            <td>{x.nama_batch}</td><td>{x.jenis}<div className="muted">{x.resep_key || "Varian belum diisi"}</div></td>
            <td>{x.volume_liter} L</td><td>{x.tanggal_produksi}</td>
            <td>{x.tanggal_siap || x.perkiraan_siap || "Belum ditentukan"}</td><td>{x.status_stok}
              {x.status_mutu === "belum_diperiksa" && <div><button type="button" disabled={busy} onClick={async () => {
                if (!window.confirm("Pastikan pemeriksaan mutu, kesiapan proses, kondisi penyimpanan dan catatan batch sudah dilakukan. Tandai batch ini layak digunakan?")) return;
                setBusy(true); setErr("");
                try {
                  await api(`/inventori/jadam/batch/${x.id}`, { method: "PATCH", body: JSON.stringify({
                    status_mutu: "layak", tanggal_siap: hariIni(),
                    batas_pakai: x.batas_pakai, kondisi_simpan: x.kondisi_simpan,
                    catatan: x.catatan
                  }) });
                  await muat();
                } catch (e: any) { setErr(e.message); }
                finally { setBusy(false); }
              }}>Tandai layak setelah QC</button></div>}
            </td>
          </tr>)}</tbody>
        </table></div>}
      </div>
    </Shell>
  );
}
