"use client";
import { useEffect, useState } from "react";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

const NUM: [string, string][] = [
  ["hari_persiapan", "Hari persiapan (mulai → tanam)"], ["hari_ke_panen", "Hari tanam → panen perdana"],
  ["durasi_panen", "Durasi panen (hari)"], ["hasil_kg_per_ha", "Hasil (kg/ha)"], ["harga_kg", "Harga jual (Rp/kg)"],
  ["air_m3_per_ha", "Air (m³/ha)"], ["hok_per_ha", "Tenaga kerja (HOK/ha)"],
  ["biaya_benih_per_ha", "Biaya benih (Rp/ha)"], ["biaya_input_per_ha", "Biaya input JADAM (Rp/ha)"],
  ["susut_persen", "Susut/afkir panen (%)"], ["biaya_pascapanen_per_kg", "Biaya pascapanen (Rp/kg)"],
];
const JSONF: [string, string][] = [
  ["kebutuhan", "Kebutuhan bahan"], ["langkah", "Langkah kerja"], ["limbah", "Pengolahan limbah"], ["pasca_panen", "Perawatan lahan pasca panen"], ["tanam", "Parameter tanam & bibit"],
];
const KOSONG: any = {
  kunci: "", nama: "", jenis: "sayuran buah",
  ...Object.fromEntries(NUM.map(([k]) => [k, 0])), ...Object.fromEntries(JSONF.map(([k]) => [k, "[]"])),
  tanam: JSON.stringify({ metode: "semai", lebar_bedeng_cm: 100, lebar_parit_cm: 40, jarak_dalam_baris_cm: 50, jarak_antar_baris_cm: 60,
    tepi_bedeng_cm: 10, persen_tepi_lahan: 5, jalur_ujung_m: 1, tanaman_per_titik: 1, cadangan_persen: 10,
    persen_hidup_semai: 90, daya_kecambah_persen: 85, biji_per_gram: 100, sel_per_tray: 105 }, null, 2),
};

