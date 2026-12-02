"use client";
import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import Shell from "../../../../components/Shell";
import { api, rp } from "../../../../lib/api";

const angka = (n: number) => n.toLocaleString("id-ID");

export default function Laporan() {
  const { id } = useParams<{ id: string }>();
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api(`/proyek/${id}/laporan`).then(setD).catch((e) => setErr(e.message)); }, [id]);

  // [label, estimasi, aktual, format uang?, apakah ini biaya (naik = buruk)?]
  const baris = d && [
    ["Hasil panen (kg)", d.estimasi.panen_kg, d.aktual.panen_kg, false, false],
    ["Pendapatan", d.estimasi.pendapatan, d.aktual.pendapatan, true, false],
    ["Biaya", d.estimasi.biaya, d.aktual.biaya, true, true],
    ["Laba", d.estimasi.laba, d.aktual.laba, true, false],
  ] as [string, number, number, boolean, boolean][];
  const fmt = (v: number, uang: boolean) => (uang ? rp(v) : angka(v));
  const warna = (sel: number, biaya: boolean) => (sel === 0 ? undefined : (biaya ? sel > 0 : sel < 0) ? "#b00020" : "#2f6b3a");

  return (
    <Shell>
      <div className="noprint">
        <Link href={`/pertanian/${id}/pelaksanaan`}>← Pelaksanaan</Link>{" "}
        <button onClick={() => window.print()} style={{ marginLeft: 12 }}>🖨 Cetak / Simpan PDF</button>
      </div>
      {err && <p className="err">{err}</p>}
      {!d ? !err && <p className="muted">Menyusun laporan…</p> : (
        <>
          <h2>Laporan laba-rugi: {d.proyek.nama}</h2>
          <p className="muted">
            {d.tanaman} · {d.proyek.luas_m2} m² · mulai {d.jadwal.mulai} · dicetak {new Date().toLocaleDateString("id-ID")}
          </p>

          <div className="card">
            <h3>Estimasi vs aktual</h3>
            <table>
              <thead><tr><th></th><th className="num">Estimasi</th><th className="num">Aktual</th><th className="num">Selisih</th></tr></thead>
              <tbody>
                {baris.map(([label, e, a, uang, biaya]: [string, number, number, boolean, boolean]) => (
                  <tr key={label}>
                    <td><b>{label}</b></td><td className="num">{fmt(e, uang)}</td><td className="num">{fmt(a, uang)}</td>
                    <td className="num" style={{ color: warna(a - e, biaya) }}>{a - e > 0 ? "+" : ""}{fmt(a - e, uang)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="muted">Estimasi memakai skenario normal dari hasil analisis.</p>
          </div>

          <div className="card">
            <h3>Indikator realisasi</h3>
            <table><tbody>
              <tr><td>Pendapatan hasil utama</td><td className="num">{rp(d.aktual.pendapatan_utama)}</td></tr>
              <tr><td>Pendapatan olahan limbah</td><td className="num">{rp(d.aktual.pendapatan_limbah)}</td></tr>
              <tr><td>Harga jual rata-rata</td><td className="num">{d.aktual.harga_rata_rata == null ? "-" : `${rp(d.aktual.harga_rata_rata)}/kg`}</td></tr>
              <tr><td>Biaya produksi per kg</td><td className="num">{d.aktual.biaya_per_kg == null ? "-" : `${rp(d.aktual.biaya_per_kg)}/kg`}</td></tr>
              <tr><td>Susut / tidak terjual</td><td className="num">{d.aktual.susut_persen == null ? "-" : `${d.aktual.susut_persen}%`}</td></tr>
              <tr><td>ROI</td><td className="num">{d.aktual.roi_persen == null ? "-" : `${d.aktual.roi_persen}%`}</td></tr>
            </tbody></table>
          </div>

          <div className="card">
            <h3>Anggaran rinci dan realisasi tertaut</h3>
            <p className="muted">Anggaran rinci hanya menghitung item yang sudah dimasukkan petani. Nilai belum mencakup kebutuhan yang belum diberi harga atau belum dimasukkan.</p>
            {(d.anggaran_rinci?.items || []).length === 0 ? <p className="muted">Belum ada item anggaran rinci.</p> : (
              <table>
                <thead><tr><th>Item</th><th className="num">Estimasi</th><th className="num">Aktual tertaut</th><th className="num">Sisa</th></tr></thead>
                <tbody>
                  {d.anggaran_rinci.items.map((x: any) => (
                    <tr key={x.id}>
                      <td><b>{x.nama}</b><div className="muted">{x.kategori} · {x.fase || "Umum"}{x.kode_input ? ` · ${x.kode_input}` : ""}</div></td>
                      <td className="num">{rp(x.total_estimasi)}</td>
                      <td className="num">{rp(x.aktual_tertaut)}</td>
                      <td className="num">{rp(x.selisih)}</td>
                    </tr>
                  ))}
                  <tr><td><b>Total</b></td><td className="num"><b>{rp(d.anggaran_rinci.total_estimasi)}</b></td><td className="num"><b>{rp(d.anggaran_rinci.total_aktual_tertaut)}</b></td><td className="num"><b>{rp(d.anggaran_rinci.total_estimasi - d.anggaran_rinci.total_aktual_tertaut)}</b></td></tr>
                </tbody>
              </table>
            )}
          </div>

          <div className="card">
            <h3>Biaya per kategori</h3>
            <table>
              <thead><tr><th>Kategori</th><th className="num">Estimasi</th><th className="num">Aktual</th><th className="num">Selisih</th></tr></thead>
              <tbody>
                {d.biaya_kategori.map((k: any) => (
                  <tr key={k.kategori}>
                    <td>{k.kategori.replace("_", " ")}</td><td className="num">{rp(k.estimasi)}</td><td className="num">{rp(k.aktual)}</td>
                    <td className="num" style={{ color: warna(k.selisih, true) }}>{k.selisih > 0 ? "+" : ""}{rp(k.selisih)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="muted">Estimasi &quot;lainnya&quot; berisi cadangan biaya tak terduga.</p>
          </div>

          {d.temuan.length > 0 && (
            <div className="card">
              <h3>Temuan &amp; saran</h3>
              <ul>{d.temuan.map((t: string) => <li key={t}>{t}</li>)}</ul>
            </div>
          )}
        </>
      )}
    </Shell>
  );
}
