"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api, setToken } from "../lib/api";

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const [f, setF] = useState({ nama: "", email: "", password: "" });
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      if (mode === "register") await api("/auth/register", { method: "POST", body: JSON.stringify(f) });
      // Backend memakai OAuth2 form: field "username" berisi email
      const r = await api("/auth/login", {
        method: "POST",
        body: new URLSearchParams({ username: f.email, password: f.password }),
      });
      setToken(r.access_token);
      router.push("/platform");
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth card">
      <h2>{mode === "login" ? "Masuk" : "Daftar"} Platform Rojokoyo</h2>
      <form onSubmit={submit}>
        {mode === "register" && (<><label>Nama</label><input value={f.nama} onChange={set("nama")} required /></>)}
        <label>Email</label>
        <input type="email" value={f.email} onChange={set("email")} required />
        <label>Password {mode === "register" && "(min. 8 karakter)"}</label>
        <input type="password" value={f.password} onChange={set("password")} minLength={8} required />
        {err && <p className="err">{err}</p>}
        <button disabled={busy}>{busy ? "Memproses…" : mode === "login" ? "Masuk" : "Daftar"}</button>
      </form>
      <p className="muted">
        {mode === "login" ? <>Belum punya akun? <Link href="/register">Daftar</Link></> : <>Sudah punya akun? <Link href="/login">Masuk</Link></>}
      </p>
    </div>
  );
}
