"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

export default function Pertanian() {
  const router = useRouter();
  const [tanaman, setTanaman] = useState<any[]>([]);
  const [proyek, setProyek] = useState<any[]>([]);
  const [f, setF] = useState({ nama: "", jenis: "", tanaman: "", luas_m2: "", sumber_air: "beli", tanggal_mulai: "" });
  const [err, setErr] = useState("");

  useEffect(() => {
    api("/master/tanaman").then(setTanaman).catch((e) => setErr(e.message));
    api("/proyek").then(setProyek).catch((e) => setErr(e.message));
  }, []);

  const jenisList = Array.from(new Set(tanaman.map((t) => t.jenis)));
  const pilihan = tanaman.filter((t) => t.jenis === f.jenis);
  const upd = (k: string) => (e: React.ChangeEvent<any>) =>
    setF({ ...f, [k]: e.target.value, ...(k === "jenis" ? { tanaman: "" } : {}) });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    try {
      const p = await api("/proyek", {
        method: "POST",
        body: JSON.stringify({
          nama: f.nama, jenis_tanaman: f.jenis, nama_tanaman: f.tanaman,
          luas_m2: Number(f.luas_m2), sumber_air: f.sumber_air, tanggal_mulai: f.tanggal_mulai || null,
        }),
      });
      if (!Number.isInteger(p?.id) || p.id <= 0) {
        throw new Error("Backend tidak mengembalikan ID proyek berupa integer. Periksa response POST /proyek dan versi backend yang sedang berjalan.");
      }
      router.push(`/pertanian/${p.id}`);
    } catch (e: any) {
      setErr(e.message);
    }
  }

  return (
    <Shell>
      <h2>Projek Pertanian</h2>
      <div className="card">
        <h3>Buat projek baru</h3>
        <form onSubmit={submit}>
          <label>Nama projek</label><input value={f.nama} onChange={upd("nama")} required />
          <label>Jenis tanaman</label>
          <select value={f.jenis} onChange={upd("jenis")} required>
            <option value="">— pilih —</option>
            {jenisList.map((j) => <option key={j}>{j}</option>)}
          </select>
          <label>Nama tanaman</label>
          <select value={f.tanaman} onChange={upd("tanaman")} required disabled={!f.jenis}>
            <option value="">— pilih —</option>
            {pilihan.map((t) => <option key={t.kunci} value={t.kunci}>{t.nama}</option>)}
          </select>
          <label>Luas lahan (m²)</label><input type="number" min="1" value={f.luas_m2} onChange={upd("luas_m2")} required />
          <label>Ketersediaan air</label>
          <select value={f.sumber_air} onChange={upd("sumber_air")}>
            <option value="beli">Beli</option>
            <option value="milik_sendiri">Milik sendiri</option>
          </select>
          <label>Tanggal mulai (opsional)</label><input type="date" value={f.tanggal_mulai} onChange={upd("tanggal_mulai")} />
          {err && <p className="err">{err}</p>}
          <button>Buat &amp; analisis</button>
        </form>
      </div>
      <div className="card">
        <h3>Projek saya</h3>
        {proyek.length === 0 && <p className="muted">Belum ada projek.</p>}
        <table><tbody>
          {proyek.map((p) => (
            <tr key={p.id}>
              <td><Link href={`/pertanian/${p.id}`}>{p.nama}</Link></td>
              <td>{p.nama_tanaman.replace("_", " ")}</td>
              <td className="num">{p.luas_m2} m²</td>
            </tr>
          ))}
        </tbody></table>
      </div>
    </Shell>
  );
}
