"use client";
// Visualisasi SVG: semua ukuran dalam sentimeter (skala asli), tanaman digambar dengan <pattern>
// sehingga ribuan tanaman tetap ringan.
import React from "react";

export const FASE = [
  { nama: "Bibit", skala: 0.25, warna: "#9ccc65", tinggi: 0.12 },
  { nama: "Vegetatif", skala: 0.55, warna: "#66bb6a", tinggi: 0.45 },
  { nama: "Berbunga", skala: 0.8, warna: "#43a047", tinggi: 0.8 },
  { nama: "Panen", skala: 0.95, warna: "#2e7d32", tinggi: 1 },
];
const BUAH: [number, number][] = [[-0.45, 0.2], [0.4, 0.35], [0.05, -0.5]];
const fmt = (x: number) => Number(x.toFixed(1)).toLocaleString("id-ID");

function Buah({ x, y, r }: { x: number; y: number; r: number }) {
  return <>{BUAH.map(([dx, dy], i) => <circle key={i} cx={x + dx * r} cy={y + dy * r} r={r * 0.2} fill="#e53935" />)}</>;
}

// Ikon tanaman tampak atas
function PlantTop({ x, y, r, fase, buah }: { x: number; y: number; r: number; fase: number; buah: boolean }) {
  return (
    <g>
      <circle cx={x} cy={y} r={r} fill={FASE[fase].warna} stroke="#1b5e20" strokeWidth={r * 0.08} />
      <circle cx={x} cy={y} r={r * 0.35} fill="#a5d6a7" />
      {buah && fase === 3 && <Buah x={x} y={y} r={r} />}
    </g>
  );
}

// Garis ukuran dengan label
function Dim({ x1, y1, x2, y2, label, fs }: { x1: number; y1: number; x2: number; y2: number; label: string; fs: number }) {
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2, t = fs * 0.35;
  const horiz = Math.abs(y2 - y1) < Math.abs(x2 - x1);
  return (
    <g stroke="#37474f" strokeWidth={fs * 0.08} fill="#37474f">
      <line x1={x1} y1={y1} x2={x2} y2={y2} />
      {horiz
        ? <><line x1={x1} y1={y1 - t} x2={x1} y2={y1 + t} /><line x1={x2} y1={y2 - t} x2={x2} y2={y2 + t} /></>
        : <><line x1={x1 - t} y1={y1} x2={x1 + t} y2={y1} /><line x1={x2 - t} y1={y2} x2={x2 + t} y2={y2} /></>}
      <text x={mx} y={my} dy={-fs * 0.4} fontSize={fs} stroke="none" textAnchor="middle"
        transform={horiz ? undefined : `rotate(-90 ${mx} ${my})`}>{label}</text>
    </g>
  );
}

const Kotak = ({ c, t }: { c: string; t: string }) => (
  <span style={{ display: "inline-flex", alignItems: "center", gap: 6, marginRight: 14, fontSize: 13 }}>
    <span style={{ width: 14, height: 14, background: c, border: "1px solid #6d5a3a", display: "inline-block" }} />{t}
  </span>
);

