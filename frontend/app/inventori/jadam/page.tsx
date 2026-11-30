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
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [f, setF] = useState({
    jenis: "JMS", resep_key: "", nama_batch: "", volume_liter: "20",
    tanggal_produksi: hariIni(), perkiraan_siap: "", tanggal_siap: "",
    batas_pakai: "", status_mutu: "belum_diperiksa", kondisi_simpan: "", catatan: ""
  });

  const muat = useCallback(async () => {
    try {
      const [b, p] = await Promise.all([api<any[]>("/inventori/jadam"), api<any>("/inventori/jadam/proyeksi")]);
      setBatch(b); setProyeksi(p); setErr("");
    } catch (e: any) { setErr(e.message); }
  }, []);
  useEffect(() => { muat(); }, [muat]);

  const upd = (k: string) => (e: React.ChangeEvent<any>) => setF((old) => ({ ...old, [k]: e.target.value }));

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
            <td>{x.tanggal_siap || x.perkiraan_siap || "Belum ditentukan"}</td><td>{x.status_stok}</td>
          </tr>)}</tbody>
        </table></div>}
      </div>
    </Shell>
  );
}
