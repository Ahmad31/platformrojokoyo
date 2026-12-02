"use client";
import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import Shell from "../../../../components/Shell";
import { api, rp } from "../../../../lib/api";

const KAT = ["benih", "input_jadam", "tenaga_kerja", "air", "alat", "lahan", "pascapanen", "lainnya"];
const hariIni = () => new Date().toLocaleDateString("sv-SE"); // YYYY-MM-DD, zona waktu lokal

export default function Pelaksanaan() {
  const { id } = useParams<{ id: string }>();
  const [r, setR] = useState<any>(null);
  const [jurnal, setJurnal] = useState<any[]>([]);
  const [biaya, setBiaya] = useState<any[]>([]);
  const [anggaran, setAnggaran] = useState<any[]>([]);
  const [ag, setAg] = useState({ kategori: "input_jadam", fase: "", kode_input: "", nama: "", jumlah: "", satuan: "", harga_satuan: "", catatan: "" });
  const [panenList, setPanenList] = useState<any[]>([]);
  const [pn, setPn] = useState({ tanggal: hariIni(), jenis: "utama", jumlah_kg: "", terjual_kg: "", harga_per_kg: "", catatan: "" });
  const [err, setErr] = useState("");
  const [semua, setSemua] = useState(false);
  const [j, setJ] = useState({ tanggal: hariIni(), catatan: "" });
  const [b, setB] = useState({ tanggal: hariIni(), kategori: "input_jadam", anggaran_id: "", keterangan: "", jumlah: "" });

  const muat = useCallback(async () => {
    try {
      setR(await api(`/proyek/${id}/ringkasan`)); // berurutan: ringkasan membuat checklist saat pertama kali
      const [jr, bi, pa, ag] = await Promise.all([api(`/proyek/${id}/jurnal`), api(`/proyek/${id}/biaya`), api(`/proyek/${id}/panen`), api(`/proyek/${id}/anggaran`)]);
      setJurnal(jr); setBiaya(bi); setPanenList(pa); setAnggaran(ag);
    } catch (e: any) { setErr(e.message); }
  }, [id]);
  useEffect(() => { muat(); }, [muat]);

  const aksi = async (fn: () => Promise<any>) => {
    setErr("");
    try { await fn(); await muat(); } catch (e: any) { setErr(e.message); }
  };
  const centang = (t: any) => aksi(() => api(`/tugas/${t.id}`, { method: "PATCH", body: JSON.stringify({ selesai: !t.selesai }) }));
  const hapus = (jenis: string, itemId: number) => aksi(() => api(`/${jenis}/${itemId}`, { method: "DELETE" }));
  const tambahJurnal = (e: React.FormEvent) => {
    e.preventDefault();
    aksi(async () => { await api(`/proyek/${id}/jurnal`, { method: "POST", body: JSON.stringify(j) }); setJ({ ...j, catatan: "" }); });
  };
  const tambahBiaya = (e: React.FormEvent) => {
    e.preventDefault();
    aksi(async () => {
      await api(`/proyek/${id}/biaya`, { method: "POST", body: JSON.stringify({ ...b, anggaran_id: b.anggaran_id ? Number(b.anggaran_id) : null, jumlah: Number(b.jumlah) }) });
      setB({ ...b, anggaran_id: "", keterangan: "", jumlah: "" });
    });
  };

  const tambahAnggaran = (e: React.FormEvent) => {
    e.preventDefault();
    aksi(async () => {
      await api(`/proyek/${id}/anggaran`, { method: "POST", body: JSON.stringify({
        ...ag, jumlah: Number(ag.jumlah), harga_satuan: Number(ag.harga_satuan),
        kode_input: ag.kode_input || null,
      }) });
      setAg({ ...ag, fase: "", kode_input: "", nama: "", jumlah: "", satuan: "", harga_satuan: "", catatan: "" });
    });
  };

  const tambahPanen = (e: React.FormEvent) => {
    e.preventDefault();
    aksi(async () => {
      await api(`/proyek/${id}/panen`, { method: "POST", body: JSON.stringify({
        ...pn, jumlah_kg: Number(pn.jumlah_kg), terjual_kg: Number(pn.terjual_kg), harga_per_kg: Number(pn.harga_per_kg) }) });
      setPn({ ...pn, jumlah_kg: "", terjual_kg: "", catatan: "" });
    });
  };

  const h = hariIni();
  const batas = new Date(Date.now() + 14 * 864e5).toLocaleDateString("sv-SE");
  const panen = (t: any) => /panen/i.test(t.fase);
  const tampil = (r?.tugas ?? []).filter((t: any) => semua || t.tanggal <= batas || panen(t));
  return (
    <Shell>
      <Link href={`/pertanian/${id}`}>← Hasil analisis</Link> · <Link href={`/pertanian/${id}/laporan`}><b>Laporan laba-rugi →</b></Link>
      <h2>Pelaksanaan projek</h2>
      <p><button className="link" style={{ color: "#2f6b3a" }} onClick={() =>
        confirm("Buat ulang semua tugas dari data master terbaru? Centang yang sudah ada akan hilang.") &&
        aksi(() => api(`/proyek/${id}/jadwal/reset`, { method: "POST" }))}>↻ Buat ulang jadwal dari data master</button></p>
      {err && <p className="err">{err}</p>}
      {!r ? <p className="muted">Memuat…</p> : (
        <>
          <div className="card">
            <h3>Ringkasan</h3>
            <div style={{ background: "#e4e8dc", borderRadius: 6, height: 12 }}>
              <div style={{ width: `${r.progress.persen}%`, background: "#2f6b3a", height: 12, borderRadius: 6 }} />
            </div>
            <p>{r.progress.selesai} dari {r.progress.total} tugas selesai ({r.progress.persen}%)</p>
            {r.perlu_penjadwalan_ulang > 0 && <p className="muted">↻ {r.perlu_penjadwalan_ulang} tugas perlu penjadwalan ulang karena tanggal rekomendasinya sebelum mulai persiapan projek.</p>}
            {r.terlambat > 0 && <p className="err">⚠ {r.terlambat} tugas terlambat</p>}
            {r.hari_ini > 0 && <p><b>📌 {r.hari_ini} tugas dijadwalkan hari ini</b></p>}
            <table><tbody>
              <tr><td>Biaya estimasi</td><td className="num">{r.biaya.estimasi == null ? "-" : rp(r.biaya.estimasi)}</td></tr>
              <tr><td>Biaya aktual</td><td className="num">{rp(r.biaya.aktual)}</td></tr>
              <tr><td><b>Sisa anggaran</b></td>
                <td className="num" style={{ color: (r.biaya.selisih ?? 0) < 0 ? "#b00020" : "inherit" }}>
                  <b>{r.biaya.selisih == null ? "-" : rp(r.biaya.selisih)}</b></td></tr>
            </tbody></table>
          </div>

          <div className="card">
            <h3>Checklist tugas</h3>
            <p className="muted">Menampilkan tugas sampai 14 hari ke depan dan semua tugas panen.{" "}
              <button className="link" style={{ color: "#2f6b3a" }} onClick={() => setSemua(!semua)}>
                {semua ? "Ringkas" : `Tampilkan semua (${r.tugas.length})`}</button></p>
            <table><tbody>
              {tampil.map((t: any) => {
                const perluJadwalUlang = !t.selesai && t.status === "perlu_penjadwalan_ulang";
                const telat = !t.selesai && t.status === "terlambat";
                const hari = !t.selesai && t.status === "hari_ini";
                return (
                  <tr key={t.id} style={{ background: hari ? "#eef6e8" : undefined }}>
                    <td style={{ width: 30 }}><input type="checkbox" checked={t.selesai} onChange={() => centang(t)} style={{ width: "auto" }} /></td>
                    <td style={{ whiteSpace: "nowrap", color: telat ? "#b00020" : undefined }}>{t.tanggal}</td>
                    <td style={{ textDecoration: t.selesai ? "line-through" : undefined, opacity: t.selesai ? 0.6 : 1 }}>
                      <b>{panen(t) ? "🌾 " : ""}{t.fase}</b>{perluJadwalUlang && <span className="muted"> (perlu penjadwalan ulang)</span>}{telat && <span className="err"> (terlambat)</span>}{hari && " (hari ini)"}
                      <div className="muted">{t.deskripsi}</div>
                    </td>
                  </tr>
                );
              })}
            </tbody></table>
          </div>

          <div className="card">
            <h3>Jurnal harian</h3>
            <form onSubmit={tambahJurnal}>
              <label>Tanggal</label><input type="date" value={j.tanggal} onChange={(e) => setJ({ ...j, tanggal: e.target.value })} required />
              <label>Catatan (cuaca, kondisi tanaman, hama, dll.)</label>
              <textarea rows={3} value={j.catatan} onChange={(e) => setJ({ ...j, catatan: e.target.value })} required style={{ width: "100%", font: "inherit" }} />
              <button>Tambah catatan</button>
            </form>
            <table><tbody>
              {jurnal.map((x) => (
                <tr key={x.id}><td style={{ whiteSpace: "nowrap" }}>{x.tanggal}</td><td>{x.catatan}</td>
                  <td className="num"><button className="link" style={{ color: "#b00020" }} onClick={() => hapus("jurnal", x.id)}>Hapus</button></td></tr>
              ))}
            </tbody></table>
          </div>

          <div className="card">
            <h3>Catatan panen &amp; penjualan</h3>
            <form onSubmit={tambahPanen}>
              <label>Tanggal</label><input type="date" value={pn.tanggal} onChange={(e) => setPn({ ...pn, tanggal: e.target.value })} required />
              <label>Jenis</label>
              <select value={pn.jenis} onChange={(e) => setPn({ ...pn, jenis: e.target.value })}>
                <option value="utama">Hasil utama (tanaman)</option>
                <option value="limbah">Olahan limbah (kompos, pakan, dll.)</option>
              </select>
              <label>Jumlah dihasilkan (kg)</label>
              <input type="number" step="any" min="0.1" value={pn.jumlah_kg} onChange={(e) => setPn({ ...pn, jumlah_kg: e.target.value })} required />
              <label>Jumlah terjual (kg)</label>
              <input type="number" step="any" min="0" value={pn.terjual_kg} onChange={(e) => setPn({ ...pn, terjual_kg: e.target.value })} required />
              <label>Harga jual (Rp/kg)</label>
              <input type="number" step="any" min="0" value={pn.harga_per_kg} onChange={(e) => setPn({ ...pn, harga_per_kg: e.target.value })} required />
              <label>Catatan (pembeli, kualitas)</label>
              <input value={pn.catatan} onChange={(e) => setPn({ ...pn, catatan: e.target.value })} />
              <button>Tambah catatan panen</button>
            </form>
            <table><tbody>
              {panenList.map((x) => (
                <tr key={x.id}>
                  <td style={{ whiteSpace: "nowrap" }}>{x.tanggal}</td>
                  <td>{x.jenis === "utama" ? "Hasil utama" : "Olahan limbah"}
                    <div className="muted">{x.jumlah_kg} kg dihasilkan · {x.terjual_kg} kg terjual × {rp(x.harga_per_kg)}{x.catatan && ` · ${x.catatan}`}</div></td>
                  <td className="num">{rp(x.terjual_kg * x.harga_per_kg)}</td>
                  <td className="num"><button className="link" style={{ color: "#b00020" }} onClick={() => hapus("panen", x.id)}>Hapus</button></td>
                </tr>
              ))}
            </tbody></table>
          </div>

          <div className="card">
            <h3>Anggaran rinci proyek</h3>
            <p className="muted">Daftarkan kebutuhan, kuantitas, satuan, dan harga satuan. Total dihitung otomatis. Harga 0 dapat digunakan untuk bahan milik sendiri; isi biaya tenaga atau proses bila ada.</p>
            <form onSubmit={tambahAnggaran}>
              <label>Kategori</label>
              <select value={ag.kategori} onChange={(e) => setAg({ ...ag, kategori: e.target.value })}>
                {["benih", "input_jadam", "tenaga_kerja", "air", "alat", "lahan", "pascapanen", "lainnya"].map((x) => <option key={x} value={x}>{x.replace("_", " ")}</option>)}
              </select>
              <label>Nama kebutuhan</label><input value={ag.nama} onChange={(e) => setAg({ ...ag, nama: e.target.value })} required />
              <label>Fase kegiatan (opsional)</label><input value={ag.fase} onChange={(e) => setAg({ ...ag, fase: e.target.value })} />
              <label>Kode input JADAM (opsional, contoh JMS/JLF)</label><input value={ag.kode_input} onChange={(e) => setAg({ ...ag, kode_input: e.target.value.toUpperCase() })} />
              <label>Jumlah</label><input type="number" min="0.001" step="any" value={ag.jumlah} onChange={(e) => setAg({ ...ag, jumlah: e.target.value })} required />
              <label>Satuan</label><input value={ag.satuan} onChange={(e) => setAg({ ...ag, satuan: e.target.value })} placeholder="kg, liter, HOK, unit" />
              <label>Harga satuan (Rp)</label><input type="number" min="0" step="any" value={ag.harga_satuan} onChange={(e) => setAg({ ...ag, harga_satuan: e.target.value })} required />
              <label>Catatan</label><input value={ag.catatan} onChange={(e) => setAg({ ...ag, catatan: e.target.value })} />
              <button>Tambah item anggaran</button>
            </form>
            {anggaran.length === 0 ? <p className="muted">Belum ada item anggaran.</p> : (
              <table><thead><tr><th>Item / fase</th><th className="num">Kuantitas</th><th className="num">Harga satuan</th><th className="num">Estimasi</th></tr></thead><tbody>
                {anggaran.map((x) => <tr key={x.id}><td><b>{x.nama}</b><div className="muted">{x.kategori} · {x.fase || "Umum"}{x.kode_input ? ` · ${x.kode_input}` : ""}</div></td><td className="num">{x.jumlah} {x.satuan}</td><td className="num">{rp(x.harga_satuan)}</td><td className="num">{rp(x.total_estimasi)}<div className="muted">Aktual tertaut: {rp(x.aktual_tertaut || 0)}</div></td></tr>)}
                <tr><td colSpan={3}><b>Total anggaran rinci</b></td><td className="num"><b>{rp(anggaran.reduce((s, x) => s + Number(x.total_estimasi || 0), 0))}</b></td></tr>
              </tbody></table>
            )}
          </div>

          <div className="card">
            <h3>Biaya aktual</h3>
            <form onSubmit={tambahBiaya}>
              <label>Tanggal</label><input type="date" value={b.tanggal} onChange={(e) => setB({ ...b, tanggal: e.target.value })} required />
              <label>Kategori</label>
              <select value={b.kategori} onChange={(e) => setB({ ...b, kategori: e.target.value })}>
                {KAT.map((k) => <option key={k}>{k}</option>)}
              </select>
              <label>Hubungkan ke item anggaran (opsional)</label>
              <select value={b.anggaran_id} onChange={(e) => {
                const item = anggaran.find((x) => String(x.id) === e.target.value);
                setB({ ...b, anggaran_id: e.target.value, kategori: item?.kategori || b.kategori, keterangan: item?.nama || b.keterangan });
              }}>
                <option value="">Biaya umum / belum dianggarkan</option>
                {anggaran.filter((x) => x.kategori === b.kategori).map((x) => <option key={x.id} value={x.id}>{x.nama} · {x.fase || "Umum"}</option>)}
              </select>
              <label>Keterangan</label><input value={b.keterangan} onChange={(e) => setB({ ...b, keterangan: e.target.value })} />
              <label>Jumlah (Rp)</label><input type="number" min="1" value={b.jumlah} onChange={(e) => setB({ ...b, jumlah: e.target.value })} required />
              <button>Tambah biaya</button>
            </form>
            <table><tbody>
              {biaya.map((x) => (
                <tr key={x.id}><td style={{ whiteSpace: "nowrap" }}>{x.tanggal}</td><td>{x.kategori}<div className="muted">{x.keterangan}</div></td>
                  <td className="num">{rp(x.jumlah)}</td>
                  <td className="num"><button className="link" style={{ color: "#b00020" }} onClick={() => hapus("biaya", x.id)}>Hapus</button></td></tr>
              ))}
            </tbody></table>
          </div>
        </>
      )}
    </Shell>
  );
}