export function DenahLahan({ sim, fase, buah }: { sim: any; fase: number; buah: boolean }) {
  const L = sim.panjang_m * 100, H = sim.lebar_m * 100;
  const Lb = sim.lebar_bedeng_cm, Lp = sim.lebar_parit_cm, sd = sim.jarak_dalam_baris_cm, sb = sim.jarak_antar_baris_cm;
  const n = sim.n_bedeng, baris = sim.baris, per = sim.tanaman_per_baris;
  const fs = Math.max(L, H) / 40, pad = fs * 4;
  const marginY = (H - (n * Lb + (n - 1) * Lp)) / 2;
  const bedX = sim.jalur_ujung_m * 100, bedLen = L - 2 * bedX;
  const tanamW = per * sd, tanamH = baris * sb;
  const r = (Math.min(sd, sb) / 2) * FASE[fase].skala;
  const stepLabel = Math.ceil(n / 10);
  const bar = [500, 200, 100, 50, 20, 10, 5, 2, 1].find((k) => k <= sim.panjang_m / 3) ?? 1;
  return (
    <div>
      <svg viewBox={`${-pad} ${-pad} ${L + 2 * pad} ${H + 2 * pad + fs * 3}`} style={{ width: "100%", height: "auto", maxHeight: 560, display: "block" }} role="img" aria-label="Denah simulasi lahan">
        <defs>
          <pattern id="pola-tanam" patternUnits="userSpaceOnUse" width={sd} height={sb}>
            <PlantTop x={sd / 2} y={sb / 2} r={r} fase={fase} buah={buah} />
          </pattern>
        </defs>
        <rect x={0} y={0} width={L} height={H} fill="#d8c8a8" stroke="#6d5a3a" strokeWidth={fs * 0.12} strokeDasharray={`${fs * 0.8} ${fs * 0.5}`} />
        {Array.from({ length: n }, (_, i) => {
          const y = marginY + i * (Lb + Lp);
          return (
            <g key={i}>
              <rect x={bedX} y={y} width={bedLen} height={Lb} fill="#7b5a3a" rx={Lb * 0.06} />
              <g transform={`translate(${bedX + (bedLen - tanamW) / 2} ${y + (Lb - tanamH) / 2})`}>
                <rect width={tanamW} height={tanamH} fill="url(#pola-tanam)" />
              </g>
              {i % stepLabel === 0 && (
                <text x={bedX - fs * 0.7} y={y + Lb / 2} fontSize={fs * 0.9} textAnchor="end" dominantBaseline="middle" fill="#37474f">B{i + 1}</text>
              )}
            </g>
          );
        })}
        <Dim x1={0} y1={-fs * 1.8} x2={L} y2={-fs * 1.8} label={`Panjang ${fmt(sim.panjang_m)} m`} fs={fs} />
        <Dim x1={-fs * 1.8} y1={0} x2={-fs * 1.8} y2={H} label={`Lebar ${fmt(sim.lebar_m)} m`} fs={fs} />
        <g stroke="#37474f" strokeWidth={fs * 0.12}>
          <line x1={0} y1={H + fs * 2} x2={bar * 100} y2={H + fs * 2} />
          <line x1={0} y1={H + fs * 1.5} x2={0} y2={H + fs * 2.5} />
          <line x1={bar * 100} y1={H + fs * 1.5} x2={bar * 100} y2={H + fs * 2.5} />
          <text x={bar * 50} y={H + fs * 3.6} fontSize={fs} textAnchor="middle" fill="#37474f" stroke="none">{bar} m</text>
        </g>
      </svg>
      <div style={{ marginTop: 6 }}>
        <Kotak c="#7b5a3a" t="Bedengan" /><Kotak c="#d8c8a8" t="Parit & jalur" /><Kotak c={FASE[fase].warna} t="Tanaman" />
      </div>
    </div>
  );
}

