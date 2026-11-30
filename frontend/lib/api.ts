// Semua pemanggilan backend lewat sini: satu tempat untuk token & error handling.
const BASE = "/api";

export const getToken = () => (typeof window === "undefined" ? null : localStorage.getItem("token"));
export const setToken = (t: string | null) => (t ? localStorage.setItem("token", t) : localStorage.removeItem("token"));
export const rp = (n: number) => "Rp " + Math.round(n).toLocaleString("id-ID");

export async function api<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = { ...(opts.headers as Record<string, string>) };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (typeof opts.body === "string") headers["Content-Type"] = "application/json";

  const res = await fetch(BASE + path, { ...opts, headers });
  if (res.status === 401 && token) {
    setToken(null);
    window.location.href = "/login";
    throw new Error("Sesi berakhir, silakan login ulang");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const d = data?.detail;
    throw new Error(typeof d === "string" ? d
      : Array.isArray(d) ? d.map((x: any) => `${(x.loc || []).slice(1).join(".")}: ${x.msg}`).join("; ")
      : "Terjadi kesalahan");
  }
  return data as T;
}
