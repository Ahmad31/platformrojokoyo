"use client";
import Link from "next/link";
import Shell from "../../components/Shell";

const menu = [
  { href: "/pertanian", t: "🌱 Pertanian", d: "Kelola projek tanam organik berbasis JADAM", ok: true },
  { href: "/agenda", t: "🔔 Agenda tugas", d: "Tugas terlambat, hari ini, dan besok dari semua projek", ok: true },
  { href: "/notifikasi", t: "✈ Notifikasi Telegram", d: "Atur jam dan isi pengingat harian", ok: true },
  { t: "🐓 Peternakan", d: "Segera hadir", ok: false },
  { t: "💼 Bisnis", d: "Segera hadir", ok: false },
];

export default function Platform() {
  return (
    <Shell>
      <h2>Pilih platform</h2>
      <div className="grid">
        {menu.map((m) =>
          m.ok ? (
            <Link key={m.t} href={m.href!} className="card"><h3>{m.t}</h3><p className="muted">{m.d}</p></Link>
          ) : (
            <div key={m.t} className="card disabled"><h3>{m.t}</h3><p className="muted">{m.d}</p></div>
          )
        )}
      </div>
    </Shell>
  );
}
