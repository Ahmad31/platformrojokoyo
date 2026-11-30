"use client";
import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

const GRUP: [string, string][] = [["terlambat", "⚠ Terlambat"], ["hari_ini", "📌 Hari ini"], ["besok", "Besok"]];

export default function Agenda() {
  const [items, setItems] = useState<any[] | null>(null);
  const [err, setErr] = useState("");
  const [izin, setIzin] = useState("default");

  const muat = useCallback(() => api("/agenda").then(setItems).catch((e) => setErr(e.message)), []);
  useEffect(() => {
    muat();
    if (typeof Notification !== "undefined") setIzin(Notification.permission);
  }, [muat]);

  const selesai = async (id: number) => {
    try { await api(`/tugas/${id}`, { method: "PATCH", body: JSON.stringify({ selesai: true }) }); muat(); }
    catch (e: any) { setErr(e.message); }
  };
  const aktifkan = async () => setIzin(await Notification.requestPermission());

  return (
    <Shell>
      <h2>Agenda tugas</h2>
      <p><Link href="/notifikasi">✈ Atur pengingat Telegram</Link></p>
      {err && <p className="err">{err}</p>}
      {typeof Notification !== "undefined" && izin !== "granted" && (
        <div className="card">
          <p>Aktifkan notifikasi browser untuk diingatkan tugas hari ini saat aplikasi dibuka.</p>
          {izin === "denied"
            ? <p className="muted">Notifikasi diblokir. Izinkan lewat ikon gembok di address bar browser.</p>
            : <button onClick={aktifkan}>Aktifkan notifikasi</button>}
        </div>
      )}
      {!items ? <p className="muted">Memuat…</p> : items.length === 0 ? (
        <div className="card"><p>Tidak ada tugas yang menunggu. 🌱</p></div>
      ) : (
        GRUP.map(([status, judul]) => {
          const ada = items.filter((x) => x.status === status);
          return ada.length === 0 ? null : (
            <div className="card" key={status}>
              <h3>{judul}</h3>
              <table><tbody>
                {ada.map((x) => (
                  <tr key={x.id}>
                    <td style={{ width: 30 }}><input type="checkbox" style={{ width: "auto" }} onChange={() => selesai(x.id)} /></td>
                    <td style={{ whiteSpace: "nowrap" }}>{x.tanggal}</td>
                    <td><b>{x.fase}</b> · <Link href={`/pertanian/${x.proyek_id}/pelaksanaan`}>{x.proyek}</Link>
                      <div className="muted">{x.deskripsi}</div></td>
                  </tr>
                ))}
              </tbody></table>
            </div>
          );
        })
      )}
    </Shell>
  );
}
