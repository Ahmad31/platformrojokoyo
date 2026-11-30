"use client";
import { useCallback, useEffect, useState } from "react";
import Shell from "../../components/Shell";
import { api } from "../../lib/api";

const ZONA = [["Asia/Jakarta", "WIB (Jakarta)"], ["Asia/Makassar", "WITA (Makassar)"], ["Asia/Jayapura", "WIT (Jayapura)"]];

export default function Notifikasi() {
  const [s, setS] = useState<any>(null);
  const [f, setF] = useState<any>(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");

  const muat = useCallback(() => api("/notifikasi").then(setS).catch((e) => setErr(e.message)), []);
  useEffect(() => { muat(); }, [muat]);
  // form diisi sekali dari server agar polling tidak menimpa input yang belum disimpan
  useEffect(() => {
    if (s && !f) setF({ aktif: s.aktif, jam: s.jam, zona: s.zona, sertakan_besok: s.sertakan_besok, hanya_jika_ada_tugas: s.hanya_jika_ada_tugas });
  }, [s, f]);
  // saat menunggu tautan, cek status tiap 4 detik
  useEffect(() => {
    if (!s || s.terhubung || !s.link_tautan) return;
    const t = setInterval(muat, 4000);
    return () => clearInterval(t);
  }, [s, muat]);

  const aksi = async (fn: () => Promise<any>, ok: string) => {
    setErr(""); setMsg("");
    try { await fn(); setMsg(ok); await muat(); } catch (e: any) { setErr(e.message); }
  };
  const upd = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setF({ ...f, [k]: e.target.type === "checkbox" ? (e.target as HTMLInputElement).checked : e.target.value });

  return (
    <Shell>
      <h2>Notifikasi Telegram</h2>
      {err && <p className="err">{err}</p>}
      {msg && <p>{msg}</p>}
      {!s || !f ? <p className="muted">Memuat…</p> : (
        <>
          {!s.bot_aktif && (
            <div className="card">
              <p className="err">Bot belum dikonfigurasi di server.</p>
              <p className="muted">Admin perlu mengatur TELEGRAM_BOT_TOKEN dan TELEGRAM_BOT_USERNAME lalu restart backend.</p>
            </div>
          )}

          <div className="card">
            <h3>1. Hubungkan akun</h3>
            {s.terhubung ? (
              <>
                <p>✅ Telegram terhubung.</p>
                <button onClick={() => aksi(() => api("/notifikasi/tes", { method: "POST" }), "Pesan tes terkirim, cek Telegram Anda.")}>Kirim pesan tes</button>{" "}
                <button style={{ background: "#b00020" }} onClick={() => aksi(() => api("/notifikasi/tautan", { method: "DELETE" }), "Telegram diputuskan.")}>Putuskan</button>
              </>
            ) : (
              <>
                <p className="muted">Buat kode, lalu buka Telegram dan tekan Start. Kode berlaku 15 menit.</p>
                <button disabled={!s.bot_aktif} onClick={() => aksi(() => api("/notifikasi/kode", { method: "POST" }), "Kode dibuat.")}>Buat kode tautan</button>
                {s.kode && (
                  <p>
                    {s.link_tautan && (
                      <a href={s.link_tautan} target="_blank" rel="noreferrer"
                        style={{ display: "inline-block", background: "#2f6b3a", color: "#fff", padding: "9px 16px", borderRadius: 6, textDecoration: "none" }}>
                        Buka Telegram
                      </a>
                    )}
                    <span className="muted"> atau kirim ke bot: </span><code>/start {s.kode}</code>
                    <br /><span className="muted">Menunggu koneksi…</span>
                  </p>
                )}
              </>
            )}
          </div>

          <div className="card">
            <h3>2. Pengaturan pengiriman</h3>
            <label><input type="checkbox" checked={f.aktif} onChange={upd("aktif")} style={{ width: "auto" }} /> Kirim pengingat harian</label>
            <label>Jam kirim</label><input type="time" value={f.jam} onChange={upd("jam")} required />
            <label>Zona waktu</label>
            <select value={f.zona} onChange={upd("zona")}>{ZONA.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
            <label><input type="checkbox" checked={f.sertakan_besok} onChange={upd("sertakan_besok")} style={{ width: "auto" }} /> Sertakan tugas besok</label>
            <label><input type="checkbox" checked={f.hanya_jika_ada_tugas} onChange={upd("hanya_jika_ada_tugas")} style={{ width: "auto" }} /> Kirim hanya jika ada tugas</label>
            <button onClick={() => aksi(() => api("/notifikasi", { method: "PUT", body: JSON.stringify(f) }), "Pengaturan tersimpan.")}>Simpan</button>
          </div>
        </>
      )}
    </Shell>
  );
}