export default function Admin() {
  const [params, setParams] = useState<any[]>([]);
  const [list, setList] = useState<any[]>([]);
  const [form, setForm] = useState<any>(null);
  const [isNew, setIsNew] = useState(false);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [jadamMasterText, setJadamMasterText] = useState("{}");
  const [jadamKalibrasiText, setJadamKalibrasiText] = useState("{}");

  const muat = () =>
    Promise.all([api("/admin/parameter"), api("/admin/tanaman"), api<any>("/admin/jadam/master")])
      .then(([p, t, j]) => {
        setParams(p); setList(t);
        setJadamMasterText(JSON.stringify(j.input, null, 2));
        setJadamKalibrasiText(JSON.stringify(j.kalibrasi_tanaman, null, 2));
      })
      .catch((e) => setErr(e.message));
  useEffect(() => { muat(); }, []);

  const buka = (t: any, baru: boolean) => {
    const f = { ...t };
    JSONF.forEach(([k]) => (f[k] = JSON.stringify(t[k], null, 2)));
    if (baru && t.kunci) { f.kunci = ""; f.nama = t.nama + " (salinan)"; }
    setForm(f); setIsNew(baru); setErr(""); setMsg("");
  };
  const upd = (k: string) => (e: React.ChangeEvent<any>) => setForm({ ...form, [k]: e.target.value });

  async function simpanParams() {
    setErr(""); setMsg("");
    try {
      await api("/admin/parameter", { method: "PUT", body: JSON.stringify(Object.fromEntries(params.map((p) => [p.kunci, Number(p.nilai)]))) });
      setMsg("Parameter tersimpan");
    } catch (e: any) { setErr(e.message); }
  }

  async function simpanMasterJadam() {
    setErr(""); setMsg("");
    try {
      const master = JSON.parse(jadamMasterText);
      const kalibrasi = JSON.parse(jadamKalibrasiText);
      for (const [kode, data] of Object.entries(master)) {
        await api(`/admin/jadam/master/input/${kode}`, { method: "PUT", body: JSON.stringify(data) });
      }
      for (const [kunci, data] of Object.entries(kalibrasi)) {
        await api(`/admin/jadam/master/tanaman/${kunci}`, { method: "PUT", body: JSON.stringify(data) });
      }
      setMsg("Data Master JADAM dan kalibrasi tanaman berhasil disimpan. Perbarui rencana proyek yang sudah ada agar memakai konfigurasi terbaru.");
    } catch (e: any) { setErr(e instanceof SyntaxError ? "Format JSON Data Master JADAM tidak valid" : e.message); }
  }

  async function simpan(e: React.FormEvent) {
    e.preventDefault(); setErr(""); setMsg("");
    try {
      const body: any = { ...form };
      for (const [k, label] of JSONF) {
        try { body[k] = JSON.parse(form[k]); } catch { throw new Error(`${label}: format JSON tidak valid`); }
      }
      NUM.forEach(([k]) => (body[k] = Number(form[k])));
      await api(isNew ? "/admin/tanaman" : `/admin/tanaman/${form.kunci}`, { method: isNew ? "POST" : "PUT", body: JSON.stringify(body) });
      setForm(null); setMsg("Tanaman tersimpan"); muat();
    } catch (e: any) { setErr(e.message); }
  }

  async function hapus(t: any) {
    if (!confirm(`Hapus ${t.nama}?`)) return;
    setErr(""); setMsg("");
    try { await api(`/admin/tanaman/${t.kunci}`, { method: "DELETE" }); muat(); } catch (e: any) { setErr(e.message); }
  }

  return (
    <Shell>
      <h2>Admin: Data Master</h2>
      {err && <p className="err">{err}</p>}
      {msg && <p>{msg}</p>}

      <div className="card">
        <h3>Parameter biaya</h3>
        {params.map((p, i) => (
          <div key={p.kunci}>
            <label>{p.keterangan}</label>
            <input type="number" step="any" value={p.nilai}
              onChange={(e) => setParams(params.map((x, j) => (j === i ? { ...x, nilai: e.target.value } : x)))} />
          </div>
        ))}
        <button onClick={simpanParams}>Simpan parameter</button>
      </div>

      <div className="card">
        <h3>Data Master JADAM</h3>
        <p className="muted">Edit profil resep, status validasi, indikator kesiapan, proses, umur simpan, penyimpanan, rasio konsentrat-air, dan APD. Nilai yang belum tervalidasi sebaiknya tetap null. Jangan isi angka perkiraan sebagai fakta.</p>
        <label>Profil setiap input JADAM (JSON)</label>
        <textarea rows={18} value={jadamMasterText} onChange={(e) => setJadamMasterText(e.target.value)} style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }} />
        <label>Kalibrasi aplikasi setiap tanaman (JSON)</label>
        <textarea rows={18} value={jadamKalibrasiText} onChange={(e) => setJadamKalibrasiText(e.target.value)} style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }} />
        <button onClick={simpanMasterJadam}>Simpan Data Master JADAM</button>
      </div>

      <div className="card">
        <h3>Tanaman</h3>
        <table><tbody>
          {list.map((t) => (
            <tr key={t.kunci}>
              <td><b>{t.nama}</b><div className="muted">{t.kunci} · {t.jenis}</div></td>
              <td className="num">
                <button className="link" style={{ color: "#2f6b3a" }} onClick={() => buka(t, false)}>Edit</button>{" · "}
                <button className="link" style={{ color: "#2f6b3a" }} onClick={() => buka(t, true)}>Duplikat</button>{" · "}
                <button className="link" style={{ color: "#b00020" }} onClick={() => hapus(t)}>Hapus</button>
              </td>
            </tr>
          ))}
        </tbody></table>
        <button onClick={() => buka(KOSONG, true)}>+ Tanaman baru</button>
      </div>

      {form && (
        <form className="card" onSubmit={simpan}>
          <h3>{isNew ? "Tanaman baru" : `Edit: ${form.nama}`}</h3>
          <label>Kunci (unik, tidak bisa diubah)</label>
          <input value={form.kunci} onChange={upd("kunci")} disabled={!isNew} required />
          <label>Nama</label><input value={form.nama} onChange={upd("nama")} required />
          <label>Jenis tanaman</label><input value={form.jenis} onChange={upd("jenis")} required />
          {NUM.map(([k, label]) => (
            <div key={k}><label>{label}</label><input type="number" step="any" value={form[k]} onChange={upd(k)} required /></div>
          ))}
          {JSONF.map(([k, label]) => (
            <div key={k}>
              <label>{label} (JSON)</label>
              <textarea rows={8} value={form[k]} onChange={upd(k)} style={{ width: "100%", fontFamily: "monospace", fontSize: 12 }} />
            </div>
          ))}
          <button>Simpan</button>{" "}
          <button type="button" onClick={() => setForm(null)} style={{ background: "#888" }}>Batal</button>
        </form>
      )}
    </Shell>
  );
}
