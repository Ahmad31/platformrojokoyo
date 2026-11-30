// Semua request /api/* diteruskan ke backend FastAPI (tanpa CORS).
// Pakai 127.0.0.1 (bukan localhost) agar tidak tersangkut IPv6 di Windows.
const API = process.env.API_URL || "http://127.0.0.1:8000";
export default {
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API}/:path*` }];
  },
};
