import "./globals.css";

export const metadata = { title: "Platform Rojokoyo", description: "Platform pertanian dan peternakan organik berkelanjutan" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="id">
      <body>{children}</body>
    </html>
  );
}
