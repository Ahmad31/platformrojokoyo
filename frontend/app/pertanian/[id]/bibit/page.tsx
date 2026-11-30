"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import Shell from "../../../../components/Shell";
import { DenahLahan, PenampangBedeng, DetailBaris, FASE } from "../../../../components/Simulasi";
import { api } from "../../../../lib/api";

const F: [string, string][] = [
  ["panjang_m", "Panjang lahan (m), opsional"], ["lebar_m", "Lebar lahan (m), opsional"],
  ["lebar_bedeng_cm", "Lebar bedengan (cm)"], ["lebar_parit_cm", "Lebar parit antar bedengan (cm)"],
  ["jarak_dalam_baris_cm", "Jarak tanam dalam baris (cm)"], ["jarak_antar_baris_cm", "Jarak antar baris (cm)"],
  ["cadangan_persen", "Cadangan sulam (%)"], ["daya_kecambah_persen", "Daya kecambah benih (%)"],
  ["persen_hidup_semai", "Bibit layak tanam dari yang tumbuh (%)"],
];
const n = (x: number | null | undefined) => (x == null ? "-" : x.toLocaleString("id-ID"));

export default function Bibit() {
  const { id } = useParams<{ id: string }>();
  const [d, setD] = useState<any>(null);
  const [f, setF] = useState<Record<string, string>>({});
  const [err, setErr] = useState("");
  const [fase, setFase] = useState(3);
  const [msg, setMsg] = useState("");

  async function hitung(body: Record<string, number | null>) {
    setErr("");
    try { setD(await api(`/proyek/${id}/bibit`, { method: "POST", body: JSON.stringify(body) })); }
    catch (e: any) { setErr(e.message); }
  }
  useEffect(() => {
    api(`/proyek/${id}/bibit`, { method: "POST", body: JSON.stringify({}) })
      .then((r) => {
        setD(r);
        setF(Object.fromEntries(F.filter(([k]) => r.bawaan[k] != null).map(([k]) => [k, String(r.bawaan[k])])));
      }).catch((e) => setErr(e.message));
  }, [id]);

  const badan = () => {
    const b: Record<string, number | null> = {};
    F.forEach(([k]) => {
      const v = f[k];
      if (k === "panjang_m" || k === "lebar_m") b[k] = v ? Number(v) : null; // null = pakai mode luas
      else if (v !== undefined && v !== "") b[k] = Number(v);
    });
    return b;
  };
  const kirim = (e: React.FormEvent) => { e.preventDefault(); setMsg(""); hitung(badan()); };
  const simpan = async () => {
    setErr(""); setMsg("");
    try {
      await api(`/proyek/${id}/tanam`, { method: "PUT", body: JSON.stringify(badan()) });
      await hitung(badan());
      setMsg("Tersimpan. Estimasi hasil, biaya benih, dan laporan memakai pengaturan ini.");
    } catch (e: any) { setErr(e.message); }
  };
  const bawaan = async () => {
    setErr(""); setMsg("");
    try { await api(`/proyek/${id}/tanam`, { method: "DELETE" }); location.reload(); } catch (e: any) { setErr(e.message); }
  };
  const h = d?.hasil;
  const langsung = h?.metode_tanam === "tebar_langsung";

  return (
    <Shell>
      <Link href={`/pertanian/${id}`}>← Hasil analisis</Link>
      <h2>Kalkulator bibit{d ? `: ${d.tanaman}` : ""}</h2>
      {d && <p className="muted">{d.proyek.nama} · luas projek {n(d.proyek.luas_m2)} m²</p>}
      {err && <p className="err">{err}</p>}
      {msg && <p>{msg}</p>}
      {d?.tersimpan && <p className="muted">✔ Pengaturan tanam projek ini tersimpan dan dipakai pada estimasi.</p>}

      <form className="card" onSubmit={kirim}>
        <h3>Parameter</h3>
        {F.filter(([k]) => !(langsung && k === "persen_hidup_semai")).map(([k, label]) => (
          <div key={k}>
            <label>{label}</label>
            <input type="number" step="any" min="0" value={f[k] ?? ""} onChange={(e) => setF({ ...f, [k]: e.target.value })} />
          </div>
        ))}
        <button>Hitung ulang</button>{" "}
        <button type="button" onClick={simpan} style={{ background: "#1565c0" }}>Simpan ke projek</button>{" "}
        {d?.tersimpan && <button type="button" onClick={bawaan} style={{ background: "#888" }}>Kembali ke bawaan</button>}
      </form>

      {h && (
        <>
          {h.simulasi && (
            <>
              <div className="card">
                <h3>Denah simulasi lahan (tampak atas)</h3>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                  <span className="muted" style={{ alignSelf: "center" }}>Fase tanaman:</span>
                  {FASE.map((x, i) => (
                    <button key={x.nama} type="button" onClick={() => setFase(i)}
                      style={{ marginTop: 0, padding: "5px 12px", background: fase === i ? "#2f6b3a" : "#8a8f85" }}>{x.nama}</button>
                  ))}
                </div>
                <DenahLahan sim={h.simulasi} fase={fase} buah={d.jenis === "sayuran buah"} />
                <p className="muted">
                  {h.simulasi.n_bedeng} bedengan × {h.simulasi.baris} baris × {h.simulasi.tanaman_per_baris} titik tanam = {n(h.simulasi.titik_total)} titik.
                  {h.simulasi.tanaman_per_titik > 1 && ` Satu ikon = satu lubang tanam (${h.simulasi.tanaman_per_titik} tanaman).`}
                  {h.simulasi.asumsi_bentuk && " Bentuk lahan diasumsikan persegi panjang 2:1 hanya sebagai ilustrasi; isi panjang dan lebar untuk denah sesuai lahan Anda."}
                </p>
              </div>
              <div className="card">
                <h3>Detail bedengan</h3>
                <div className="grid">
                  <div><b>Penampang melintang</b><PenampangBedeng sim={h.simulasi} fase={fase} buah={d.jenis === "sayuran buah"} jenis={String(d.jenis ?? "")} /></div>
                  <div><b>Jarak tanam (tampak atas)</b><DetailBaris sim={h.simulasi} fase={fase} buah={d.jenis === "sayuran buah"} /></div>
                </div>
                <p className="muted">Tinggi bedengan {h.simulasi.tinggi_bedeng_cm} cm adalah contoh; ubah di parameter tanaman (admin) bila perlu.</p>
              </div>
            </>
          )}

          <div className="card">
            <h3>Hasil ({h.metode_hitung === "dimensi" ? "berdasarkan panjang × lebar" : "berdasarkan luas"})</h3>
            <table><tbody>
              <tr><td>Baris per bedengan</td><td className="num">{h.denah.baris_per_bedeng}</td></tr>
              {h.denah.jumlah_bedeng != null && <>
                <tr><td>Jumlah bedengan</td><td className="num">{h.denah.jumlah_bedeng}</td></tr>
                <tr><td>Panjang bedengan</td><td className="num">{h.denah.panjang_bedeng_m} m</td></tr>
                <tr><td>Tanaman per baris</td><td className="num">{h.denah.tanaman_per_baris}</td></tr>
              </>}
              <tr><td>Titik tanam</td><td className="num">{n(h.populasi.titik_tanam)}</td></tr>
              <tr><td><b>Populasi tanaman</b></td><td className="num"><b>{n(h.populasi.tanaman)}</b> ({n(h.populasi.per_ha)}/ha)</td></tr>
              {h.bibit.siap_tanam != null && <tr><td>Bibit siap tanam (termasuk sulam)</td><td className="num">{n(h.bibit.siap_tanam)}</td></tr>}
              {h.bibit.tumbuh_di_semai != null && <tr><td>Bibit yang harus tumbuh di semai</td><td className="num">{n(h.bibit.tumbuh_di_semai)}</td></tr>}
              <tr><td><b>Biji {langsung ? "yang ditebar" : "yang disemai"}</b></td><td className="num"><b>{n(h.bibit.biji)}</b></td></tr>
              <tr><td><b>Berat benih</b></td><td className="num"><b>{n(h.bibit.gram)} g</b></td></tr>
              {h.bibit.tray != null && <tr><td>Tray semai ({h.bibit.sel_per_tray} sel)</td><td className="num">{n(h.bibit.tray)}</td></tr>}
            </tbody></table>
          </div>

          <div className="card">
            <h3>Rumus perhitungan</h3>
            <ol style={{ fontFamily: "monospace", fontSize: 13 }}>{h.langkah_hitung.map((l: string) => <li key={l}>{l}</li>)}</ol>
          </div>

          <div className="card">
            <h3>Catatan</h3>
            <ul>{h.catatan.map((c: string) => <li key={c}>{c}</li>)}</ul>
          </div>
        </>
      )}
    </Shell>
  );
}