export function PenampangBedeng({ sim, fase, buah, jenis }: { sim: any; fase: number; buah: boolean; jenis: string }) {
  const Lb = sim.lebar_bedeng_cm, Lp = sim.lebar_parit_cm, sb = sim.jarak_antar_baris_cm, sd = sim.jarak_dalam_baris_cm;
  const baris = sim.baris, h = sim.tinggi_bedeng_cm, sl = h * 0.3;
  const tMax = jenis.includes("daun") ? 35 : 90, th = tMax * FASE[fase].tinggi;
  const rC = (Math.min(sb, sd) / 2) * FASE[fase].skala;
  const W = Lb + 2 * Lp, fs = W / 22;
  const x0 = -Lp - fs * 3, vw = W + fs * 6;
  const y0 = -(h + tMax + rC) - fs * 3.5, vh = h + tMax + rC + fs * 3.5 + 34 + fs;
  const rowX = (i: number) => (Lb - (baris - 1) * sb) / 2 + i * sb;
  return (
    <svg viewBox={`${x0} ${y0} ${vw} ${vh}`} style={{ width: "100%", height: "auto", display: "block" }} role="img" aria-label="Penampang bedengan">
      <rect x={x0} y={0} width={vw} height={34} fill="#b59a72" />
      <polygon points={`${-sl},0 0,${-h} ${Lb},${-h} ${Lb + sl},0`} fill="#7b5a3a" />
      {Array.from({ length: baris }, (_, i) => {
        const x = rowX(i), cy = -h - th;
        return (
          <g key={i}>
            <line x1={x} y1={-h} x2={x} y2={cy} stroke="#33691e" strokeWidth={Math.max(2, rC * 0.15)} />
            <circle cx={x} cy={cy} r={Math.max(rC, 3)} fill={FASE[fase].warna} stroke="#1b5e20" strokeWidth={1} />
            {buah && fase === 3 && <Buah x={x} y={cy} r={Math.max(rC, 3)} />}
          </g>
        );
      })}
      <Dim x1={0} y1={y0 + fs * 1.5} x2={Lb} y2={y0 + fs * 1.5} label={`Bedengan ${fmt(Lb)} cm`} fs={fs} />
      <Dim x1={-Lp} y1={11} x2={0} y2={11} label={`parit ${fmt(Lp)}`} fs={fs * 0.85} />
      <Dim x1={Lb} y1={11} x2={Lb + Lp} y2={11} label={`parit ${fmt(Lp)}`} fs={fs * 0.85} />
      <Dim x1={-Lp + fs} y1={-h} x2={-Lp + fs} y2={0} label={`${fmt(h)} cm`} fs={fs * 0.85} />
      {baris > 1 && <Dim x1={rowX(0)} y1={26} x2={rowX(1)} y2={26} label={`antar baris ${fmt(sb)} cm`} fs={fs * 0.85} />}
    </svg>
  );
}

export function DetailBaris({ sim, fase, buah }: { sim: any; fase: number; buah: boolean }) {
  const Lb = sim.lebar_bedeng_cm, sd = sim.jarak_dalam_baris_cm, sb = sim.jarak_antar_baris_cm, baris = sim.baris;
  const K = Math.min(sim.tanaman_per_baris, 5);
  const segW = (K + 1) * sd, fs = Math.max(Lb, segW) / 16;
  const tanamH = baris * sb, y0 = (Lb - tanamH) / 2;
  const r = (Math.min(sd, sb) / 2) * FASE[fase].skala;
  const tepi = y0 + sb / 2;
  return (
    <svg viewBox={`${-fs * 6} ${-fs * 2} ${segW + fs * 11} ${Lb + fs * 6.5}`} style={{ width: "100%", height: "auto", display: "block" }} role="img" aria-label="Detail jarak tanam">
      <defs>
        <pattern id="pola-detail" patternUnits="userSpaceOnUse" width={sd} height={sb}>
          <PlantTop x={sd / 2} y={sb / 2} r={r} fase={fase} buah={buah} />
        </pattern>
      </defs>
      <rect x={0} y={0} width={segW} height={Lb} fill="#7b5a3a" rx={Lb * 0.04} />
      <g transform={`translate(${sd / 2} ${y0})`}><rect width={K * sd} height={tanamH} fill="url(#pola-detail)" /></g>
      <Dim x1={-fs * 3.5} y1={0} x2={-fs * 3.5} y2={Lb} label={`${fmt(Lb)} cm`} fs={fs} />
      {baris > 1 && <Dim x1={-fs * 1.2} y1={y0 + sb / 2} x2={-fs * 1.2} y2={y0 + sb * 1.5} label={`${fmt(sb)} cm`} fs={fs} />}
      <Dim x1={sd} y1={Lb + fs * 1.6} x2={sd * 2} y2={Lb + fs * 1.6} label={`${fmt(sd)} cm`} fs={fs} />
      <Dim x1={segW + fs * 1.5} y1={0} x2={segW + fs * 1.5} y2={tepi} label={`${fmt(tepi)} cm`} fs={fs} />
      <text x={segW + fs * 3} y={tepi / 2} fontSize={fs * 0.8} fill="#37474f" dominantBaseline="middle">tepi</text>
      <text x={sd * 1.5} y={Lb + fs * 3.4} fontSize={fs * 0.8} fill="#37474f" textAnchor="middle">dalam baris</text>
    </svg>
  );
}
