"use client";
// Pembungkus halaman terproteksi: cek login, tampilkan header.
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api, getToken, setToken } from "../lib/api";

export default function Shell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<any>(null);
  const [jumlah, setJumlah] = useState(0);

  useEffect(() => {
    if (!getToken()) { router.replace("/login"); return; }
    api("/auth/me").then(setUser).catch(() => router.replace("/login"));
    api("/agenda").then((a: any[]) => {
      const penting = a.filter((x) => x.status !== "besok");
      setJumlah(penting.length);
      const hari = new Date().toLocaleDateString("sv-SE");
      if (penting.length && typeof Notification !== "undefined" && Notification.permission === "granted" && localStorage.getItem("notif-tgl") !== hari) {
        localStorage.setItem("notif-tgl", hari); // maksimal 1 notifikasi per hari
        new Notification("Platform Rojokoyo", { body: `${penting.length} tugas perlu dikerjakan: ${penting.slice(0, 3).map((x) => x.fase).join(", ")}` });
      }
    }).catch(() => {});
  }, [router]);

  if (!user) return <main><p className="muted">Memuat…</p></main>;
  return (
    <>
      <header>
        <Link href="/platform">🌾 Platform Rojokoyo</Link>
        <span><Link href="/agenda">🔔 Agenda{jumlah > 0 ? ` (${jumlah})` : ""}</Link> · <Link href="/inventori/jadam">Gudang JADAM</Link> · {user.is_admin && <><Link href="/admin">Admin</Link> · </>}{user.nama} · <button className="link" onClick={() => { setToken(null); router.push("/login"); }}>Keluar</button></span>
      </header>
      <main>{children}</main>
    </>
  );
}
