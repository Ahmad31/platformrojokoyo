import asyncio
import math
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Literal, Optional
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import bcrypt
import httpx
import json
import jwt
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import JSON, BigInteger, Column, UniqueConstraint
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, create_engine, select

from .bibit import hitung_bibit
from .engine import analisis
from .master_data import CROPS, JADAM_KALIBRASI_TANAMAN, JADAM_MASTER, PARAMS_DEFAULT, TANAM_DEFAULT

SECRET_KEY = os.getenv("SECRET_KEY", "ganti-ini-di-produksi")  # WAJIB diganti via env
TOKEN_JAM = 12
# Admin = email yang terdaftar di env ADMIN_EMAILS (pisahkan dengan koma)
ADMIN_EMAILS = {e.strip().lower() for e in os.getenv("ADMIN_EMAILS", "").split(",") if e.strip()}
DB_URL = os.getenv("DATABASE_URL", "sqlite:///platformrojokoyo.db")
# AI assistant is optional; Ollama runs locally when available.
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")

engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login")


# ---------- Model database ----------
class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True)
    nama: str
    password_hash: str


class Proyek(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    nama: str
    jenis_tanaman: str
    nama_tanaman: str
    luas_m2: float
    sumber_air: str
    tanggal_mulai: date
    data_lahan: dict = Field(default_factory=dict, sa_column=Column(JSON))
    jadwal_dikonfirmasi: bool = False
    dibuat: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class JadamBatchPusat(SQLModel, table=True):
    """Batch input JADAM di satu gudang pusat per akun pengguna."""
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    jenis: str = Field(index=True)
    resep_key: str = ""
    nama_batch: str = ""
    production_order_id: Optional[int] = Field(default=None, foreign_key="jadamproductionorder.id", unique=True)
    volume_liter: float = Field(gt=0)
    tanggal_produksi: date
    perkiraan_siap: Optional[date] = None
    tanggal_siap: Optional[date] = None
    batas_pakai: Optional[date] = None
    status_mutu: str = "belum_diperiksa"
    kondisi_simpan: str = ""
    catatan: str = ""
    dibuat: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class JadamProductionPolicy(SQLModel, table=True):
    """Parameter stok target dan produksi per input serta varian resep."""
    __table_args__ = (UniqueConstraint("user_id", "jenis", "resep_key"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    jenis: str = Field(index=True)
    resep_key: str = ""
    target_stock_liter: float = Field(default=0, ge=0)
    safety_stock_liter: float = Field(default=0, ge=0)
    batch_size_liter: Optional[float] = Field(default=None, gt=0)
    lead_time_hari: Optional[int] = Field(default=None, ge=0)
    buffer_hari: int = Field(default=1, ge=0)
    horizon_hari: int = Field(default=30, ge=1, le=365)
    aktif: bool = True
    operator_terlatih: bool = False
    sop_kimia_terverifikasi: bool = False
    sds_tersedia: bool = False
    catatan: str = ""


class JadamProductionOrder(SQLModel, table=True):
    """Rencana produksi yang telah dikonfirmasi petani; bukan catatan batch aktual."""
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    jenis: str = Field(index=True)
    resep_key: str = ""
    volume_rencana_liter: float = Field(gt=0)
    jumlah_batch: int = Field(default=1, ge=1)
    tanggal_mulai_rencana: date
    tanggal_target_siap: Optional[date] = None
    status: str = "dikonfirmasi"
    alasan: str = ""
    catatan: str = ""
    dibuat: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Tanaman(SQLModel, table=True):
    """Data master tanaman. Field sisanya disimpan fleksibel sebagai JSON."""
    kunci: str = Field(primary_key=True)
    nama: str
    jenis: str
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))


class JadamMasterConfig(SQLModel, table=True):
    kunci: str = Field(primary_key=True)
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))


class RencanaJadam(SQLModel, table=True):
    """Snapshot rencana JADAM ketika proyek dibuat; tidak berubah saat master tanaman diedit."""
    proyek_id: int = Field(foreign_key="proyek.id", primary_key=True)
    dibuat: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    versi: int = 1
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))


class Parameter(SQLModel, table=True):
    kunci: str = Field(primary_key=True)
    nilai: float
    keterangan: str = ""


# ---------- Skema request/response ----------
class RegisterIn(SQLModel):
    email: str
    nama: str
    password: str = Field(min_length=8, max_length=72)


class UserOut(SQLModel):
    id: int
    email: str
    nama: str
    is_admin: bool = False


class ProyekIn(SQLModel):
    nama: str = Field(min_length=1)
    jenis_tanaman: str
    nama_tanaman: str
    luas_m2: float = Field(gt=0)
    sumber_air: Literal["beli", "milik_sendiri"]
    tanggal_mulai: Optional[date] = None
    data_lahan: dict = Field(default_factory=dict)
    jadwal_dikonfirmasi: bool = False


class RekomendasiProyekIn(SQLModel):
    nama_tanaman: str
    luas_m2: float = Field(gt=0)
    sumber_air: Literal["beli", "milik_sendiri"]
    tanggal_mulai: Optional[date] = None
    data_lahan: dict = Field(default_factory=dict)


class JadamBatchPusatIn(SQLModel):
    jenis: Literal["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"]
    resep_key: str = Field(default="", max_length=100)
    nama_batch: str = Field(default="", max_length=100)
    volume_liter: float = Field(gt=0)
    tanggal_produksi: date
    perkiraan_siap: Optional[date] = None
    tanggal_siap: Optional[date] = None
    batas_pakai: Optional[date] = None
    status_mutu: Literal["belum_diperiksa", "layak", "tidak_layak"] = "belum_diperiksa"
    kondisi_simpan: str = Field(default="", max_length=300)
    catatan: str = Field(default="", max_length=1000)


class JadamBatchPusatUpdateIn(SQLModel):
    status_mutu: Literal["belum_diperiksa", "layak", "tidak_layak"]
    tanggal_siap: Optional[date] = None
    batas_pakai: Optional[date] = None
    kondisi_simpan: str = Field(default="", max_length=300)
    catatan: str = Field(default="", max_length=1000)


class JadamProductionPolicyIn(SQLModel):
    jenis: Literal["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"]
    resep_key: str = Field(default="", max_length=100)
    target_stock_liter: float = Field(default=0, ge=0)
    safety_stock_liter: float = Field(default=0, ge=0)
    batch_size_liter: Optional[float] = Field(default=None, gt=0)
    lead_time_hari: Optional[int] = Field(default=None, ge=0)
    buffer_hari: int = Field(default=1, ge=0)
    horizon_hari: int = Field(default=30, ge=1, le=365)
    aktif: bool = True
    operator_terlatih: bool = False
    sop_kimia_terverifikasi: bool = False
    sds_tersedia: bool = False
    catatan: str = Field(default="", max_length=1000)


class JadamPersiapanInputIn(SQLModel):
    jumlah_rencana_liter: dict = Field(default_factory=dict)
    tanggal_mulai_produksi: dict = Field(default_factory=dict)


class JadamAssistantIn(SQLModel):
    pertanyaan: str = Field(min_length=3, max_length=2000)


class JadamProductionPlanIn(SQLModel):
    jenis: Literal["JMS", "JLF", "JS", "JHS", "JWA"]
    resep_key: str = Field(default="", max_length=100)
    volume_rencana_liter: float = Field(gt=0)
    jumlah_batch: int = Field(default=1, ge=1)
    tanggal_mulai_rencana: date
    tanggal_target_siap: Optional[date] = None
    alasan: str = Field(default="", max_length=1000)
    catatan: str = Field(default="", max_length=1000)


class JadamProductionOrderConfirmIn(SQLModel):
    jenis: Literal["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"]
    resep_key: str = Field(default="", max_length=100)
    volume_rencana_liter: float = Field(gt=0)
    jumlah_batch: int = Field(default=1, ge=1)
    tanggal_mulai_rencana: date
    tanggal_target_siap: Optional[date] = None
    alasan: str = Field(default="", max_length=1000)
    catatan: str = Field(default="", max_length=1000)


# ---------- Util ----------
def get_session():
    with Session(engine) as session:
        yield session


def kunci_tanaman(nama: str) -> str:
    return nama.strip().lower().replace(" ", "_")


def buat_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(hours=TOKEN_JAM)
    return jwt.encode({"sub": str(user_id), "exp": exp}, SECRET_KEY, algorithm="HS256")


def user_aktif(token: str = Depends(oauth2), session: Session = Depends(get_session)) -> User:
    try:
        uid = int(jwt.decode(token, SECRET_KEY, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Token tidak valid atau kedaluwarsa")
    user = session.get(User, uid)
    if not user:
        raise HTTPException(401, "User tidak ditemukan")
    return user


def proyek_milik(session: Session, user: User, proyek_id: int) -> Proyek:
    p = session.get(Proyek, proyek_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Projek tidak ditemukan")
    return p


class Kebutuhan(SQLModel):
    kategori: Literal["pupuk", "pestisida", "lahan"]
    nama: str
    per_ha: float = Field(ge=0)
    satuan: str
    catatan: str = ""


class Langkah(SQLModel):
    hari: int = Field(ge=0)
    fase: str
    tugas: str
    ulang_hari: int = Field(default=0, ge=0)   # 0 = tidak berulang
    sampai_hari: int = Field(default=0, ge=0)  # hari terakhir pengulangan (dari tanggal mulai)


class Limbah(SQLModel):
    limbah: str
    pengolahan: str
    nilai_per_ha: float = Field(default=0, ge=0)


class Tanam(SQLModel):
    metode: Literal["semai", "tebar_langsung"]
    lebar_bedeng_cm: float = Field(gt=0)
    lebar_parit_cm: float = Field(ge=0)
    jarak_dalam_baris_cm: float = Field(gt=0)
    jarak_antar_baris_cm: float = Field(gt=0)
    tepi_bedeng_cm: float = Field(default=10, ge=0)
    persen_tepi_lahan: float = Field(default=5, ge=0, lt=100)
    jalur_ujung_m: float = Field(default=1, ge=0)
    tanaman_per_titik: int = Field(default=1, ge=1)
    cadangan_persen: float = Field(default=10, ge=0)
    persen_hidup_semai: float = Field(default=90, gt=0, le=100)
    daya_kecambah_persen: float = Field(default=85, gt=0, le=100)
    biji_per_gram: float = Field(gt=0)
    sel_per_tray: int = Field(default=105, ge=1)
    tinggi_bedeng_cm: float = Field(default=30, gt=0)
    elastisitas_hasil: float = Field(default=0.6, gt=0, le=1)  # hasil/ha ~ populasi^elastisitas


class TanamanIn(SQLModel):
    kunci: str = ""
    nama: str = Field(min_length=1)
    jenis: str = Field(min_length=1)
    hari_persiapan: int = Field(ge=0)
    hari_ke_panen: int = Field(gt=0)
    durasi_panen: int = Field(ge=0)
    hasil_kg_per_ha: float = Field(gt=0)
    harga_kg: float = Field(gt=0)
    air_m3_per_ha: float = Field(ge=0)
    hok_per_ha: float = Field(ge=0)
    biaya_benih_per_ha: float = Field(ge=0)
    biaya_input_per_ha: float = Field(ge=0)
    kebutuhan: list[Kebutuhan]
    langkah: list[Langkah]
    limbah: list[Limbah]
    pasca_panen: list[str]
    tanam: Optional[Tanam] = None
    susut_persen: float = Field(default=0, ge=0, lt=100)
    biaya_pascapanen_per_kg: float = Field(default=0, ge=0)


def langkah_dict(c: dict) -> list:
    """Ubah tuple langkah master_data (3 atau 5 elemen) menjadi dict."""
    out = []
    for x in c["langkah"]:
        d = {"hari": x[0], "fase": x[1], "tugas": x[2], "ulang_hari": 0, "sampai_hari": 0}
        if len(x) > 3:
            d["ulang_hari"], d["sampai_hari"] = x[3], x[4]
        out.append(d)
    return out


def seed_data():
    """Isi database dari master_data.py hanya jika masih kosong."""
    with Session(engine) as s:
        if not s.exec(select(Tanaman)).first():
            for kunci, c in CROPS.items():
                d = {k: v for k, v in c.items() if k not in ("nama", "jenis")}
                d["langkah"] = langkah_dict(c)
                s.add(Tanaman(kunci=kunci, nama=c["nama"], jenis=c["jenis"], data=d))
        for kunci, c in CROPS.items():  # upgrade master tanaman secara konservatif
            t = s.get(Tanaman, kunci)
            if t:
                data_tanaman_lama = dict(t.data)
                langkah_lama = list(data_tanaman_lama.get("langkah", []))
                if not any("ulang_hari" in l for l in langkah_lama):
                    langkah_lama = langkah_dict(c)

                # Migrasi hanya teks lama yang diketahui keliru; jangan menimpa
                # penyesuaian master lain yang mungkin sudah dibuat administrator.
                langkah_baru_master = langkah_dict(c)
                teks_semai_baru = next(
                    (l["tugas"] for l in langkah_baru_master if l["fase"].lower() == "semai"),
                    None,
                )
                teks_pindah_baru = next(
                    (l["tugas"] for l in langkah_baru_master if l["fase"].lower() == "pindah tanam"),
                    None,
                )
                langkah_hasil = []
                langkah_master_by_key = {
                    (l["fase"].strip().lower(), l["hari"]): l
                    for l in langkah_baru_master
                }
                fase_lama_ke_baru = {
                    "siram jlf 1:20": "evaluasi kebutuhan nutrisi (jlf)",
                    "semprot js + jhs + jwa": "pemantauan hama dan penyakit",
                }
                for langkah in langkah_lama:
                    fase = str(langkah.get("fase", "")).strip().lower()
                    tugas = str(langkah.get("tugas", ""))
                    hari = langkah.get("hari")
                    if fase == "produksi input jadam" and (
                        tugas.startswith("Mulai kultur JMS")
                        or tugas.startswith("Mulai JMS")
                    ):
                        continue

                    fase_baru = fase_lama_ke_baru.get(fase)
                    if fase_baru:
                        pengganti = langkah_master_by_key.get((fase_baru, hari))
                        if pengganti:
                            langkah = {**pengganti}
                        # Aktivitas lama diganti satu tugas pemantauan pada hari acuan.
                        if pengganti:
                            langkah_hasil.append({**pengganti})
                        continue

                    teks_lama_tidak_berlaku = (
                        "JMS encer" in tugas
                        or "JMS 1:20" in tugas
                        or "JLF 1:20" in tugas
                        or "interval 7-10 hari" in tugas
                        or "Lanjutkan JLF tiap 10 hari" in tugas
                    )
                    if teks_lama_tidak_berlaku:
                        pengganti = langkah_master_by_key.get((fase, hari))
                        if pengganti:
                            langkah = {**pengganti}
                    if fase == "semai" and "JMS encer" in tugas and teks_semai_baru:
                        langkah = {**langkah, "tugas": teks_semai_baru}
                    if fase == "pindah tanam" and "JMS encer" in tugas and teks_pindah_baru:
                        langkah = {**langkah, "tugas": teks_pindah_baru}
                    langkah_hasil.append(langkah)

                if langkah_hasil != langkah_lama:
                    data_tanaman_lama["langkah"] = langkah_hasil
                    t.data = data_tanaman_lama
                    s.add(t)

                # Perbarui hanya teks pascapanen lama yang memuat rasio JMS contoh.
                pasca_lama = list(data_tanaman_lama.get("pasca_panen", []))
                pasca_baru = list(c.get("pasca_panen", []))
                pasca_hasil = [
                    pasca_baru[i] if i < len(pasca_baru) and ("JMS 1:20" in str(teks) or "siram JMS" in str(teks).lower()) else teks
                    for i, teks in enumerate(pasca_lama)
                ]
                if pasca_hasil != pasca_lama:
                    data_tanaman_lama["pasca_panen"] = pasca_hasil
                    t.data = data_tanaman_lama
                    s.add(t)
            if t and "tanam" not in t.data:  # upgrade: parameter tanam & bibit
                t.data = {**t.data, "tanam": c["tanam"]}
                s.add(t)
            if t and "susut_persen" not in t.data:  # upgrade: susut & biaya pascapanen
                t.data = {**t.data, "susut_persen": c.get("susut_persen", 0), "biaya_pascapanen_per_kg": c.get("biaya_pascapanen_per_kg", 0)}
                s.add(t)
            if t and "elastisitas_hasil" not in (t.data.get("tanam") or {}):
                t.data = {**t.data, "tanam": {**t.data["tanam"], "elastisitas_hasil": 0.6}}
                s.add(t)
        for kode, profil in JADAM_MASTER.items():
            key = f"input:{kode}"
            if not s.get(JadamMasterConfig, key):
                s.add(JadamMasterConfig(kunci=key, data=profil))
        for kunci, profil in JADAM_KALIBRASI_TANAMAN.items():
            key = f"tanaman:{kunci}"
            row = s.get(JadamMasterConfig, key)
            if not row:
                s.add(JadamMasterConfig(kunci=key, data=profil))
            else:
                # Migrasikan hanya jadwal JMS default lama yang persis cocok;
                # jangan menimpa konfigurasi yang telah disesuaikan admin.
                aplikasi = dict(row.data.get("aplikasi", {}))
                jadwal_lama = aplikasi.get("JMS")
                jadwal_default_lama = {
                    "hari_pertama": 20, "ulang_hari": 0,
                    "hari_terakhir": 20, "mode": "terjadwal",
                }
                jadwal_fase_lama = {
                    "fases": [
                        {"fase": "Persiapan tanah sebelum pindah tanam", "hari_pertama": 20,
                         "ulang_hari": 0, "hari_terakhir": 20, "mode": "terjadwal"},
                        {"fase": "Perlakuan akar bibit (opsional)", "hari_pertama": 30,
                         "ulang_hari": 0, "hari_terakhir": 30, "mode": "berdasarkan_pengamatan"},
                    ]
                }
                jadwal_jlf_lama = {
                    "cabai_rawit": {"hari_pertama": 37, "ulang_hari": 7, "hari_terakhir": 150, "mode": "terjadwal"},
                    "tomat": {"hari_pertama": 37, "ulang_hari": 7, "hari_terakhir": 140, "mode": "terjadwal"},
                    "kangkung": {"hari_pertama": 21, "ulang_hari": 7, "hari_terakhir": 35, "mode": "terjadwal"},
                }
                berubah = False
                if kunci in ("cabai_rawit", "tomat") and jadwal_lama in (jadwal_default_lama, jadwal_fase_lama):
                    aplikasi["JMS"] = profil["aplikasi"]["JMS"]
                    berubah = True
                if aplikasi.get("JLF") == jadwal_jlf_lama.get(kunci):
                    aplikasi["JLF"] = profil["aplikasi"]["JLF"]
                    berubah = True
                if berubah:
                    row.data = {**row.data, "aplikasi": aplikasi}
                    s.add(row)
        for k, (v, ket) in PARAMS_DEFAULT.items():
            if not s.get(Parameter, k):
                s.add(Parameter(kunci=k, nilai=v, keterangan=ket))
        s.commit()


def data_tanaman(data: TanamanIn, lama: Optional[dict] = None) -> dict:
    d = data.model_dump(exclude={"kunci", "nama", "jenis"})
    if d.get("tanam") is None:  # form lama tanpa parameter tanam: pertahankan yang ada
        d["tanam"] = (lama or {}).get("tanam") or TANAM_DEFAULT
    return d


def crop_dict(t: Tanaman) -> dict:
    return {**t.data, "nama": t.nama, "jenis": t.jenis}


def tanaman_out(t: Tanaman) -> dict:
    return {"kunci": t.kunci, **crop_dict(t)}


def params_dict(session: Session) -> dict:
    return {p.kunci: p.nilai for p in session.exec(select(Parameter)).all()}


def admin_aktif(user: User = Depends(user_aktif)) -> User:
    if user.email not in ADMIN_EMAILS:
        raise HTTPException(403, "Hanya admin (atur env ADMIN_EMAILS di server)")
    return user


# ---------- Aplikasi ----------
def migrasi_schema():
    """Tambahkan kolom baru secara kompatibel pada database SQLite lama."""
    with engine.begin() as conn:
        if DB_URL.startswith("sqlite"):
            kolom = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(proyek)").fetchall()}
            if "data_lahan" not in kolom:
                conn.exec_driver_sql("ALTER TABLE proyek ADD COLUMN data_lahan JSON NOT NULL DEFAULT '{}'")
            if "jadwal_dikonfirmasi" not in kolom:
                conn.exec_driver_sql("ALTER TABLE proyek ADD COLUMN jadwal_dikonfirmasi BOOLEAN NOT NULL DEFAULT 0")

            # Hubungkan biaya aktual lama ke item anggaran tanpa mengubah riwayat.
            tabel_biaya = conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='biayaaktual'"
            ).fetchone()
            if tabel_biaya:
                kolom_biaya = {
                    row[1] for row in conn.exec_driver_sql("PRAGMA table_info(biayaaktual)").fetchall()
                }
                if "anggaran_id" not in kolom_biaya:
                    conn.exec_driver_sql(
                        "ALTER TABLE biayaaktual ADD COLUMN anggaran_id INTEGER "
                        "REFERENCES anggaranproyek(id)"
                    )
                conn.exec_driver_sql(
                    "CREATE INDEX IF NOT EXISTS ix_biayaaktual_anggaran_id ON biayaaktual(anggaran_id)"
                )

            # Upgrade tabel gudang pusat yang mungkin sudah dibuat oleh versi awal.
            tabel_batch = conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='jadambatchpusat'"
            ).fetchone()
            if tabel_batch:
                kolom_batch = {
                    row[1] for row in conn.exec_driver_sql("PRAGMA table_info(jadambatchpusat)").fetchall()
                }
                if "production_order_id" not in kolom_batch:
                    conn.exec_driver_sql(
                        "ALTER TABLE jadambatchpusat ADD COLUMN production_order_id "
                        "INTEGER REFERENCES jadamproductionorder(id)"
                    )
                conn.exec_driver_sql(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_jadambatchpusat_production_order_id "
                    "ON jadambatchpusat(production_order_id) WHERE production_order_id IS NOT NULL"
                )


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    migrasi_schema()
    seed_data()
    tasks = []
    if TELEGRAM_TOKEN:  # bot hanya aktif jika token diatur
        tasks = [asyncio.create_task(telegram_poll()), asyncio.create_task(penjadwal())]
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="Platform Rojokoyo API", version="0.1.0", lifespan=lifespan)


@app.post("/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterIn, session: Session = Depends(get_session)):
    email = data.email.strip().lower()
    if session.exec(select(User).where(User.email == email)).first():
        raise HTTPException(409, "Email sudah terdaftar")
    hashed = bcrypt.hashpw(data.password.encode(), bcrypt.gensalt()).decode()
    user = User(email=email, nama=data.nama.strip(), password_hash=hashed)
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@app.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == form.username.strip().lower())).first()
    if not user or not bcrypt.checkpw(form.password.encode(), user.password_hash.encode()):
        raise HTTPException(401, "Email atau password salah")
    return {"access_token": buat_token(user.id), "token_type": "bearer"}


@app.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(user_aktif)):
    return UserOut(id=user.id, email=user.email, nama=user.nama, is_admin=user.email in ADMIN_EMAILS)


@app.get("/master/tanaman")
def daftar_tanaman(session: Session = Depends(get_session)):
    return [{"kunci": t.kunci, "nama": t.nama, "jenis": t.jenis} for t in session.exec(select(Tanaman)).all()]


def susun_rekomendasi_jadwal(crop: dict, tanggal_mulai: date) -> dict:
    """Susun tanggal semai/tanam dari master tanaman; petani tidak perlu menghitungnya."""
    metode = (crop.get("tanam") or {}).get("metode", "semai")
    langkah = crop.get("langkah", [])
    def fase_dan_hari(langkah_item):
        if isinstance(langkah_item, dict):
            return str(langkah_item.get("fase", "")), int(langkah_item.get("hari", 0))
        if isinstance(langkah_item, (list, tuple)) and len(langkah_item) >= 2:
            return str(langkah_item[1]), int(langkah_item[0])
        return "", 0
    langkah_semai = next(
        (x for x in langkah if fase_dan_hari(x)[0].strip().lower() == "semai"),
        None,
    )
    hari_persiapan = int(crop.get("hari_persiapan", 0))
    tanggal_tanam = tanggal_mulai + timedelta(days=hari_persiapan)
    tanggal_semai = (
        tanggal_mulai + timedelta(days=fase_dan_hari(langkah_semai)[1])
        if metode == "semai" and langkah_semai else None
    )
    tanggal_panen = tanggal_tanam + timedelta(days=int(crop.get("hari_ke_panen", 0)))
    tanggal_panen_selesai = tanggal_panen + timedelta(days=int(crop.get("durasi_panen", 0)))
    return {
        "tanggal_mulai_persiapan": tanggal_mulai.isoformat(),
        "tanggal_semai": tanggal_semai.isoformat() if tanggal_semai else None,
        "tanggal_tanam": tanggal_tanam.isoformat(),
        "tanggal_pindah_tanam": tanggal_tanam.isoformat() if metode == "semai" else None,
        "tanggal_panen_perdana": tanggal_panen.isoformat(),
        "tanggal_panen_selesai": tanggal_panen_selesai.isoformat(),
        "metode_tanam": metode,
        "hari_persiapan": hari_persiapan,
        "dasar": "Data master umur dan tahapan tanaman. Tanggal merupakan estimasi awal dan perlu dikonfirmasi berdasarkan kondisi bibit, cuaca, dan kesiapan lahan.",
    }


def analisis_kelengkapan_lahan(data_lahan: dict, sumber_air: str) -> dict:
    """Menilai kelengkapan informasi, bukan mendiagnosis tanah tanpa pengujian."""
    label = {
        "lokasi": "Lokasi lahan",
        "jenis_tanah": "Jenis/tekstur tanah",
        "drainase": "Kondisi drainase",
        "ph_tanah": "pH tanah hasil pengukuran",
        "riwayat_tanaman": "Riwayat tanaman sebelumnya",
    }
    tersedia = ["Sumber air"] if sumber_air else []
    kurang = []
    for key, nama in label.items():
        nilai = data_lahan.get(key)
        if nilai not in (None, "", []):
            tersedia.append(nama)
        else:
            kurang.append(nama)
    return {
        "status": "data_awal_lengkap" if not kurang else "data_awal",
        "data_tersedia": tersedia,
        "data_opsional_belum_tersedia": kurang,
        "catatan": "Informasi ini membantu kalibrasi rekomendasi. Rojo Koyo tidak menyimpulkan pH, kesuburan, atau diagnosis tanah tanpa pengukuran/pengujian yang sesuai.",
    }


@app.post("/proyek/rekomendasi")
def rekomendasi_proyek(data: RekomendasiProyekIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    tanaman = session.get(Tanaman, kunci_tanaman(data.nama_tanaman))
    if not tanaman:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    mulai = data.tanggal_mulai or datetime.now(ZoneInfo("Asia/Jakarta")).date()
    crop = crop_dict(tanaman)
    jadwal = susun_rekomendasi_jadwal(crop, mulai)
    profil, kalibrasi = konfigurasi_jadam(session)
    proyek_sementara = SimpleNamespace(
        nama="Pratinjau rekomendasi",
        nama_tanaman=tanaman.kunci,
        luas_m2=data.luas_m2,
        tanggal_mulai=mulai,
    )
    rencana_jadam = buat_rencana_jadam(proyek_sementara, crop, profil, kalibrasi)
    batch_pusat = session.exec(
        select(JadamBatchPusat).where(JadamBatchPusat.user_id == user.id)
    ).all()
    hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    stok_siap = {}
    for batch in batch_pusat:
        layak = (
            batch.status_mutu == "layak"
            and batch.tanggal_siap is not None
            and batch.tanggal_siap <= hari_ini
            and (batch.batas_pakai is None or batch.batas_pakai >= hari_ini)
        )
        if layak:
            stok_siap[batch.jenis] = round(stok_siap.get(batch.jenis, 0) + batch.volume_liter, 3)
    pasokan = []
    for item in rencana_jadam.get("input", []):
        kebutuhan = item.get("total_konsentrat_terjadwal_liter")
        tersedia = stok_siap.get(item["kode"], 0.0)
        pasokan.append({
            "kode": item["kode"],
            "kebutuhan_siklus_liter": kebutuhan,
            "stok_pusat_siap_liter": round(tersedia, 3),
            "kekurangan_terhitung_liter": round(max(0, kebutuhan - tersedia), 3) if kebutuhan is not None else None,
            "status": "perlu_dihitung" if kebutuhan is None else ("stok_mencukupi" if tersedia >= kebutuhan else "perlu_produksi"),
            "catatan": "Kebutuhan belum dapat dihitung karena aturan aplikasi/kalibrasi masih kondisional atau belum tervalidasi." if kebutuhan is None else "Perbandingan kebutuhan siklus proyek dengan stok siap pakai di gudang pusat; belum memperhitungkan alokasi proyek lain.",
        })
    jadwal_persiapan_jadam = {
        "input": "JMS",
        "tujuan": "Evaluasi soil foundation sebelum penanaman/pindah tanam",
        "anchor": "tanggal_pindah_tanam" if jadwal["metode_tanam"] == "semai" else "tanggal_tanam",
        "jumlah_aplikasi_referensi_min": 3 if jadwal["metode_tanam"] == "semai" else None,
        "jumlah_aplikasi_referensi_max": 4 if jadwal["metode_tanam"] == "semai" else None,
        "tanggal_aplikasi": [],
        "status": "perlu_kalibrasi_interval_per_tanaman",
        "catatan": (
            "Referensi JADAM menyebut soil foundation dilakukan beberapa kali sebelum pindah tanam, tetapi interval kalender dan volume harus dikonfigurasi per tanaman serta divalidasi lokal. Sistem tidak menganggap jeda 2-3 hari sebagai aturan universal."
            if jadwal["metode_tanam"] == "semai"
            else "Tanaman ini menggunakan tanam langsung. Waktu dan jumlah aplikasi soil foundation perlu ditetapkan dalam aturan khusus tanaman; jangan menyalin jadwal pindah tanam."
        ),
    }
    return {
        "tanaman": {"kunci": tanaman.kunci, "nama": tanaman.nama, "jenis": tanaman.jenis},
        "jadwal": jadwal,
        "jadwal_persiapan_jadam": jadwal_persiapan_jadam,
        "analisis_lahan": analisis_kelengkapan_lahan(data.data_lahan, data.sumber_air),
        "rencana_jadam": rencana_jadam,
        "pasokan_gudang_pusat": pasokan,
        "catatan": "Rekomendasi awal berbasis data master tanaman dan informasi yang diberikan. Sistem belum menggunakan prakiraan cuaca mikro atau hasil uji laboratorium lahan.",
    }


def konfigurasi_jadam(session: Session) -> tuple[dict, dict]:
    profil = dict(JADAM_MASTER)
    kalibrasi = dict(JADAM_KALIBRASI_TANAMAN)
    for row in session.exec(select(JadamMasterConfig)).all():
        if row.kunci.startswith("input:"):
            profil[row.kunci.split(":", 1)[1]] = row.data
        elif row.kunci.startswith("tanaman:"):
            kalibrasi[row.kunci.split(":", 1)[1]] = row.data
    return profil, kalibrasi



# Acuan program tanah JADAM dari buku JADAM Organic Farming (Youngsang Cho, 2016),
# bab Soil Management, hlm. 214-217. Angka per 0,33 ha (3.300 m2).
# Ini adalah takaran satu paket program, bukan total musim atau dosis semprot daun.
JADAM_PROGRAM_DASAR = {
    "sumber": "JADAM Organic Farming, Youngsang Cho (2016), hlm. 214-217, program Soil Foundation Builder dan Basic Additional Fertilizer.",
    "sumber_url": "https://en.jadam.kr/",
    "luas_acuan_m2": 3300,
    "program": [
        {
            "kode": "soil_foundation", "nama": "Soil Foundation Builder",
            "fase": "Persiapan tanah sebelum tanam/pindah tanam",
            "jumlah_aplikasi_min": 3, "jumlah_aplikasi_default": 3, "jumlah_aplikasi_max": 4,
            "frekuensi_status": "pilihan_pengguna_dalam_rentang_referensi",
            "input_per_program": [
                {"kode": "JMS", "jumlah": 500, "satuan": "liter"},
                {"kode": "garam_laut", "jumlah": 1.5, "satuan": "kg"},
                {"kode": "phyllite_solution", "jumlah": 60, "satuan": "liter"},
                {"kode": "GC_JLF", "jumlah": 60, "satuan": "liter"}
            ],
            "catatan": "Program soil foundation sebelum pindah tanam dan menjelang pembungaan; referensi menyebut pengulangan 3-4 kali sebelum pindah tanam/pembungaan. Terapkan hanya bila sesuai metode dan kondisi tanaman."
        },
        {
            "kode": "basic_additional", "nama": "Basic Additional Fertilizer",
            "fase": "Pemeliharaan selama pertumbuhan",
            "jumlah_aplikasi_min": 1, "jumlah_aplikasi_default": None, "jumlah_aplikasi_max": None,
            "frekuensi_status": "total_mengikuti_catatan_aplikasi_aktual",
            "input_per_program": [
                {"kode": "JMS", "jumlah": 500, "satuan": "liter"},
                {"kode": "air_laut_atau_garam", "jumlah": 60, "satuan": "liter air laut atau 1.5 kg garam laut"},
                {"kode": "phyllite_solution", "jumlah": 60, "satuan": "liter"},
                {"kode": "GC_JLF", "jumlah": 30, "satuan": "liter"}
            ],
            "catatan": "Referensi menyatakan digunakan berlanjut selama pertumbuhan, tetapi tidak menetapkan satu frekuensi universal untuk semua tanaman. Pengguna harus mengisi jumlah aplikasi/frekuensi sesuai rencana budidaya."
        }
    ],
    "catatan_skala": "Jumlah dihitung proporsional terhadap luas proyek. Validasi metode aplikasi, kondisi tanah, tanaman, dan volume air setempat tetap diperlukan."
}


def hitung_program_dasar_jadam(luas_m2: float, frekuensi: Optional[dict] = None) -> dict:
    """Skalakan angka referensi JADAM; jangan meminta frekuensi yang tidak ditetapkan referensi."""
    faktor = float(luas_m2) / JADAM_PROGRAM_DASAR["luas_acuan_m2"]
    frekuensi = frekuensi or {}
    hasil_program = []
    for program in JADAM_PROGRAM_DASAR["program"]:
        jumlah = frekuensi.get(program["kode"], program["jumlah_aplikasi_default"])
        if jumlah is not None:
            jumlah = max(int(program["jumlah_aplikasi_min"]), int(jumlah))
            if program["jumlah_aplikasi_max"] is not None:
                jumlah = min(jumlah, int(program["jumlah_aplikasi_max"]))
        inputs = []
        for item in program["input_per_program"]:
            per_aplikasi = round(float(item["jumlah"]) * faktor, 3)
            total = round(per_aplikasi * jumlah, 3) if jumlah is not None else None
            inputs.append({
                **item, "per_aplikasi": per_aplikasi, "total_siklus": total,
                "total_siklus_min": round(per_aplikasi * int(program["jumlah_aplikasi_min"]), 3)
                    if program["jumlah_aplikasi_max"] is not None else None,
                "total_siklus_max": round(per_aplikasi * int(program["jumlah_aplikasi_max"]), 3)
                    if program["jumlah_aplikasi_max"] is not None else None,
            })
        hasil_program.append({
            "kode": program["kode"], "nama": program["nama"], "fase": program["fase"],
            "jumlah_aplikasi": jumlah, "jumlah_aplikasi_min": program["jumlah_aplikasi_min"],
            "jumlah_aplikasi_default": program["jumlah_aplikasi_default"],
            "jumlah_aplikasi_max": program["jumlah_aplikasi_max"],
            "frekuensi_status": program["frekuensi_status"], "input": inputs, "catatan": program["catatan"]
        })
    return {
        "luas_acuan_m2": JADAM_PROGRAM_DASAR["luas_acuan_m2"], "luas_proyek_m2": luas_m2,
        "faktor_skala": round(faktor, 6), "sumber": JADAM_PROGRAM_DASAR["sumber"],
        "sumber_url": JADAM_PROGRAM_DASAR["sumber_url"], "catatan_skala": JADAM_PROGRAM_DASAR["catatan_skala"],
        "program": hasil_program,
        "rumus": "Kebutuhan per aplikasi = angka referensi × (luas proyek / 3.300 m²). Soil Foundation menampilkan rentang 3–4 aplikasi; Basic Additional dihitung per aplikasi dan totalnya mengikuti catatan aplikasi aktual."
    }

def hitung_estimasi_referensi_jadam(luas_m2: float, frekuensi_daun: Optional[dict] = None) -> dict:
    """Estimasi referensi foliar; volume semprot adalah asumsi cakupan buku dan dapat dikalibrasi."""
    frekuensi_daun = frekuensi_daun or {}
    volume_larutan = float(luas_m2) * 500 / 3300
    acuan = {
        "JMS": {"min": 10, "max": 20, "status": "opsional", "catatan": "Semprotan daun; terpisah dari JMS program tanah."},
        "JS": {"min": 0.5, "max": 2, "status": "berdasarkan_pengamatan", "catatan": "Pilih hanya setelah identifikasi sasaran dan uji skala kecil."},
        "JHS": {"min": 3, "max": 20, "status": "berdasarkan_pengamatan", "catatan": "Pilih varian herbal dan sasaran sebelum aplikasi."},
        "JWA": {"min": 3, "max": 15, "status": "pendamping_aplikasi", "catatan": "Hanya bila diperlukan dan kompatibel; untuk campuran JMS foliar, acuan khusus 3 L/500 L."},
    }
    hasil = []
    for kode, item in acuan.items():
        jumlah = max(0, int(frekuensi_daun.get(kode, 0) or 0))
        per_aplikasi_min = round(volume_larutan * item["min"] / 500, 3)
        per_aplikasi_max = round(volume_larutan * item["max"] / 500, 3)
        hasil.append({
            "kode": kode, "per_aplikasi_min_liter": per_aplikasi_min,
            "per_aplikasi_max_liter": per_aplikasi_max,
            "jumlah_aplikasi": jumlah,
            "total_siklus_min_liter": round(per_aplikasi_min * jumlah, 3) if jumlah else None,
            "total_siklus_max_liter": round(per_aplikasi_max * jumlah, 3) if jumlah else None,
            "status": item["status"], "catatan": item["catatan"],
        })
    jwa_jms = round(volume_larutan * 3 / 500, 3)
    return {
        "luas_proyek_m2": luas_m2, "volume_larutan_asumsi_liter": round(volume_larutan, 3),
        "cakupan_acuan_m2_per_500_liter": 3300, "frekuensi": frekuensi_daun,
        "input": hasil, "jwa_khusus_jms_foliar_liter": jwa_jms,
        "sumber": "JADAM Organic Farming, Youngsang Cho (2016), hlm. 300-301; cakupan semprot sekitar 0,33 ha pada hlm. 247-249.",
        "catatan": "Cakupan 500 L/3.300 m² hanya asumsi awal. Sesuaikan volume larutan dengan tajuk, jarak tanam, alat, dan kalibrasi lapangan. Rentang konsentrasi bukan dosis wajib."
    }


def buat_rencana_jadam(p: Proyek, crop: dict, profil_master: Optional[dict] = None, kalibrasi_master: Optional[dict] = None) -> dict:
    """Prediksi kebutuhan JADAM dari kalibrasi per input/fase; nilai yang belum tervalidasi tidak ditebak."""
    profil_master = profil_master or JADAM_MASTER
    kalibrasi_master = kalibrasi_master or JADAM_KALIBRASI_TANAMAN
    ha = p.luas_m2 / 10_000
    kalibrasi = kalibrasi_master.get(p.nama_tanaman, {})
    volume_ha_global = kalibrasi.get("volume_larutan_liter_per_ha")
    daftar = []

    for kode, profil in profil_master.items():
        event_master = kalibrasi.get("aplikasi", {}).get(kode)
        if not event_master:
            # Semua lima input tampil dalam rencana persiapan. Tanpa fase tanaman,
            # input hanya menjadi item kesiapan berbasis keputusan operator, bukan aplikasi terjadwal.
            event_master = {"hari_pertama": 0, "ulang_hari": 0, "hari_terakhir": 0, "mode": "berdasarkan_pengamatan"}
        fase_events = event_master.get("fases") if isinstance(event_master, dict) else None
        if not isinstance(fase_events, list) or not fase_events:
            fase_events = [event_master]

        rasio = profil.get("rasio_konsentrat_air") or {}
        bagian_konsentrat = rasio.get("bagian_konsentrat")
        bagian_air = rasio.get("bagian_air")
        rasio_valid = (
            bagian_konsentrat is not None and bagian_air is not None
            and rasio.get("status") == "tervalidasi"
            and float(bagian_konsentrat) + float(bagian_air) > 0
        )
        fraksi_konsentrat = (
            float(bagian_konsentrat) / (float(bagian_konsentrat) + float(bagian_air))
            if rasio_valid else None
        )

        detail_fase = []
        total_larutan = 0.0
        total_konsentrat = 0.0
        jumlah_aplikasi_total = 0
        ada_jadwal_terjadwal = False
        semua_volume_terkalibrasi = True
        semua_konsentrat_terhitung = True
        tanggal_produksi_awal = None
        tanggal_produksi_akhir = None
        tanggal_penggunaan_pertama = None
        tanggal_penggunaan_terakhir = None
        mode_list = []

        for index, event in enumerate(fase_events):
            mode = event.get("mode", "terjadwal")
            if mode not in ("terjadwal", "berdasarkan_pengamatan", "pendamping_aplikasi"):
                mode = "terjadwal"
            mode_list.append(mode)
            kondisional = mode == "berdasarkan_pengamatan"
            pendamping = mode == "pendamping_aplikasi"
            fase = str(event.get("fase") or event.get("nama_fase") or f"Fase {index + 1}")
            first_day = int(event.get("hari_pertama", 0))
            interval = int(event.get("ulang_hari", 0))
            last_day = int(event.get("hari_terakhir", first_day))

            if kondisional or pendamping:
                jumlah_aplikasi = None
            elif interval > 0 and last_day >= first_day:
                jumlah_aplikasi = ((last_day - first_day) // interval) + 1
            else:
                jumlah_aplikasi = 1

            volume_ha_event = event.get("volume_larutan_liter_per_ha", volume_ha_global)
            volume_per_aplikasi = round(float(volume_ha_event) * ha, 3) if volume_ha_event is not None else None
            konsentrat_per_aplikasi = (
                round(volume_per_aplikasi * fraksi_konsentrat, 3)
                if volume_per_aplikasi is not None and fraksi_konsentrat is not None
                and not kondisional and not pendamping else None
            )
            total_larutan_event = (
                round(volume_per_aplikasi * jumlah_aplikasi, 3)
                if volume_per_aplikasi is not None and jumlah_aplikasi is not None else None
            )
            total_konsentrat_event = (
                round(konsentrat_per_aplikasi * jumlah_aplikasi, 3)
                if konsentrat_per_aplikasi is not None and jumlah_aplikasi is not None else None
            )

            tanggal_penggunaan = p.tanggal_mulai + timedelta(days=first_day)
            tanggal_akhir = p.tanggal_mulai + timedelta(days=last_day)
            lead_min = profil.get("waktu_proses_hari_min")
            lead_max = profil.get("waktu_proses_hari_max")
            # Tanggal tinjau untuk semua mode; mode kondisional hanya pengingat,
            # bukan perintah membuat atau mengaplikasikan input.
            tanggal_tinjau = (
                tanggal_penggunaan - timedelta(days=int(lead_max))
                if lead_max is not None else tanggal_penggunaan
            )
            mulai_produksi = (
                tanggal_tinjau
                if lead_max is not None and not kondisional and not pendamping else None
            )
            batas_mulai_produksi = (
                tanggal_penggunaan - timedelta(days=int(lead_min))
                if lead_min is not None and not kondisional and not pendamping else None
            )

            if mode == "terjadwal":
                ada_jadwal_terjadwal = True
                jumlah_aplikasi_total += int(jumlah_aplikasi or 0)
                if volume_per_aplikasi is None:
                    semua_volume_terkalibrasi = False
                else:
                    total_larutan += total_larutan_event or 0.0
                if total_konsentrat_event is None:
                    semua_konsentrat_terhitung = False
                else:
                    total_konsentrat += total_konsentrat_event
                if tanggal_penggunaan_pertama is None or tanggal_penggunaan.isoformat() < tanggal_penggunaan_pertama:
                    tanggal_penggunaan_pertama = tanggal_penggunaan.isoformat()
                if tanggal_penggunaan_terakhir is None or tanggal_akhir.isoformat() > tanggal_penggunaan_terakhir:
                    tanggal_penggunaan_terakhir = tanggal_akhir.isoformat()
                if mulai_produksi:
                    if tanggal_produksi_awal is None or mulai_produksi < date.fromisoformat(tanggal_produksi_awal):
                        tanggal_produksi_awal = mulai_produksi.isoformat()
                if batas_mulai_produksi:
                    if tanggal_produksi_akhir is None or batas_mulai_produksi < date.fromisoformat(tanggal_produksi_akhir):
                        tanggal_produksi_akhir = batas_mulai_produksi.isoformat()

            detail_fase.append({
                "fase": fase,
                "mode": mode,
                "hari_pertama": first_day,
                "hari_terakhir": last_day,
                "interval_hari": interval or None,
                "jumlah_aplikasi_terjadwal": jumlah_aplikasi,
                "volume_larutan_liter_per_ha": volume_ha_event,
                "volume_larutan_per_aplikasi_liter": volume_per_aplikasi,
                "total_larutan_liter": total_larutan_event,
                "konsentrat_per_aplikasi_liter": konsentrat_per_aplikasi,
                "total_konsentrat_liter": total_konsentrat_event,
                "status_kalibrasi_volume": "terkalibrasi" if volume_ha_event is not None else "belum_terkalibrasi",
                "tanggal_penggunaan_pertama": tanggal_penggunaan.isoformat(),
                "tanggal_penggunaan_terakhir": tanggal_akhir.isoformat(),
                "tanggal_tinjau_kesiapan": tanggal_tinjau.isoformat(),
                "tanggal_mulai_produksi": mulai_produksi.isoformat() if mulai_produksi else None,
                "tanggal_mulai_produksi_terakhir": batas_mulai_produksi.isoformat() if batas_mulai_produksi else None,
            })

        total_larutan_final = round(total_larutan, 3) if ada_jadwal_terjadwal and semua_volume_terkalibrasi else None
        total_konsentrat_final = round(total_konsentrat, 3) if ada_jadwal_terjadwal and semua_konsentrat_terhitung else None
        konsentrat_per_aplikasi = next(
            (x["konsentrat_per_aplikasi_liter"] for x in detail_fase if x["konsentrat_per_aplikasi_liter"] is not None),
            None,
        )
        volume_per_aplikasi = next(
            (x["volume_larutan_per_aplikasi_liter"] for x in detail_fase if x["mode"] == "terjadwal"),
            None,
        )

        batch_acuan = profil.get("batch_acuan_liter")
        skala_resep = (
            total_konsentrat_final / float(batch_acuan)
            if total_konsentrat_final is not None and batch_acuan is not None and float(batch_acuan) > 0 else None
        )
        jumlah_batch_penuh = (
            math.ceil(total_konsentrat_final / float(batch_acuan))
            if total_konsentrat_final is not None and total_konsentrat_final > 0
            and batch_acuan is not None and float(batch_acuan) > 0 else None
        )
        volume_produksi_batch_penuh = (
            round(jumlah_batch_penuh * float(batch_acuan), 3) if jumlah_batch_penuh is not None else None
        )
        potensi_sisa_batch = (
            round(volume_produksi_batch_penuh - total_konsentrat_final, 3)
            if volume_produksi_batch_penuh is not None else None
        )
        bahan_batch_penuh = (
            [
                {"bahan": bahan["bahan"], "jumlah": round(float(bahan["jumlah"]) * jumlah_batch_penuh, 3), "satuan": bahan["satuan"]}
                for bahan in profil.get("bahan_resep", [])
            ] if jumlah_batch_penuh is not None else None
        )
        bahan_produksi_estimasi = (
            [
                {"bahan": bahan["bahan"], "jumlah": round(float(bahan["jumlah"]) * skala_resep, 3), "satuan": bahan["satuan"]}
                for bahan in profil.get("bahan_resep", [])
            ] if skala_resep is not None else None
        )

        if not ada_jadwal_terjadwal and "berdasarkan_pengamatan" in mode_list:
            status = "kondisional"
            instruksi = "Tidak dijadwalkan otomatis. Catat organisme/gejala dan keputusan setelah pemantauan; uji skala kecil sebelum aplikasi luas."
        elif not ada_jadwal_terjadwal and "pendamping_aplikasi" in mode_list:
            status = "pendamping_kondisional"
            instruksi = "Hanya dihitung saat larutan pasangan benar-benar digunakan; bukan input mandiri."
        elif total_konsentrat_final is not None:
            status = "siap_dihitung"
            instruksi = "Kuantitas dihitung dari kalibrasi volume dan rasio berstatus tervalidasi. Tinjau hasil pada tiap fase."
        else:
            status = "direncanakan_belum_terkalibrasi"
            instruksi = "Jadwal tersedia, tetapi kebutuhan kuantitatif menunggu kalibrasi volume aplikasi dan rasio pengenceran tervalidasi."

        daftar.append({
            "kode": kode,
            "nama": profil["nama"],
            "fungsi": profil["fungsi"],
            "proses": profil.get("proses"),
            "kategori": profil["kategori"],
            "mode": mode_list[0] if len(set(mode_list)) == 1 else "multi_fase",
            "status_rencana": status,
            "luas_ha": round(ha, 6),
            "jumlah_aplikasi_terjadwal": jumlah_aplikasi_total if ada_jadwal_terjadwal else None,
            "hari_penggunaan_pertama": min((x["hari_pertama"] for x in fase_events), default=0),
            "tanggal_penggunaan_pertama": tanggal_penggunaan_pertama,
            "tanggal_penggunaan_terakhir": tanggal_penggunaan_terakhir,
            "interval_hari": None,
            "tanggal_mulai_produksi": tanggal_produksi_awal,
            "tanggal_mulai_produksi_terakhir": tanggal_produksi_akhir,
            "lead_time_proses_hari_min": profil.get("waktu_proses_hari_min"),
            "lead_time_proses_hari_max": profil.get("waktu_proses_hari_max"),
            "volume_larutan_per_aplikasi_liter": volume_per_aplikasi,
            "volume_larutan_liter_per_ha": volume_ha_global,
            "status_kalibrasi_volume": "terkalibrasi_per_fase" if semua_volume_terkalibrasi and ada_jadwal_terjadwal else "belum_terkalibrasi",
            "rasio_konsentrat_air": rasio,
            "konsentrat_per_aplikasi_liter": konsentrat_per_aplikasi,
            "total_konsentrat_terjadwal_liter": total_konsentrat_final,
            "estimasi_total_larutan_liter": total_larutan_final,
            "batch_acuan_liter": batch_acuan,
            "skala_resep": round(skala_resep, 5) if skala_resep is not None else None,
            "jumlah_batch_penuh": jumlah_batch_penuh,
            "volume_produksi_batch_penuh_liter": volume_produksi_batch_penuh,
            "potensi_sisa_batch_liter": potensi_sisa_batch,
            "bahan_batch_penuh": bahan_batch_penuh,
            "bahan_produksi_estimasi": bahan_produksi_estimasi,
            "bahan_resep": profil.get("bahan_resep", []),
            "status_resep": profil.get("status_resep"),
            "waktu_proses_hari_min": profil.get("waktu_proses_hari_min"),
            "waktu_proses_hari_max": profil.get("waktu_proses_hari_max"),
            "umur_simpan_hari": profil.get("umur_simpan_hari"),
            "indikator_kesiapan": profil.get("indikator_kesiapan", []),
            "penyimpanan": profil.get("penyimpanan"),
            "apd": profil.get("apd"),
            "sumber_referensi": profil.get("sumber_referensi", []),
            "detail_fase": detail_fase,
            "cakupan_estimasi": "seluruh_periode_budidaya",
            "jumlah_fase_dianalisis": len(detail_fase),
            "instruksi": instruksi,
        })

    program_dasar = hitung_program_dasar_jadam(p.luas_m2)
    return {
        "versi_kalkulasi_jadam": 2,
        "proyek": {"nama": p.nama, "luas_m2": p.luas_m2, "luas_ha": round(ha, 6), "tanaman": crop.get("nama"), "tanggal_mulai": p.tanggal_mulai.isoformat()},
        "program_dasar_jadam": program_dasar,
        "estimasi_referensi_jadam": hitung_estimasi_referensi_jadam(p.luas_m2),
        "kalibrasi": {
            "volume_larutan_liter_per_ha": volume_ha_global,
            "status": "terkalibrasi" if volume_ha_global is not None else "terkalibrasi_per_fase" if any(
                event.get("volume_larutan_liter_per_ha") is not None
                for item in kalibrasi.get("aplikasi", {}).values()
                for event in (item.get("fases", []) if isinstance(item, dict) and isinstance(item.get("fases"), list) else [item])
                if isinstance(event, dict)
            ) else "belum_terkalibrasi",
            "panduan": kalibrasi.get("metode_kalibrasi", "Kalibrasi alat dan metode aplikasi pada area ukur sebelum menghitung volume."),
        },
        "dasar_perhitungan": "Luas proyek dikonversi ke hektare. Volume larutan dihitung per fase dari hasil kalibrasi L/ha; konsentrat hanya dihitung bila rasio input berstatus tervalidasi. Fase kondisional tidak dipaksakan menjadi jadwal otomatis.",
        "input": daftar,
        "peringatan": [
            "Angka kebutuhan adalah estimasi per proyek berdasarkan data kalibrasi; hasil aktual dapat berubah menurut tajuk, alat, cuaca, dan cara aplikasi.",
            "Fase yang belum memiliki volume L/ha atau rasio tervalidasi tidak diberi angka kebutuhan konsentrat.",
            "JS dan JHS tetap berdasarkan pengamatan; JWA hanya dihitung saat benar-benar menjadi pendamping aplikasi.",
            "Bahan resep dan jumlah batch adalah estimasi kebutuhan produksi, bukan instruksi pencampuran. Ikuti SOP dan APD, terutama untuk bahan korosif.",
            "Tanggal siap dan batas pakai batch harus ditetapkan melalui pemeriksaan mutu dan SOP penyimpanan.",
        ],
    }

def pastikan_rencana_jadam(session: Session, p: Proyek, crop: dict) -> dict:
    row = session.get(RencanaJadam, p.id)
    if row and "kalibrasi" in row.data and "peringatan" in row.data:
        # Migrasi ringan kalkulator program dasar: snapshot lama tetap dipertahankan,
        # tetapi bagian hasil hitung yang formatnya berubah diperbarui secara deterministik.
        versi_kalkulasi = int(row.data.get("versi_kalkulasi_jadam", 1))
        if versi_kalkulasi < 2 or "program_dasar_jadam" not in row.data:
            row.data = {
                **row.data,
                "program_dasar_jadam": hitung_program_dasar_jadam(p.luas_m2),
                "estimasi_referensi_jadam": row.data.get("estimasi_referensi_jadam")
                    or hitung_estimasi_referensi_jadam(p.luas_m2),
                "versi_kalkulasi_jadam": 2,
            }
            session.add(row)
            session.commit()
        elif "estimasi_referensi_jadam" not in row.data:
            row.data = {**row.data, "estimasi_referensi_jadam": hitung_estimasi_referensi_jadam(p.luas_m2)}
            session.add(row)
            session.commit()
        return row.data
    profil, kalibrasi = konfigurasi_jadam(session)
    data = buat_rencana_jadam(p, crop, profil, kalibrasi)
    data["versi_kalkulasi_jadam"] = 2
    if row:
        row.data = data
    else:
        row = RencanaJadam(proyek_id=p.id, data=data)
    session.add(row)
    session.commit()
    return data


@app.post("/proyek", response_model=dict, status_code=201)
def buat_proyek(data: ProyekIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    if not session.get(Tanaman, kunci_tanaman(data.nama_tanaman)):
        pilihan = [t.kunci for t in session.exec(select(Tanaman)).all()]
        raise HTTPException(400, f"Tanaman belum tersedia. Pilihan: {pilihan}")
    proyek = Proyek(
        user_id=user.id,
        nama=data.nama,
        jenis_tanaman=data.jenis_tanaman,
        nama_tanaman=kunci_tanaman(data.nama_tanaman),
        luas_m2=data.luas_m2,
        sumber_air=data.sumber_air,
        tanggal_mulai=data.tanggal_mulai or datetime.now(ZoneInfo("Asia/Jakarta")).date(),
        data_lahan=data.data_lahan,
        jadwal_dikonfirmasi=data.jadwal_dikonfirmasi,
    )
    session.add(proyek)
    session.commit()
    session.refresh(proyek)
    tanaman = session.get(Tanaman, proyek.nama_tanaman)
    if tanaman:
        profil, kalibrasi = konfigurasi_jadam(session)
        session.add(RencanaJadam(proyek_id=proyek.id, data=buat_rencana_jadam(proyek, crop_dict(tanaman), profil, kalibrasi)))
        session.commit()

    # Kembalikan payload eksplisit agar kontrak API selalu menyediakan id integer.
    return {
        "id": int(proyek.id),
        "nama": proyek.nama,
        "jenis_tanaman": proyek.jenis_tanaman,
        "nama_tanaman": proyek.nama_tanaman,
        "luas_m2": proyek.luas_m2,
        "sumber_air": proyek.sumber_air,
        "tanggal_mulai": proyek.tanggal_mulai.isoformat(),
        "data_lahan": proyek.data_lahan,
        "jadwal_dikonfirmasi": proyek.jadwal_dikonfirmasi,
        "jadwal_rekomendasi": susun_rekomendasi_jadwal(crop_dict(tanaman), proyek.tanggal_mulai) if tanaman else None,
    }


@app.get("/proyek")
def daftar_proyek(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    return session.exec(select(Proyek).where(Proyek.user_id == user.id)).all()


@app.get("/inventori/jadam")
def daftar_inventori_jadam(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    hasil = []
    for batch in session.exec(select(JadamBatchPusat).where(JadamBatchPusat.user_id == user.id)).all():
        siap = (
            batch.status_mutu == "layak"
            and batch.tanggal_siap is not None
            and batch.tanggal_siap <= hari_ini
            and (batch.batas_pakai is None or batch.batas_pakai >= hari_ini)
        )
        hasil.append({
            "id": batch.id, "jenis": batch.jenis, "resep_key": batch.resep_key,
            "nama_batch": batch.nama_batch, "volume_liter": batch.volume_liter,
            "tanggal_produksi": batch.tanggal_produksi.isoformat(),
            "perkiraan_siap": batch.perkiraan_siap.isoformat() if batch.perkiraan_siap else None,
            "tanggal_siap": batch.tanggal_siap.isoformat() if batch.tanggal_siap else None,
            "batas_pakai": batch.batas_pakai.isoformat() if batch.batas_pakai else None,
            "status_mutu": batch.status_mutu,
            "status_stok": "siap_digunakan" if siap else ("menunggu_pemeriksaan" if batch.status_mutu == "belum_diperiksa" else "tidak_tersedia"),
            "kondisi_simpan": batch.kondisi_simpan, "catatan": batch.catatan,
        })
    return hasil


@app.post("/inventori/jadam/batch", status_code=201)
def tambah_batch_inventori_jadam(data: JadamBatchPusatIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    batch = JadamBatchPusat(user_id=user.id, **data.model_dump())
    session.add(batch)
    session.commit()
    session.refresh(batch)
    return {"id": batch.id, "jenis": batch.jenis, "nama_batch": batch.nama_batch, "volume_liter": batch.volume_liter, "status_mutu": batch.status_mutu}


@app.patch("/inventori/jadam/batch/{batch_id}")
def periksa_batch_inventori_jadam(batch_id: int, data: JadamBatchPusatUpdateIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    batch = session.get(JadamBatchPusat, batch_id)
    if not batch or batch.user_id != user.id:
        raise HTTPException(404, "Batch gudang pusat tidak ditemukan")
    if data.status_mutu == "layak" and data.tanggal_siap is None:
        raise HTTPException(400, "Tanggal siap aktual wajib dicatat setelah pemeriksaan mutu.")
    batch.status_mutu = data.status_mutu
    batch.tanggal_siap = data.tanggal_siap
    batch.batas_pakai = data.batas_pakai
    batch.kondisi_simpan = data.kondisi_simpan
    batch.catatan = data.catatan
    session.add(batch)
    if batch.production_order_id:
        order = session.get(JadamProductionOrder, batch.production_order_id)
        if order and data.status_mutu == "layak":
            order.status = "selesai"
            session.add(order)
        elif order and data.status_mutu == "tidak_layak":
            order.status = "gagal_qc"
            session.add(order)
    session.commit()
    return {"ok": True, "id": batch.id, "status_mutu": batch.status_mutu}


@app.get("/inventori/jadam/kebijakan")
def daftar_kebijakan_produksi_jadam(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    rows = session.exec(select(JadamProductionPolicy).where(JadamProductionPolicy.user_id == user.id)).all()
    return [{
        "id": x.id, "jenis": x.jenis, "resep_key": x.resep_key,
        "target_stock_liter": x.target_stock_liter, "safety_stock_liter": x.safety_stock_liter,
        "batch_size_liter": x.batch_size_liter, "lead_time_hari": x.lead_time_hari,
        "buffer_hari": x.buffer_hari, "horizon_hari": x.horizon_hari, "aktif": x.aktif,
        "operator_terlatih": x.operator_terlatih,
        "sop_kimia_terverifikasi": x.sop_kimia_terverifikasi,
        "sds_tersedia": x.sds_tersedia, "catatan": x.catatan,
    } for x in rows]


@app.post("/inventori/jadam/kebijakan")
def simpan_kebijakan_produksi_jadam(data: JadamProductionPolicyIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    if data.jenis in ("JLF", "JHS") and not data.resep_key.strip():
        raise HTTPException(400, "JLF/JHS wajib memiliki kunci resep/varian agar stok tidak tercampur.")
    row = session.exec(
        select(JadamProductionPolicy).where(
            JadamProductionPolicy.user_id == user.id,
            JadamProductionPolicy.jenis == data.jenis,
            JadamProductionPolicy.resep_key == data.resep_key.strip(),
        )
    ).first()
    values = data.model_dump()
    values["resep_key"] = data.resep_key.strip()
    if row:
        for key, value in values.items():
            setattr(row, key, value)
    else:
        row = JadamProductionPolicy(user_id=user.id, **values)
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": row.id, "jenis": row.jenis, "resep_key": row.resep_key, "ok": True}


def hitung_kebutuhan_produksi_jadam(
    kebutuhan_terukur: float,
    stok_siap: float,
    pasokan_mendatang: float,
    target_stok: float,
    safety_stock: float,
    batch_size: Optional[float],
    lead_time_hari: Optional[int],
    buffer_hari: int,
    tanggal_kebutuhan: Optional[date],
    hari_ini: date,
) -> dict:
    """Perhitungan deterministik; parameter stok/lead time berasal dari kebijakan pengguna."""
    target = max(float(target_stok or 0), float(kebutuhan_terukur or 0)) + float(safety_stock or 0)
    tersedia = max(0.0, float(stok_siap or 0)) + max(0.0, float(pasokan_mendatang or 0))
    kekurangan = max(0.0, target - tersedia)
    jumlah_batch = (
        math.ceil(kekurangan / float(batch_size))
        if kekurangan > 0 and batch_size is not None and float(batch_size) > 0 else None
    )
    volume = round(jumlah_batch * float(batch_size), 3) if jumlah_batch is not None else 0.0
    tanggal_pakai = tanggal_kebutuhan
    if kekurangan > 0 and lead_time_hari is not None and (
        tanggal_pakai is None or tanggal_pakai <= hari_ini
    ):
        # Kebutuhan sudah jatuh tempo: tampilkan target siap realistis dari hari ini,
        # bukan tanggal target yang sudah lewat.
        tanggal_pakai = hari_ini + timedelta(days=int(lead_time_hari) + int(buffer_hari))
    tanggal_mulai = (
        max(hari_ini, tanggal_pakai - timedelta(days=int(lead_time_hari) + int(buffer_hari))).isoformat()
        if tanggal_pakai is not None and lead_time_hari is not None else None
    )
    return {
        "target_plus_cadangan_liter": round(target, 3),
        "tersedia_proyeksi_liter": round(tersedia, 3),
        "kekurangan_liter": round(kekurangan, 3),
        "jumlah_batch_disarankan": jumlah_batch,
        "volume_produksi_disarankan_liter": volume,
        "tanggal_mulai_produksi": tanggal_mulai,
        "tanggal_target_siap": tanggal_pakai.isoformat() if tanggal_pakai else None,
    }


@app.get("/inventori/jadam/rencana-produksi")
def rencana_produksi_jadam(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    """Membuat rekomendasi produksi; tidak memulai proses atau membuat batch secara otomatis."""
    hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()
    proyek_rows = session.exec(select(Proyek).where(Proyek.user_id == user.id)).all()
    batch_rows = session.exec(select(JadamBatchPusat).where(JadamBatchPusat.user_id == user.id)).all()
    policies = session.exec(select(JadamProductionPolicy).where(
        JadamProductionPolicy.user_id == user.id, JadamProductionPolicy.aktif == True
    )).all()
    profil, _ = konfigurasi_jadam(session)

    # Ambil kebutuhan terjadwal yang benar-benar memiliki kuantitas terhitung.
    permintaan_kode: dict[str, list[tuple[date, float]]] = {}
    tanggal_kebutuhan_kode: dict[str, date] = {}
    proyek_kebutuhan: dict[str, set[str]] = {}
    belum_terhitung: dict[str, set[str]] = {}
    for proyek in proyek_rows:
        rencana = session.get(RencanaJadam, proyek.id)
        for item in ((rencana.data or {}).get("input", []) if rencana else []):
            kode = item.get("kode")
            if not kode:
                continue
            detail = item.get("detail_fase") or []
            for fase in detail:
                if fase.get("mode") != "terjadwal":
                    if fase.get("mode") == "berdasarkan_pengamatan":
                        belum_terhitung.setdefault(kode, set()).add(proyek.nama)
                    continue
                total = fase.get("total_konsentrat_liter")
                tanggal = fase.get("tanggal_penggunaan_pertama")
                jumlah_aplikasi = fase.get("jumlah_aplikasi_terjadwal")
                per_aplikasi = fase.get("konsentrat_per_aplikasi_liter")
                if total is None or not tanggal:
                    belum_terhitung.setdefault(kode, set()).add(proyek.nama)
                    continue
                tgl_awal = date.fromisoformat(tanggal)
                if kode not in tanggal_kebutuhan_kode or tgl_awal < tanggal_kebutuhan_kode[kode]:
                    tanggal_kebutuhan_kode[kode] = tgl_awal
                if jumlah_aplikasi is not None and per_aplikasi is not None:
                    interval = int(fase.get("interval_hari") or 0)
                    for urutan in range(int(jumlah_aplikasi)):
                        permintaan_kode.setdefault(kode, []).append(
                            (tgl_awal + timedelta(days=urutan * interval), float(per_aplikasi))
                        )
                else:
                    permintaan_kode.setdefault(kode, []).append((tgl_awal, float(total)))
                proyek_kebutuhan.setdefault(kode, set()).add(proyek.nama)

    rekomendasi = []
    for policy in policies:
        kode, resep = policy.jenis, policy.resep_key
        cocok = [b for b in batch_rows if b.jenis == kode and b.resep_key == resep]
        stok_siap = sum(
            b.volume_liter for b in cocok
            if b.status_mutu == "layak" and b.tanggal_siap is not None
            and b.tanggal_siap <= hari_ini
            and (b.batas_pakai is None or b.batas_pakai >= hari_ini)
        )
        pasokan_mendatang = sum(
            b.volume_liter for b in cocok
            if b.status_mutu != "tidak_layak"
            and (b.tanggal_siap or b.perkiraan_siap) is not None
            and (b.tanggal_siap or b.perkiraan_siap) > hari_ini
        )
        # Forecast bertahap: hitung kebutuhan dalam jendela kebijakan mulai dari
        # tanggal kebutuhan pertama, bukan memproduksi seluruh kebutuhan satu musim di awal.
        event_kebutuhan = sorted(permintaan_kode.get(kode, []), key=lambda x: x[0])
        tanggal_awal_forecast = event_kebutuhan[0][0] if event_kebutuhan else None
        batas_forecast = (
            tanggal_awal_forecast + timedelta(days=int(policy.horizon_hari) - 1)
            if tanggal_awal_forecast else None
        )
        permintaan_terukur = sum(
            volume for tanggal_event, volume in event_kebutuhan
            if batas_forecast is not None and tanggal_event <= batas_forecast
        )
        # Satu policy generik boleh menerima forecast terukur. Jika beberapa resep
        # aktif untuk satu jenis input, forecast tidak dialokasikan sembarangan.
        jumlah_policy_kode = sum(1 for p in policies if p.jenis == kode)
        forecast_dapat_dialokasikan = jumlah_policy_kode == 1
        forecast = permintaan_terukur if forecast_dapat_dialokasikan else 0.0
        lead = policy.lead_time_hari
        if lead is None:
            lead = (profil.get(kode) or {}).get("waktu_proses_hari_max")
        hitung = hitung_kebutuhan_produksi_jadam(
            kebutuhan_terukur=forecast, stok_siap=stok_siap,
            pasokan_mendatang=pasokan_mendatang,
            target_stok=policy.target_stock_liter,
            safety_stock=policy.safety_stock_liter,
            batch_size=policy.batch_size_liter,
            lead_time_hari=lead, buffer_hari=policy.buffer_hari,
            tanggal_kebutuhan=tanggal_kebutuhan_kode.get(kode),
            hari_ini=hari_ini,
        )
        target = hitung["target_plus_cadangan_liter"]
        kekurangan = hitung["kekurangan_liter"]
        batch_size = policy.batch_size_liter
        jumlah_batch = hitung["jumlah_batch_disarankan"]
        volume_produksi = hitung["volume_produksi_disarankan_liter"]
        mulai = hitung["tanggal_mulai_produksi"]
        target_siap = hitung["tanggal_target_siap"]
        if jumlah_policy_kode > 1 and permintaan_terukur > 0:
            status = "forecast_perlu_pemetaan_resep"
        elif kekurangan <= 0:
            status = "stok_diproyeksikan_cukup"
        elif not batch_size:
            status = "ukuran_batch_belum_dikonfigurasi"
        elif lead is None:
            status = "lead_time_belum_dikonfigurasi"
        else:
            status = "siap_dikonfirmasi"
        if kode in ("JLF", "JHS") and not resep:
            status = "resep_wajib_dibedakan"
        keselamatan = {
            "operator_terlatih": policy.operator_terlatih,
            "sop_kimia_terverifikasi": policy.sop_kimia_terverifikasi,
            "sds_tersedia": policy.sds_tersedia,
        }
        if kode in ("JS", "JWA") and not all(keselamatan.values()):
            status = "prasyarat_keselamatan_belum_lengkap"
        rekomendasi.append({
            "jenis": kode, "resep_key": resep,
            "stok_siap_liter": round(stok_siap, 3),
            "pasokan_mendatang_liter": round(pasokan_mendatang, 3),
            "kebutuhan_terukur_siklus_liter": round(forecast, 3),
            "target_plus_cadangan_liter": round(target, 3),
            "kekurangan_liter": round(kekurangan, 3),
            "batch_size_liter": batch_size,
            "jumlah_batch_disarankan": jumlah_batch,
            "volume_produksi_disarankan_liter": volume_produksi,
            "lead_time_hari": lead,
            "buffer_hari": policy.buffer_hari,
            "horizon_forecast_hari": policy.horizon_hari,
            "tanggal_mulai_produksi": mulai,
            "tanggal_target_siap": target_siap,
            "status": status,
            "prasyarat_keselamatan": keselamatan,
            "proyek_terkait": sorted(proyek_kebutuhan.get(kode, set())),
            "proyek_belum_terhitung": sorted(belum_terhitung.get(kode, set())),
            "dasar": (
                "Forecast kuantitatif hanya dari fase terjadwal yang telah memiliki kalibrasi. Input berbasis pengamatan menggunakan target stok/cadangan yang dikonfigurasi petani; ini bukan rekomendasi untuk langsung menyemprot."
            ),
        })
    return {
        "tanggal_analisis": hari_ini.isoformat(),
        "jumlah_proyek": len(proyek_rows),
        "rekomendasi": rekomendasi,
        "catatan": "Kebutuhan JLF/JHS harus dipisahkan berdasarkan resep/varian. Batch hanya dihitung jika kode dan resep cocok. Perkiraan batch masa depan adalah pasokan proyeksi, bukan stok siap. Semua saran memerlukan konfirmasi petani.",
    }


@app.post("/inventori/jadam/rencana-produksi/rencanakan", status_code=201)
def buat_draft_rencana_produksi_jadam(
    data: JadamProductionPlanIn,
    user: User = Depends(user_aktif),
    session: Session = Depends(get_session),
):
    """Menyimpan rencana volume dan jadwal; tidak membuat batch atau memulai reaksi produksi."""
    if data.tanggal_target_siap and data.tanggal_target_siap < data.tanggal_mulai_rencana:
        raise HTTPException(400, "Tanggal target siap tidak boleh sebelum tanggal mulai rencana.")
    resep_key = data.resep_key.strip()
    if data.jenis not in ("JLF", "JHS") and not resep_key:
        resep_key = "referensi_jadam"
    order = JadamProductionOrder(
        user_id=user.id,
        jenis=data.jenis,
        resep_key=resep_key,
        volume_rencana_liter=data.volume_rencana_liter,
        jumlah_batch=data.jumlah_batch,
        tanggal_mulai_rencana=data.tanggal_mulai_rencana,
        tanggal_target_siap=data.tanggal_target_siap,
        status="direncanakan",
        alasan=data.alasan,
        catatan=data.catatan,
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return {
        "id": order.id,
        "status": order.status,
        "ok": True,
        "pesan": "Rencana tersimpan. Belum ada batch yang diproduksi.",
    }


@app.post("/inventori/jadam/rencana-produksi/{order_id}/konfirmasi")
def konfirmasi_draft_rencana_produksi_jadam(
    order_id: int,
    user: User = Depends(user_aktif),
    session: Session = Depends(get_session),
):
    """Pemeriksaan keselamatan dilakukan saat rencana akan diotorisasi untuk produksi aktual."""
    order = session.get(JadamProductionOrder, order_id)
    if not order or order.user_id != user.id:
        raise HTTPException(404, "Rencana produksi tidak ditemukan.")
    if order.status != "direncanakan":
        raise HTTPException(400, "Hanya rencana berstatus direncanakan yang dapat dikonfirmasi.")
    if order.jenis in ("JLF", "JHS") and not order.resep_key.strip():
        raise HTTPException(400, f"{order.jenis} harus memiliki resep/varian sebelum produksi dikonfirmasi.")
    policy = session.exec(select(JadamProductionPolicy).where(
        JadamProductionPolicy.user_id == user.id,
        JadamProductionPolicy.jenis == order.jenis,
        JadamProductionPolicy.resep_key == order.resep_key,
        JadamProductionPolicy.aktif == True,
    )).first()
    if not policy:
        raise HTTPException(400, f"Kebijakan produksi {order.jenis} belum aktif.")
    if order.jenis in ("JS", "JWA") and not (
        policy.operator_terlatih and policy.sop_kimia_terverifikasi and policy.sds_tersedia
    ):
        raise HTTPException(
            403,
            f"Produksi {order.jenis} belum diizinkan: operator terlatih, SOP kimia terverifikasi, dan SDS wajib tersedia.",
        )
    order.status = "dikonfirmasi"
    session.add(order)
    session.commit()
    return {"ok": True, "id": order.id, "status": order.status}


@app.post("/inventori/jadam/rencana-produksi/konfirmasi")
def konfirmasi_rencana_produksi_jadam(data: JadamProductionOrderConfirmIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    if data.jenis in ("JLF", "JHS") and not data.resep_key.strip():
        raise HTTPException(400, "JLF/JHS wajib memiliki kunci resep/varian.")
    policy = session.exec(select(JadamProductionPolicy).where(
        JadamProductionPolicy.user_id == user.id,
        JadamProductionPolicy.jenis == data.jenis,
        JadamProductionPolicy.resep_key == data.resep_key.strip(),
        JadamProductionPolicy.aktif == True,
    )).first()
    if not policy:
        raise HTTPException(400, "Buat dan aktifkan kebijakan produksi untuk input/resep ini terlebih dahulu.")
    if data.jenis in ("JS", "JWA") and not (
        policy.operator_terlatih and policy.sop_kimia_terverifikasi and policy.sds_tersedia
    ):
        raise HTTPException(
            400,
            "Produksi JS/JWA belum dapat dikonfirmasi: wajib menyatakan operator terlatih, SOP kimia terverifikasi, dan SDS tersedia. NaOH/KOH bersifat korosif.",
        )
    order = JadamProductionOrder(
        user_id=user.id, jenis=data.jenis, resep_key=data.resep_key.strip(),
        volume_rencana_liter=data.volume_rencana_liter, jumlah_batch=data.jumlah_batch,
        tanggal_mulai_rencana=data.tanggal_mulai_rencana,
        tanggal_target_siap=data.tanggal_target_siap,
        alasan=data.alasan, catatan=data.catatan,
    )
    session.add(order)
    session.commit()
    session.refresh(order)
    return {"id": order.id, "status": order.status, "ok": True}


@app.post("/inventori/jadam/rencana-produksi/{order_id}/mulai")
def mulai_rencana_produksi_jadam(order_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    order = session.get(JadamProductionOrder, order_id)
    if not order or order.user_id != user.id:
        raise HTTPException(404, "Rencana produksi tidak ditemukan")
    if order.status != "dikonfirmasi":
        raise HTTPException(400, "Hanya rencana berstatus dikonfirmasi yang dapat dimulai.")
    batch_lama = session.exec(select(JadamBatchPusat).where(
        JadamBatchPusat.production_order_id == order.id
    )).first()
    if batch_lama:
        raise HTTPException(409, "Batch aktual untuk rencana ini sudah dibuat.")
    batch = JadamBatchPusat(
        user_id=user.id, jenis=order.jenis, resep_key=order.resep_key,
        nama_batch=f"PROD-{order.id}-{order.jenis}",
        production_order_id=order.id,
        volume_liter=order.volume_rencana_liter,
        tanggal_produksi=datetime.now(ZoneInfo("Asia/Jakarta")).date(),
        perkiraan_siap=order.tanggal_target_siap,
        status_mutu="belum_diperiksa",
        catatan=f"Dibuat dari rencana produksi #{order.id}. {order.catatan}".strip(),
    )
    order.status = "dalam_proses"
    session.add(batch)
    session.add(order)
    session.commit()
    session.refresh(batch)
    return {"batch_id": batch.id, "order_id": order.id, "status_order": order.status, "status_batch": batch.status_mutu}


@app.get("/inventori/jadam/rencana-produksi/daftar")
def daftar_rencana_produksi_jadam(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    rows = session.exec(select(JadamProductionOrder).where(
        JadamProductionOrder.user_id == user.id
    ).order_by(JadamProductionOrder.tanggal_mulai_rencana)).all()
    batches = session.exec(select(JadamBatchPusat).where(
        JadamBatchPusat.user_id == user.id
    )).all()
    batch_per_order = {b.production_order_id: b.id for b in batches if b.production_order_id is not None}
    return [{
        "id": x.id, "jenis": x.jenis, "resep_key": x.resep_key,
        "volume_rencana_liter": x.volume_rencana_liter, "jumlah_batch": x.jumlah_batch,
        "tanggal_mulai_rencana": x.tanggal_mulai_rencana.isoformat(),
        "tanggal_target_siap": x.tanggal_target_siap.isoformat() if x.tanggal_target_siap else None,
        "status": x.status, "alasan": x.alasan, "catatan": x.catatan,
        "batch_id": batch_per_order.get(x.id),
    } for x in rows]


@app.get("/inventori/jadam/proyeksi")
def proyeksi_inventori_jadam(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    """Proyeksi kebutuhan per tanggal dan saran waktu produksi dari aturan terjadwal yang tervalidasi."""
    proyek_rows = session.exec(select(Proyek).where(Proyek.user_id == user.id)).all()
    batch_rows = session.exec(select(JadamBatchPusat).where(JadamBatchPusat.user_id == user.id)).all()
    hari_ini = datetime.now(ZoneInfo("Asia/Jakarta")).date()

    # Kumpulkan kebutuhan per tanggal dari fase aplikasi yang memang terjadwal.
    permintaan: dict[str, dict[str, float]] = {}
    kebutuhan_tidak_terhitung: dict[str, set[str]] = {}
    proyek_ringkas = []
    for proyek in proyek_rows:
        rencana = session.get(RencanaJadam, proyek.id)
        input_rows = (rencana.data or {}).get("input", []) if rencana else []
        proyek_ringkas.append({
            "proyek_id": proyek.id, "nama": proyek.nama, "tanaman": proyek.nama_tanaman,
            "tanggal_mulai": proyek.tanggal_mulai.isoformat(),
            "jadwal_dikonfirmasi": proyek.jadwal_dikonfirmasi,
        })
        for item in input_rows:
            kode = item.get("kode")
            if not kode:
                continue
            detail = item.get("detail_fase") or []
            if not detail and item.get("tanggal_penggunaan_pertama"):
                detail = [{
                    "mode": item.get("mode"),
                    "tanggal_penggunaan_pertama": item.get("tanggal_penggunaan_pertama"),
                    "jumlah_aplikasi_terjadwal": item.get("jumlah_aplikasi_terjadwal"),
                    "interval_hari": item.get("interval_hari"),
                    "konsentrat_per_aplikasi_liter": item.get("konsentrat_per_aplikasi_liter"),
                    "total_konsentrat_liter": item.get("total_konsentrat_terjadwal_liter"),
                }]
            for fase in detail:
                if fase.get("mode") != "terjadwal":
                    if fase.get("total_konsentrat_liter") is None:
                        kebutuhan_tidak_terhitung.setdefault(kode, set()).add(proyek.nama)
                    continue
                jumlah = fase.get("jumlah_aplikasi_terjadwal")
                per_aplikasi = fase.get("konsentrat_per_aplikasi_liter")
                tanggal_awal = fase.get("tanggal_penggunaan_pertama")
                if jumlah is None or per_aplikasi is None or not tanggal_awal:
                    kebutuhan_tidak_terhitung.setdefault(kode, set()).add(proyek.nama)
                    continue
                interval = int(fase.get("interval_hari") or 0)
                awal = date.fromisoformat(tanggal_awal)
                for n in range(int(jumlah)):
                    tanggal = awal + timedelta(days=n * interval)
                    key = tanggal.isoformat()
                    permintaan.setdefault(key, {})
                    permintaan[key][kode] = permintaan[key].get(kode, 0.0) + float(per_aplikasi)

    # Stok awal siap dan batch produksi yang diperkirakan siap pada masa mendatang.
    stok_awal: dict[str, float] = {}
    batch_mendatang: dict[str, list[dict]] = {}
    for batch in batch_rows:
        if batch.status_mutu == "tidak_layak":
            continue
        if batch.tanggal_siap and batch.tanggal_siap <= hari_ini and (
            batch.batas_pakai is None or batch.batas_pakai >= hari_ini
        ) and batch.status_mutu == "layak":
            stok_awal[batch.jenis] = stok_awal.get(batch.jenis, 0.0) + batch.volume_liter
        else:
            tanggal_estimasi_siap = batch.tanggal_siap or batch.perkiraan_siap
            if tanggal_estimasi_siap and tanggal_estimasi_siap > hari_ini:
                batch_mendatang.setdefault(batch.jenis, []).append({
                    "tanggal": tanggal_estimasi_siap,
                    "volume": batch.volume_liter,
                    "batas_pakai": batch.batas_pakai,
                    "status_mutu": batch.status_mutu,
                })

    kode_semua = sorted(
        set(stok_awal)
        | {kode for harian in permintaan.values() for kode in harian}
        | set(kebutuhan_tidak_terhitung)
        | {b.jenis for b in batch_rows}
    )
    profil, _ = konfigurasi_jadam(session)
    timeline = []
    per_input = []
    for kode in kode_semua:
        saldo = float(stok_awal.get(kode, 0.0))
        mendatang = sorted(batch_mendatang.get(kode, []), key=lambda x: x["tanggal"])
        sudah_ditambahkan = set()
        kebutuhan_total = 0.0
        kekurangan_total = 0.0
        tanggal_kritis = None
        lead_max = (profil.get(kode) or {}).get("waktu_proses_hari_max")
        for tanggal_text in sorted(permintaan):
            tanggal = date.fromisoformat(tanggal_text)
            for idx, batch in enumerate(mendatang):
                if idx in sudah_ditambahkan:
                    continue
                if batch["tanggal"] <= tanggal and (
                    batch["batas_pakai"] is None or batch["batas_pakai"] >= tanggal
                ):
                    saldo += batch["volume"]
                    sudah_ditambahkan.add(idx)
            kebutuhan = permintaan[tanggal_text].get(kode, 0.0)
            if kebutuhan <= 0:
                continue
            kebutuhan_total += kebutuhan
            saldo_sebelum = saldo
            saldo -= kebutuhan
            kekurangan = max(0.0, -saldo)
            if kekurangan > 0:
                kekurangan_total += kekurangan
                tanggal_kritis = tanggal_text
                # Kebutuhan yang tidak terpenuhi dicatat sebagai defisit; jangan
                # menghitung ulang defisit lama sebagai kebutuhan baru di tanggal berikutnya.
                saldo = 0.0
            tanggal_mulai_produksi = (
                (tanggal - timedelta(days=int(lead_max))).isoformat()
                if lead_max is not None else None
            )
            timeline.append({
                "tanggal_kebutuhan": tanggal_text, "kode": kode,
                "kebutuhan_liter": round(kebutuhan, 3),
                "stok_proyeksi_sebelum_liter": round(saldo_sebelum, 3),
                "kekurangan_liter": round(kekurangan, 3),
                "mulai_produksi_paling_lambat": tanggal_mulai_produksi,
                "status": "perlu_produksi" if kekurangan > 0 else "stok_diproyeksikan_cukup",
            })
        per_input.append({
            "kode": kode,
            "kebutuhan_terjadwal_liter": round(kebutuhan_total, 3),
            "stok_awal_siap_liter": round(stok_awal.get(kode, 0.0), 3),
            "kekurangan_kumulatif_liter": round(kekurangan_total, 3),
            "tanggal_kebutuhan_kritis": tanggal_kritis,
            "waktu_proses_hari_max": lead_max,
            "proyek_belum_dapat_dihitung": sorted(kebutuhan_tidak_terhitung.get(kode, set())),
            "status": (
                "perlu_konfigurasi_atau_observasi"
                if kebutuhan_tidak_terhitung.get(kode) and kebutuhan_total == 0
                else ("perlu_produksi" if kekurangan_total > 0 else "stok_diproyeksikan_cukup")
            ),
        })
    return {
        "lokasi": "Gudang pusat",
        "jumlah_proyek": len(proyek_rows),
        "per_input": per_input,
        "timeline": sorted(timeline, key=lambda x: (x["tanggal_kebutuhan"], x["kode"])),
        "proyek": proyek_ringkas,
        "catatan": "Timeline hanya menghitung fase aplikasi terjadwal dengan volume dan rasio yang dapat dihitung. Fase berdasarkan pengamatan tetap ditampilkan sebagai kebutuhan belum pasti dan tidak dipaksakan menjadi konsumsi. Batch mendatang dihitung sebagai pasokan proyeksi, bukan stok siap pakai. Alokasi dan pengeluaran aktual lintas proyek belum diaktifkan pada tahap ini.",
    }


class FrekuensiProgramJadamIn(SQLModel):
    soil_foundation: int = Field(default=3, ge=3, le=4)
    basic_additional: int = Field(ge=1, le=100)
    semprot_jms: int = Field(default=0, ge=0, le=100)
    semprot_js: int = Field(default=0, ge=0, le=100)
    semprot_jhs: int = Field(default=0, ge=0, le=100)
    semprot_jwa: int = Field(default=0, ge=0, le=100)


@app.get("/proyek/{proyek_id}/jadam/rencana")
def rencana_jadam_proyek(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tanaman = session.get(Tanaman, p.nama_tanaman)
    if not tanaman:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    return pastikan_rencana_jadam(session, p, crop_dict(tanaman))


@app.get("/proyek/{proyek_id}/jadam/persiapan")
def ambil_persiapan_input_jadam(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek = proyek_milik(session, user, proyek_id)
    row = session.get(RencanaJadam, proyek_id)
    data = (row.data or {}).get("persiapan_input", {}) if row else {}
    return {
        "jumlah_rencana_liter": data.get("jumlah_rencana_liter", {}),
        "tanggal_mulai_produksi": data.get("tanggal_mulai_produksi", {}),
    }


@app.put("/proyek/{proyek_id}/jadam/persiapan")
def simpan_persiapan_input_jadam(
    proyek_id: int, data: JadamPersiapanInputIn,
    user: User = Depends(user_aktif), session: Session = Depends(get_session)
):
    proyek = proyek_milik(session, user, proyek_id)
    kode_valid = {"JMS", "JLF", "JS", "JHS", "JWA"}
    for kode, jumlah in data.jumlah_rencana_liter.items():
        if kode not in kode_valid:
            raise HTTPException(400, f"Jenis input tidak dikenal: {kode}")
        if not isinstance(jumlah, (int, float)) or isinstance(jumlah, bool) or jumlah < 0:
            raise HTTPException(400, f"Jumlah rencana {kode} harus angka >= 0")
    for kode, tanggal in data.tanggal_mulai_produksi.items():
        if kode not in kode_valid:
            raise HTTPException(400, f"Jenis input tidak dikenal: {kode}")
        try:
            date.fromisoformat(tanggal)
        except (TypeError, ValueError):
            raise HTTPException(400, f"Tanggal produksi {kode} tidak valid")
    row = session.get(RencanaJadam, proyek_id)
    if not row:
        tanaman = session.get(Tanaman, proyek.nama_tanaman)
        if not tanaman:
            raise HTTPException(404, "Data tanaman tidak ditemukan")
        profil, kalibrasi = konfigurasi_jadam(session)
        row = RencanaJadam(proyek_id=proyek_id, data=buat_rencana_jadam(proyek, crop_dict(tanaman), profil, kalibrasi))
    old = (row.data or {}).get("persiapan_input", {})
    jumlah_merged = {**old.get("jumlah_rencana_liter", {}), **{k: round(float(v), 3) for k, v in data.jumlah_rencana_liter.items()}}
    tanggal_merged = {**old.get("tanggal_mulai_produksi", {}), **data.tanggal_mulai_produksi}
    row.data = {**row.data, "persiapan_input": {
        "jumlah_rencana_liter": jumlah_merged,
        "tanggal_mulai_produksi": tanggal_merged,
    }}
    session.add(row)
    session.commit()
    return {"ok": True, "jumlah_rencana_liter": jumlah_merged, "tanggal_mulai_produksi": tanggal_merged}


@app.post("/proyek/{proyek_id}/jadam/program-dasar")
def ubah_frekuensi_program_dasar_jadam(
    proyek_id: int, data: FrekuensiProgramJadamIn,
    user: User = Depends(user_aktif), session: Session = Depends(get_session)
):
    p = proyek_milik(session, user, proyek_id)
    row = session.get(RencanaJadam, p.id)
    if not row:
        tanaman = session.get(Tanaman, p.nama_tanaman)
        if not tanaman:
            raise HTTPException(404, "Data tanaman tidak ditemukan")
        profil, kalibrasi = konfigurasi_jadam(session)
        row = RencanaJadam(proyek_id=p.id, data=buat_rencana_jadam(p, crop_dict(tanaman), profil, kalibrasi))
    frekuensi = {
        "soil_foundation": data.soil_foundation,
        "basic_additional": data.basic_additional,
    }
    row.data = {
        **row.data,
        "program_dasar_jadam": hitung_program_dasar_jadam(p.luas_m2, frekuensi),
        "estimasi_referensi_jadam": hitung_estimasi_referensi_jadam(p.luas_m2, {
            "JMS": data.semprot_jms, "JS": data.semprot_js,
            "JHS": data.semprot_jhs, "JWA": data.semprot_jwa,
        })
    }
    session.add(row)
    session.commit()
    return row.data["program_dasar_jadam"]


@app.post("/proyek/{proyek_id}/jadam/asisten")
async def asisten_jadam_proyek(
    proyek_id: int,
    data: JadamAssistantIn,
    user: User = Depends(user_aktif),
    session: Session = Depends(get_session),
):
    """AI pendamping berbasis konteks proyek; perhitungan agronomi tetap berasal dari rule engine."""
    proyek = proyek_milik(session, user, proyek_id)
    tanaman = session.get(Tanaman, proyek.nama_tanaman)
    if not tanaman:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    rencana = pastikan_rencana_jadam(session, proyek, crop_dict(tanaman))
    context = {
        "proyek": {
            "nama": proyek.nama,
            "tanaman": tanaman.nama,
            "luas_m2": proyek.luas_m2,
            "tanggal_mulai": proyek.tanggal_mulai.isoformat(),
            "data_lahan": proyek.data_lahan or {},
        },
        "rencana_jadam": rencana,
    }
    system_prompt = (
        "Anda adalah asisten edukasi pertanian organik berorientasi JADAM untuk petani pemula di Indonesia. "
        "Jawab dalam Bahasa Indonesia sederhana, bertahap, dan praktis. Gunakan hanya konteks proyek yang diberikan "
        "dan prinsip agronomi umum yang aman. Jangan mengarang dosis, rasio, volume, lama fermentasi, umur simpan, "
        "efektivitas, atau resep. Jika data belum tersedia, jelaskan data apa yang kurang dan berikan langkah aman "
        "untuk mengukurnya atau melakukan uji skala kecil. Bedakan persiapan/produksi input dari keputusan aplikasi. "
        "JS/JHS hanya berdasarkan identifikasi sasaran dan pengamatan; JWA hanya pendamping bila perlu. "
        "Jangan memberi instruksi pencampuran bahan korosif NaOH/KOH; arahkan ke SOP, SDS, operator terlatih dan APD. "
        "Jangan menyatakan diagnosis tanaman pasti dari informasi terbatas. Jangan mengklaim telah melakukan tindakan."
    )
    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(
                f"{OLLAMA_BASE_URL}/api/chat",
                json={
                    "model": OLLAMA_MODEL,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": "Konteks proyek (data sistem): "
                         + json.dumps(context, ensure_ascii=False, default=str)
                         + "\n\nPertanyaan petani: " + data.pertanyaan},
                    ],
                },
            )
            response.raise_for_status()
            payload = response.json()
            answer = ((payload.get("message") or {}).get("content") or "").strip()
            if not answer:
                raise ValueError("Model tidak mengembalikan jawaban")
            return {"jawaban": answer, "model": OLLAMA_MODEL, "sumber": "ollama_lokal"}
    except httpx.HTTPStatusError as exc:
        raise HTTPException(502, f"Ollama mengembalikan status {exc.response.status_code}. Periksa model dan layanan Ollama.")
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, f"Asisten AI tidak dapat dihubungi. Pastikan Ollama aktif dan model {OLLAMA_MODEL} tersedia.")


@app.post("/proyek/{proyek_id}/jadam/rencana/refresh")
def perbarui_rencana_jadam(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tanaman = session.get(Tanaman, p.nama_tanaman)
    if not tanaman:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    profil, kalibrasi = konfigurasi_jadam(session)
    row = session.get(RencanaJadam, p.id)
    old_program = (row.data or {}).get("program_dasar_jadam", {}) if row else {}
    old_freq = {x.get("kode"): x.get("jumlah_aplikasi") for x in old_program.get("program", [])}
    old_foliar_freq = (row.data or {}).get("estimasi_referensi_jadam", {}).get("frekuensi", {}) if row else {}
    data = buat_rencana_jadam(p, crop_dict(tanaman), profil, kalibrasi)
    data["program_dasar_jadam"] = hitung_program_dasar_jadam(p.luas_m2, old_freq)
    data["estimasi_referensi_jadam"] = hitung_estimasi_referensi_jadam(p.luas_m2, old_foliar_freq)
    if row:
        row.data = data
    else:
        row = RencanaJadam(proyek_id=p.id, data=data)
    session.add(row)
    session.commit()
    return data


@app.get("/proyek/{proyek_id}/analisis")
def analisis_proyek(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    t = session.get(Tanaman, p.nama_tanaman)
    if not t:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    crop = crop_dict(t)
    return {
        "proyek": {
            "id": p.id, "nama": p.nama, "jenis_tanaman": p.jenis_tanaman,
            "nama_tanaman": p.nama_tanaman, "luas_m2": p.luas_m2,
            "sumber_air": p.sumber_air, "tanggal_mulai": p.tanggal_mulai.isoformat(),
            "data_lahan": p.data_lahan or {},
            "jadwal_dikonfirmasi": p.jadwal_dikonfirmasi,
        },
        "analisis": hitung_estimasi(session, p, t),
        "jadwal_rekomendasi": susun_rekomendasi_jadwal(crop, p.tanggal_mulai),
        "analisis_lahan": analisis_kelengkapan_lahan(p.data_lahan or {}, p.sumber_air),
    }


# ---------- Admin ----------
@app.get("/admin/jadam/master")
def admin_lihat_master_jadam(_: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    return {
        "input": {k: v for k, v in konfigurasi_jadam(session)[0].items()},
        "kalibrasi_tanaman": {k: v for k, v in konfigurasi_jadam(session)[1].items()},
    }


@app.put("/admin/jadam/master/input/{kode}")
def admin_ubah_master_input_jadam(kode: str, data: dict, _: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    profil, _kalibrasi = konfigurasi_jadam(session)
    if kode not in profil:
        raise HTTPException(404, "Kode input JADAM tidak dikenal")
    for field in ("waktu_proses_hari_min", "waktu_proses_hari_max", "umur_simpan_hari"):
        value = data.get(field)
        if value is not None and (not isinstance(value, int) or value < 0):
            raise HTTPException(400, f"{field} harus bilangan bulat >= 0 atau null")
    if data.get("waktu_proses_hari_min") is not None and data.get("waktu_proses_hari_max") is not None and data["waktu_proses_hari_max"] < data["waktu_proses_hari_min"]:
        raise HTTPException(400, "Waktu proses maksimum tidak boleh lebih kecil dari minimum")
    ratio = data.get("rasio_konsentrat_air", {})
    if not isinstance(ratio, dict):
        raise HTTPException(400, "rasio_konsentrat_air harus berupa objek")
    for field in ("bagian_konsentrat", "bagian_air"):
        value = ratio.get(field)
        if value is not None and (not isinstance(value, (int, float)) or value <= 0):
            raise HTTPException(400, f"Rasio {field} harus > 0 atau null")
    merged = {**profil[kode], **data}
    for field in ("nama", "fungsi", "kategori", "status_resep", "penyimpanan", "apd"):
        if not isinstance(merged.get(field), str) or not merged[field].strip():
            raise HTTPException(400, f"Field {field} wajib berupa teks")
    if not isinstance(merged.get("rasio_konsentrat_air"), dict):
        raise HTTPException(400, "rasio_konsentrat_air harus berupa objek")
    rasio_final = merged["rasio_konsentrat_air"]
    if rasio_final.get("status") == "tervalidasi" and any(rasio_final.get(k) is None for k in ("bagian_konsentrat", "bagian_air")):
        raise HTTPException(400, "Rasio berstatus tervalidasi wajib memiliki bagian konsentrat dan air")
    batch_acuan = merged.get("batch_acuan_liter")
    if batch_acuan is not None and (not isinstance(batch_acuan, (int, float)) or batch_acuan <= 0):
        raise HTTPException(400, "batch_acuan_liter harus > 0 atau null")
    bahan_resep = merged.get("bahan_resep", [])
    if not isinstance(bahan_resep, list):
        raise HTTPException(400, "bahan_resep harus berupa daftar")
    for bahan in bahan_resep:
        if not isinstance(bahan, dict) or not bahan.get("bahan") or not bahan.get("satuan") or not isinstance(bahan.get("jumlah"), (int, float)) or bahan["jumlah"] <= 0:
            raise HTTPException(400, "Setiap bahan resep wajib memiliki bahan, jumlah > 0, dan satuan")
    row = session.get(JadamMasterConfig, f"input:{kode}")
    if not row:
        row = JadamMasterConfig(kunci=f"input:{kode}", data=merged)
    else:
        row.data = merged
    session.add(row)
    session.commit()
    return {"ok": True, "kode": kode, "data": merged}


@app.put("/admin/jadam/master/tanaman/{kunci}")
def admin_ubah_kalibrasi_jadam(kunci: str, data: dict, _: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    if not session.get(Tanaman, kunci):
        raise HTTPException(404, "Tanaman tidak ditemukan")
    volume = data.get("volume_larutan_liter_per_ha")
    if volume is not None and (not isinstance(volume, (int, float)) or volume <= 0):
        raise HTTPException(400, "Volume larutan per hektare harus > 0 atau null")
    aplikasi = data.get("aplikasi", {})
    if not isinstance(aplikasi, dict):
        raise HTTPException(400, "aplikasi harus berupa objek")
    kode_valid = set(JADAM_MASTER)
    for kode, event in aplikasi.items():
        if kode not in kode_valid:
            raise HTTPException(400, f"Kode input tidak dikenal: {kode}")
        if not isinstance(event, dict):
            raise HTTPException(400, f"Konfigurasi jadwal {kode} harus berupa objek")
        fase_events = event.get("fases") if isinstance(event.get("fases"), list) else [event]
        if not fase_events:
            raise HTTPException(400, f"Jadwal {kode}: daftar fase tidak boleh kosong")
        for nomor, fase_event in enumerate(fase_events, start=1):
            if not isinstance(fase_event, dict):
                raise HTTPException(400, f"Jadwal {kode} fase {nomor} harus berupa objek")
            first = fase_event.get("hari_pertama", 0)
            interval = fase_event.get("ulang_hari", 0)
            last = fase_event.get("hari_terakhir", first)
            if any(not isinstance(x, int) or x < 0 for x in (first, interval, last)):
                raise HTTPException(400, f"Jadwal {kode} fase {nomor}: hari harus bilangan bulat >= 0")
            if last < first:
                raise HTTPException(400, f"Jadwal {kode} fase {nomor}: hari terakhir sebelum hari pertama")
            if fase_event.get("mode", "terjadwal") not in ("terjadwal", "berdasarkan_pengamatan", "pendamping_aplikasi"):
                raise HTTPException(400, f"Mode jadwal {kode} fase {nomor} tidak valid")
            event_volume = fase_event.get("volume_larutan_liter_per_ha")
            if event_volume is not None and (not isinstance(event_volume, (int, float)) or event_volume <= 0):
                raise HTTPException(400, f"Volume kalibrasi {kode} fase {nomor} harus > 0 atau null")
    current = konfigurasi_jadam(session)[1].get(kunci, {})
    merged = {**current, **data}
    merged["aplikasi"] = {**current.get("aplikasi", {}), **aplikasi}
    row = session.get(JadamMasterConfig, f"tanaman:{kunci}")
    if not row:
        row = JadamMasterConfig(kunci=f"tanaman:{kunci}", data=merged)
    else:
        row.data = merged
    session.add(row)
    session.commit()
    return {"ok": True, "tanaman": kunci, "data": merged}


@app.get("/admin/parameter")
def admin_parameter(_: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    return session.exec(select(Parameter)).all()


@app.put("/admin/parameter")
def admin_ubah_parameter(data: dict[str, float], _: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    for k, v in data.items():
        p = session.get(Parameter, k)
        if not p:
            raise HTTPException(400, f"Parameter tidak dikenal: {k}")
        if v < 0:
            raise HTTPException(400, f"Nilai {k} tidak boleh negatif")
        p.nilai = v
        session.add(p)
    session.commit()
    return {"ok": True}


@app.get("/admin/tanaman")
def admin_daftar_tanaman(_: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    return [tanaman_out(t) for t in session.exec(select(Tanaman)).all()]


@app.post("/admin/tanaman", status_code=201)
def admin_buat_tanaman(data: TanamanIn, _: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    kunci = kunci_tanaman(data.kunci)
    if not kunci or not kunci.replace("_", "").isalnum():
        raise HTTPException(400, "Kunci wajib diisi (huruf/angka/spasi, mis. 'cabai rawit')")
    if session.get(Tanaman, kunci):
        raise HTTPException(409, "Kunci tanaman sudah ada")
    t = Tanaman(kunci=kunci, nama=data.nama, jenis=data.jenis,
                data=data_tanaman(data))
    session.add(t)
    session.commit()
    return tanaman_out(t)


@app.put("/admin/tanaman/{kunci}")
def admin_ubah_tanaman(kunci: str, data: TanamanIn, _: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    t = session.get(Tanaman, kunci)
    if not t:
        raise HTTPException(404, "Tanaman tidak ditemukan")
    t.nama, t.jenis = data.nama, data.jenis
    t.data = data_tanaman(data, t.data)
    session.add(t)
    session.commit()
    return tanaman_out(t)


@app.delete("/admin/tanaman/{kunci}")
def admin_hapus_tanaman(kunci: str, _: User = Depends(admin_aktif), session: Session = Depends(get_session)):
    t = session.get(Tanaman, kunci)
    if not t:
        raise HTTPException(404, "Tanaman tidak ditemukan")
    if session.exec(select(Proyek).where(Proyek.nama_tanaman == kunci)).first():
        raise HTTPException(409, "Tanaman dipakai oleh projek, tidak bisa dihapus")
    session.delete(t)
    session.commit()
    return {"ok": True}


# ---------- Tahap 4: Pelaksanaan projek ----------
class Tugas(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("proyek_id", "urutan"),)  # cegah duplikat saat request paralel
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    urutan: int
    tanggal: date
    fase: str
    deskripsi: str
    selesai: bool = False
    tanggal_selesai: Optional[date] = None


class Jurnal(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    tanggal: date
    catatan: str


class AnggaranProyek(SQLModel, table=True):
    """Rincian anggaran rencana per kegiatan/input pada satu proyek."""
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    kategori: str = Field(index=True)
    fase: str = ""
    kode_input: Optional[str] = Field(default=None, index=True)
    nama: str
    jumlah: float = Field(gt=0)
    satuan: str = ""
    harga_satuan: float = Field(ge=0)
    catatan: str = ""


class BiayaAktual(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    anggaran_id: Optional[int] = Field(default=None, foreign_key="anggaranproyek.id", index=True)
    tanggal: date
    kategori: str
    keterangan: str = ""
    jumlah: float


class TugasUpdate(SQLModel):
    selesai: bool


class JurnalIn(SQLModel):
    tanggal: Optional[date] = None
    catatan: str = Field(min_length=1)


class AnggaranProyekIn(SQLModel):
    kategori: Literal["benih", "input_jadam", "tenaga_kerja", "air", "alat", "lahan", "pascapanen", "lainnya"]
    fase: str = Field(default="", max_length=120)
    kode_input: Optional[str] = Field(default=None, max_length=30)
    nama: str = Field(min_length=1, max_length=160)
    jumlah: float = Field(gt=0)
    satuan: str = Field(default="", max_length=30)
    harga_satuan: float = Field(ge=0)
    catatan: str = Field(default="", max_length=1000)


class BiayaIn(SQLModel):
    tanggal: Optional[date] = None
    kategori: Literal["benih", "input_jadam", "tenaga_kerja", "air", "alat", "lahan", "pascapanen", "lainnya"]
    anggaran_id: Optional[int] = None
    keterangan: str = ""
    jumlah: float = Field(gt=0)


def hitung_total_anggaran(jumlah: float, harga_satuan: float) -> float:
    """Hitung nilai rencana biaya tanpa mengubah kuantitas sumber."""
    return round(float(jumlah) * float(harga_satuan), 2)


def tugas_jadam_dari_rencana(rencana: dict) -> dict:
    """Bangun checklist per fase tanpa menebak waktu proses atau kebutuhan kondisional."""
    desired = {}
    for item in rencana.get("input", []):
        kode = item.get("kode")
        if not kode:
            continue
        for nomor, fase in enumerate(item.get("detail_fase", []), start=1):
            nama_fase = str(fase.get("fase") or f"Fase {nomor}").strip()
            tanggal_pakai = fase.get("tanggal_penggunaan_pertama")
            mode = fase.get("mode")
            if mode == "terjadwal":
                tanggal_produksi = fase.get("tanggal_mulai_produksi")
                if tanggal_produksi:
                    deskripsi = f"Mulai persiapan input JADAM {kode} untuk fase {nama_fase}"
                    desired[("Persiapan input JADAM", deskripsi)] = date.fromisoformat(tanggal_produksi)
                if tanggal_pakai:
                    deskripsi = f"Periksa kesiapan dan mutu batch {kode} sebelum fase {nama_fase}"
                    desired[("Pemeriksaan input JADAM", deskripsi)] = date.fromisoformat(tanggal_pakai)
            elif mode == "berdasarkan_pengamatan":
                tanggal_tinjau = fase.get("tanggal_tinjau_kesiapan") or tanggal_pakai
                if tanggal_tinjau:
                    deskripsi = (
                        f"Tinjau kebutuhan input JADAM {kode} pada fase {nama_fase} "
                        "berdasarkan pengamatan; bukan perintah aplikasi"
                    )
                    desired[("Pemantauan kebutuhan JADAM", deskripsi)] = date.fromisoformat(tanggal_tinjau)
            elif mode == "pendamping_aplikasi" and tanggal_pakai:
                deskripsi = (
                    f"Tinjau kebutuhan pendamping JADAM {kode} pada fase {nama_fase} "
                    "dan periksa kompatibilitas"
                )
                desired[("Pemeriksaan pendamping JADAM", deskripsi)] = date.fromisoformat(tanggal_pakai)
    return desired


def pastikan_tugas(session: Session, p: Proyek, reset: bool = False) -> list:
    """Buat checklist tanaman dan sinkronkan tugas JADAM dengan rencana aktif.

    Tugas JADAM generik dari master tanaman sengaja dilewati karena tanggalnya
    harus mengikuti tanggal penggunaan dan lead time masing-masing input.
    Tugas terbuka disesuaikan saat rencana berubah; tugas selesai tetap menjadi
    riwayat dan tidak pernah dipindahkan atau dihapus oleh sinkronisasi.
    """
    q = select(Tugas).where(Tugas.proyek_id == p.id)
    if reset:
        for x in session.exec(q).all():
            session.delete(x)
        session.commit()

    if not session.exec(q).first():
        tanaman = session.get(Tanaman, p.nama_tanaman)
        if tanaman:
            crop = crop_dict(tanaman)
            item = []
            for langkah in crop["langkah"]:
                fase = str(langkah.get("fase", "")).strip().lower()
                if fase in ("produksi input jadam", "pemeriksaan input jadam"):
                    continue
                ulang = langkah.get("ulang_hari", 0)
                sampai = langkah.get("sampai_hari", 0)
                hari_list = (
                    range(langkah["hari"], sampai + 1, ulang)
                    if ulang > 0 and sampai > langkah["hari"]
                    else [langkah["hari"]]
                )
                item.extend((h, langkah["fase"], langkah["tugas"]) for h in hari_list)

            for i, (hari, fase, deskripsi) in enumerate(sorted(item, key=lambda x: x[0])):
                session.add(Tugas(
                    proyek_id=p.id, urutan=i,
                    tanggal=p.tanggal_mulai + timedelta(days=hari),
                    fase=fase, deskripsi=deskripsi
                ))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()

    tanaman = session.get(Tanaman, p.nama_tanaman)
    if tanaman:
        rencana = pastikan_rencana_jadam(session, p, crop_dict(tanaman))
        desired = tugas_jadam_dari_rencana(rencana)

        existing = session.exec(q).all()
        matched = set()
        to_delete = []

        # Sinkronkan deskripsi checklist lama yang berasal dari template keliru.
        # Hanya tugas yang belum selesai yang diperbarui; tugas selesai dipertahankan
        # sebagai catatan historis.
        langkah_master = crop_dict(tanaman).get("langkah", [])
        deskripsi_baru = {
            (str(l.get("fase", "")).strip().lower(), p.tanggal_mulai + timedelta(days=int(l.get("hari", 0)))): l.get("tugas", "")
            for l in langkah_master
        }
        checklist_updated = False
        hapus_tugas_lama = []
        langkah_by_phase = {}
        for langkah in langkah_master:
            fase_master = str(langkah.get("fase", "")).strip().lower()
            tanggal_master = p.tanggal_mulai + timedelta(days=int(langkah.get("hari", 0)))
            langkah_by_phase[(fase_master, tanggal_master)] = langkah

        fase_lama_ke_baru = {
            "siram jlf 1:20": "evaluasi kebutuhan nutrisi (jlf)",
            "semprot js + jhs + jwa": "pemantauan hama dan penyakit",
        }
        for tugas in existing:
            fase_tugas = tugas.fase.strip().lower()
            teks_tugas = str(tugas.deskripsi or "")
            if tugas.selesai:
                continue

            # Sinkronkan tugas lama yang diketahui berasal dari template keliru.
            if fase_tugas == "semai" and "media sekam + kompos + jms encer" in teks_tugas.lower():
                teks_baru = deskripsi_baru.get(("semai", tugas.tanggal))
                if teks_baru:
                    tugas.deskripsi = teks_baru
                    session.add(tugas)
                    checklist_updated = True
                continue

            fase_baru = fase_lama_ke_baru.get(fase_tugas)
            if fase_baru:
                langkah_baru = langkah_by_phase.get((fase_baru, tugas.tanggal))
                if langkah_baru:
                    tugas.fase = langkah_baru["fase"]
                    tugas.deskripsi = langkah_baru["tugas"]
                    session.add(tugas)
                    checklist_updated = True
                else:
                    # Hapus pengulangan otomatis lama; penggunaan input berikutnya
                    # harus dibuat sebagai catatan aplikasi berdasarkan kebutuhan nyata.
                    hapus_tugas_lama.append(tugas)
                continue

            # Koreksi deskripsi aplikasi JMS/JLF tetap pada tanggal dan fase master.
            if "jms 1:20" in teks_tugas.lower() or "jms encer" in teks_tugas.lower():
                teks_baru = deskripsi_baru.get((fase_tugas, tugas.tanggal))
                if teks_baru and teks_baru != teks_tugas:
                    tugas.deskripsi = teks_baru
                    session.add(tugas)
                    checklist_updated = True

        for tugas in existing:
            fase = tugas.fase.strip().lower()
            is_jadam_phase = fase in (
                "produksi input jadam",
                "pemeriksaan input jadam",
                "persiapan input jadam",
                "pemantauan kebutuhan jadam",
                "pemeriksaan pendamping jadam",
            )
            is_generated = tugas.deskripsi.startswith((
                "Mulai persiapan input JADAM ",
                "Periksa kesiapan dan mutu batch ",
                "Tinjau kebutuhan input JADAM ",
                "Tinjau kebutuhan pendamping JADAM ",
            ))
            key = (tugas.fase, tugas.deskripsi)

            # Hapus hanya tugas JADAM lama yang generik dan belum dikerjakan.
            if is_jadam_phase and not is_generated:
                if not tugas.selesai:
                    to_delete.append(tugas)
                continue

            if is_jadam_phase and is_generated:
                if key not in desired:
                    if not tugas.selesai:
                        to_delete.append(tugas)
                    continue
                matched.add(key)
                # Tanggal tugas yang sudah selesai adalah catatan historis.
                if not tugas.selesai and tugas.tanggal != desired[key]:
                    tugas.tanggal = desired[key]
                    session.add(tugas)

        for tugas in to_delete + hapus_tugas_lama:
            session.delete(tugas)

        next_order = max((x.urutan for x in existing), default=-1) + 1
        for key, tanggal in desired.items():
            if key in matched:
                continue
            fase, deskripsi = key
            session.add(Tugas(
                proyek_id=p.id, urutan=next_order, tanggal=tanggal,
                fase=fase, deskripsi=deskripsi
            ))
            next_order += 1

        if checklist_updated or to_delete or hapus_tugas_lama or desired or any(
            not x.selesai and (x.fase, x.deskripsi) in desired and x.tanggal != desired[(x.fase, x.deskripsi)]
            for x in existing
        ):
            session.commit()

    # Normalisasi tugas yang secara kalkulasi jatuh sebelum tanggal mulai proyek.
    # Pemantauan JADAM dilakukan pada hari pertama; persiapan lahan dimulai hari berikutnya.
    tugas_proyek = session.exec(q.order_by(Tugas.tanggal, Tugas.urutan)).all()
    if jadwalkan_tugas_awal_proyek(tugas_proyek, p):
        session.add_all(tugas_proyek)
        session.commit()

    return session.exec(q.order_by(Tugas.tanggal, Tugas.urutan)).all()


def jadwalkan_tugas_awal_proyek(tugas: list[Tugas], proyek: Proyek) -> bool:
    """Tempatkan pemantauan JADAM di hari pertama dan persiapan lahan di hari berikutnya.

    Normalisasi tidak bergantung pada adanya tugas yang bertanggal sebelum proyek.
    Dengan demikian, tugas persiapan lahan yang kebetulan sudah jatuh pada tanggal
    mulai tetap digeser ke hari kedua. Tugas selesai tidak pernah diubah.
    """
    tanggal_mulai = proyek.tanggal_mulai
    terbuka = [t for t in tugas if not t.selesai]

    pemantauan = [
        t for t in terbuka
        if "pemantauan kebutuhan jadam" in t.fase.lower()
        and t.tanggal <= tanggal_mulai
    ]
    persiapan_lahan = [
        t for t in terbuka
        if "persiapan lahan" in t.fase.lower()
        and t.tanggal <= tanggal_mulai
    ]
    # Gunakan identitas objek, bukan set objek ORM/SimpleNamespace yang
    # belum tentu hashable.
    khusus_ids = {id(t) for t in pemantauan + persiapan_lahan}
    lainnya = [
        t for t in terbuka
        if t.tanggal < tanggal_mulai and id(t) not in khusus_ids
    ]

    # Tidak ada tugas yang perlu dinormalisasi.
    if not pemantauan and not persiapan_lahan and not lainnya:
        return False

    berubah = False

    def atur(tugas_list, tanggal):
        nonlocal berubah
        for tugas_item in tugas_list:
            if tugas_item.tanggal != tanggal:
                tugas_item.tanggal = tanggal
                berubah = True

    # Pemantauan kebutuhan JADAM menjadi aktivitas awal pada tanggal mulai.
    atur(pemantauan, tanggal_mulai)

    # Persiapan lahan dilakukan setelah pemantauan awal, yaitu hari berikutnya.
    tanggal_persiapan = tanggal_mulai + timedelta(days=1 if pemantauan else 0)
    atur(persiapan_lahan, tanggal_persiapan)

    # Tugas pra-mulai lain dijadwalkan setelah dua aktivitas awal tersebut.
    tanggal_lain = tanggal_persiapan + timedelta(days=1 if persiapan_lahan else 0)
    for offset, tugas_item in enumerate(sorted(lainnya, key=lambda x: (x.tanggal, x.urutan))):
        tanggal_baru = tanggal_lain + timedelta(days=offset)
        if tugas_item.tanggal != tanggal_baru:
            tugas_item.tanggal = tanggal_baru
            berubah = True

    return berubah


def hapus_item(session: Session, user: User, model, item_id: int):
    x = session.get(model, item_id)
    if not x:
        raise HTTPException(404, "Data tidak ditemukan")
    proyek_milik(session, user, x.proyek_id)  # pastikan milik user
    session.delete(x)
    session.commit()
    return {"ok": True}


def status_tugas_proyek(tugas: Tugas, proyek: Proyek, hari_ini: date) -> str:
    """Klasifikasikan tugas; tanggal sebelum proyek dimulai perlu dijadwalkan ulang."""
    if tugas.selesai:
        return "selesai"
    if tugas.tanggal < proyek.tanggal_mulai:
        return "perlu_penjadwalan_ulang"
    if tugas.tanggal < hari_ini:
        return "terlambat"
    if tugas.tanggal == hari_ini:
        return "hari_ini"
    return "terjadwal"


@app.get("/proyek/{proyek_id}/ringkasan")
def ringkasan(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tugas = pastikan_tugas(session, p)
    hari_ini = date.today()
    status_tugas = [status_tugas_proyek(t, p, hari_ini) for t in tugas]
    selesai = sum(1 for status in status_tugas if status == "selesai")
    perlu_jadwal_ulang = sum(1 for status in status_tugas if status == "perlu_penjadwalan_ulang")
    terlambat = sum(1 for status in status_tugas if status == "terlambat")
    per_kat: dict = {}
    for b in session.exec(select(BiayaAktual).where(BiayaAktual.proyek_id == p.id)).all():
        per_kat[b.kategori] = per_kat.get(b.kategori, 0) + b.jumlah
    aktual = sum(per_kat.values())
    tn = session.get(Tanaman, p.nama_tanaman)
    estimasi = None
    if tn:
        estimasi = hitung_estimasi(session, p, tn)["biaya"]["total"]
    return {
        "progress": {"selesai": selesai, "total": len(tugas), "persen": round(selesai / len(tugas) * 100) if tugas else 0},
        "perlu_penjadwalan_ulang": perlu_jadwal_ulang,
        "terlambat": terlambat,
        "hari_ini": sum(1 for status in status_tugas if status == "hari_ini"),
        "tugas": [{**t.model_dump(), "status": status} for t, status in zip(tugas, status_tugas)],
        "biaya": {"aktual": round(aktual), "estimasi": estimasi,
                  "selisih": round(estimasi - aktual) if estimasi is not None else None, "per_kategori": per_kat},
    }


@app.patch("/tugas/{tugas_id}")
def ubah_tugas(tugas_id: int, data: TugasUpdate, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    t = session.get(Tugas, tugas_id)
    if not t:
        raise HTTPException(404, "Tugas tidak ditemukan")
    proyek_milik(session, user, t.proyek_id)
    t.selesai = data.selesai
    t.tanggal_selesai = date.today() if data.selesai else None
    session.add(t)
    session.commit()
    return t


@app.get("/proyek/{proyek_id}/jurnal")
def daftar_jurnal(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    return session.exec(select(Jurnal).where(Jurnal.proyek_id == proyek_id).order_by(Jurnal.tanggal.desc(), Jurnal.id.desc())).all()


@app.post("/proyek/{proyek_id}/jurnal", status_code=201)
def tambah_jurnal(proyek_id: int, data: JurnalIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    j = Jurnal(proyek_id=proyek_id, tanggal=data.tanggal or date.today(), catatan=data.catatan.strip())
    session.add(j)
    session.commit()
    session.refresh(j)
    return j


@app.delete("/jurnal/{item_id}")
def hapus_jurnal(item_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    return hapus_item(session, user, Jurnal, item_id)


@app.get("/proyek/{proyek_id}/anggaran")
def daftar_anggaran_proyek(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    rows = session.exec(
        select(AnggaranProyek).where(AnggaranProyek.proyek_id == proyek_id)
        .order_by(AnggaranProyek.kategori, AnggaranProyek.fase, AnggaranProyek.id)
    ).all()
    biaya_rows = session.exec(
        select(BiayaAktual).where(BiayaAktual.proyek_id == proyek_id, BiayaAktual.anggaran_id.is_not(None))
    ).all()
    aktual_per_item: dict[int, float] = {}
    for biaya in biaya_rows:
        aktual_per_item[biaya.anggaran_id] = aktual_per_item.get(biaya.anggaran_id, 0.0) + biaya.jumlah
    return [
        {
            **x.model_dump(),
            "total_estimasi": hitung_total_anggaran(x.jumlah, x.harga_satuan),
            "aktual_tertaut": round(aktual_per_item.get(x.id, 0.0), 2),
            "selisih": round(hitung_total_anggaran(x.jumlah, x.harga_satuan) - aktual_per_item.get(x.id, 0.0), 2),
        }
        for x in rows
    ]


@app.post("/proyek/{proyek_id}/anggaran", status_code=201)
def tambah_anggaran_proyek(proyek_id: int, data: AnggaranProyekIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    item = AnggaranProyek(
        proyek_id=proyek_id, kategori=data.kategori, fase=data.fase.strip(),
        kode_input=data.kode_input.strip().upper() if data.kode_input else None,
        nama=data.nama.strip(), jumlah=data.jumlah, satuan=data.satuan.strip(),
        harga_satuan=data.harga_satuan, catatan=data.catatan.strip(),
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    return {**item.model_dump(), "total_estimasi": hitung_total_anggaran(item.jumlah, item.harga_satuan)}


@app.delete("/anggaran/{item_id}")
def hapus_anggaran_proyek(item_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    item = session.get(AnggaranProyek, item_id)
    if not item:
        raise HTTPException(404, "Item anggaran tidak ditemukan")
    proyek_milik(session, user, item.proyek_id)
    terkait = session.exec(select(BiayaAktual).where(BiayaAktual.anggaran_id == item_id)).first()
    if terkait:
        raise HTTPException(409, "Item anggaran sudah dipakai untuk biaya aktual; hapus atau alihkan biaya aktual terlebih dahulu.")
    session.delete(item)
    session.commit()
    return {"ok": True, "id": item_id}


@app.get("/proyek/{proyek_id}/biaya")
def daftar_biaya(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    return session.exec(select(BiayaAktual).where(BiayaAktual.proyek_id == proyek_id).order_by(BiayaAktual.tanggal.desc(), BiayaAktual.id.desc())).all()


@app.post("/proyek/{proyek_id}/biaya", status_code=201)
def tambah_biaya(proyek_id: int, data: BiayaIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    if data.anggaran_id is not None:
        anggaran = session.get(AnggaranProyek, data.anggaran_id)
        if not anggaran or anggaran.proyek_id != proyek_id:
            raise HTTPException(400, "Item anggaran tidak ditemukan pada proyek ini.")
        if anggaran.kategori != data.kategori:
            raise HTTPException(400, "Kategori biaya aktual harus sama dengan kategori item anggaran.")
    b = BiayaAktual(proyek_id=proyek_id, anggaran_id=data.anggaran_id,
                    tanggal=data.tanggal or date.today(), kategori=data.kategori,
                    keterangan=data.keterangan.strip(), jumlah=data.jumlah)
    session.add(b)
    session.commit()
    session.refresh(b)
    return b


@app.delete("/biaya/{item_id}")
def hapus_biaya(item_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    return hapus_item(session, user, BiayaAktual, item_id)


@app.post("/proyek/{proyek_id}/jadwal/reset")
def reset_jadwal(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    return {"jumlah_tugas": len(pastikan_tugas(session, p, reset=True))}


@app.get("/agenda")
def agenda(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    """Tugas belum selesai dari semua projek: terlambat, hari ini, dan besok."""
    hari_ini = date.today()
    hasil = []
    for p in session.exec(select(Proyek).where(Proyek.user_id == user.id)).all():
        for t in pastikan_tugas(session, p):
            if t.selesai or t.tanggal > hari_ini + timedelta(days=1):
                continue
            status = status_tugas_proyek(t, p, hari_ini)
            if status == "terjadwal":
                status = "besok"
            hasil.append({"id": t.id, "proyek_id": p.id, "proyek": p.nama, "tanggal": t.tanggal,
                          "fase": t.fase, "deskripsi": t.deskripsi, "status": status})
    return sorted(hasil, key=lambda x: x["tanggal"])


# ---------- Tahap 5: Panen, penjualan, laporan ----------

# ---------- Manajemen input JADAM ----------
class JadamBatch(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    jenis: str
    nama_batch: str = ""
    volume_liter: float = Field(gt=0)
    tanggal_produksi: date
    perkiraan_siap: Optional[date] = None
    tanggal_siap: Optional[date] = None
    batas_pakai: Optional[date] = None
    status_mutu: str = "belum_diperiksa"
    kondisi_simpan: str = ""
    catatan: str = ""


class JadamBatchIn(SQLModel):
    jenis: Literal["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"]
    nama_batch: str = Field(default="", max_length=100)
    volume_liter: float = Field(gt=0)
    tanggal_produksi: Optional[date] = None
    perkiraan_siap: Optional[date] = None
    tanggal_siap: Optional[date] = None
    batas_pakai: Optional[date] = None
    status_mutu: Literal["belum_diperiksa", "layak", "tidak_layak"] = "belum_diperiksa"
    kondisi_simpan: str = Field(default="", max_length=300)
    catatan: str = Field(default="", max_length=1000)


class JadamAplikasi(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    batch_id: Optional[int] = Field(default=None, foreign_key="jadambatch.id")
    tanggal: date
    jenis: str
    volume_liter: float = Field(gt=0)
    pengenceran: str = ""
    sasaran: str = ""
    dasar_aplikasi: str = ""
    cuaca: str = ""
    hasil_pengamatan: str = ""
    catatan: str = ""


class JadamMutasiStok(SQLModel, table=True):
    """Ledger pengeluaran konsentrat dari batch saat aplikasi dicatat."""
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    batch_id: int = Field(foreign_key="jadambatch.id", index=True)
    aplikasi_id: int = Field(index=True, unique=True)
    volume_keluar_liter: float = Field(gt=0)
    tanggal: date


class JadamAplikasiIn(SQLModel):
    batch_id: Optional[int] = None
    volume_batch_liter: Optional[float] = Field(default=None, gt=0)
    tanggal: Optional[date] = None
    jenis: Literal["JMS", "JLF", "JS", "JHS", "JWA", "LAINNYA"]
    volume_liter: float = Field(gt=0)
    pengenceran: str = Field(default="", max_length=100)
    sasaran: str = Field(default="", max_length=200)
    dasar_aplikasi: str = Field(default="", max_length=300)
    cuaca: str = Field(default="", max_length=100)
    hasil_pengamatan: str = Field(default="", max_length=1000)
    catatan: str = Field(default="", max_length=1000)


def sisa_stok_batch(session: Session, batch: JadamBatch) -> float:
    """Stok konsentrat = volume produksi dikurangi seluruh mutasi keluar."""
    mutasi = session.exec(
        select(JadamMutasiStok).where(JadamMutasiStok.batch_id == batch.id)
    ).all()
    terpakai = sum(float(x.volume_keluar_liter) for x in mutasi)
    return round(max(0.0, float(batch.volume_liter) - terpakai), 3)



def hitung_rekomendasi_persiapan_input_jadam(rencana: dict) -> list[dict]:
    """Kuantitas awal stok antisipasi: program tanah 3 aplikasi + cadangan foliar 1 aplikasi."""
    luas = float((rencana.get("proyek") or {}).get("luas_m2") or 0)
    program = (rencana.get("program_dasar_jadam") or {}).get("program", [])
    soil = next((x for x in program if x.get("kode") == "soil_foundation"), {})
    soil_inputs = {x.get("kode"): x for x in soil.get("input", [])}
    foliar = {
        x.get("kode"): x
        for x in (rencana.get("estimasi_referensi_jadam") or {}).get("input", [])
    }
    input_plan = {x.get("kode"): x for x in rencana.get("input", [])}
    specs = {
        "JMS": ("JADAM Soil Foundation Builder, 3 aplikasi acuan", soil_inputs.get("JMS", {}).get("total_siklus"), "Program tanah satu siklus"),
        "JLF": ("GC-JLF Soil Foundation, 3 aplikasi acuan", soil_inputs.get("GC_JLF", {}).get("total_siklus"), "Program tanah satu siklus; resep bahan baku tetap perlu dipilih"),
        "JS": ("Batas atas referensi untuk cadangan 1 aplikasi", foliar.get("JS", {}).get("per_aplikasi_max_liter"), "Cadangan 1 aplikasi; bukan total pemakaian sampai panen"),
        "JHS": ("Batas atas referensi untuk cadangan 1 aplikasi", foliar.get("JHS", {}).get("per_aplikasi_max_liter"), "Cadangan 1 aplikasi; varian herbal dipilih sesuai sasaran"),
        "JWA": ("Batas atas referensi untuk cadangan 1 aplikasi", foliar.get("JWA", {}).get("per_aplikasi_max_liter"), "Cadangan 1 aplikasi pendamping; bukan aplikasi mandiri"),
    }
    hasil = []
    for kode in ("JMS", "JLF", "JS", "JHS", "JWA"):
        nama, jumlah, cakupan = specs[kode]
        item = input_plan.get(kode, {})
        fase_dates = [
            (rencana.get("proyek") or {}).get("tanggal_mulai")
            for _ in []
        ]
        hari = min(
            (int(x.get("hari_pertama", 0)) for x in item.get("detail_fase", [])),
            default=0,
        )
        tanggal_penggunaan = (
            date.fromisoformat(rencana["proyek"]["tanggal_mulai"]) + timedelta(days=hari)
            if rencana.get("proyek", {}).get("tanggal_mulai") else None
        )
        lead_min = item.get("waktu_proses_hari_min")
        lead_max = item.get("waktu_proses_hari_max")
        tanggal_mulai = (
            tanggal_penggunaan - timedelta(days=int(lead_max))
            if tanggal_penggunaan and lead_max is not None else None
        )
        hasil.append({
            "kode": kode,
            "nama": item.get("nama", kode),
            "jumlah_rekomendasi_liter": round(float(jumlah), 3) if jumlah is not None else None,
            "dasar": nama,
            "cakupan": cakupan,
            "tanggal_penggunaan_pertama": tanggal_penggunaan.isoformat() if tanggal_penggunaan else None,
            "tanggal_mulai_produksi": tanggal_mulai.isoformat() if tanggal_mulai else None,
            "lead_time_hari_min": lead_min,
            "lead_time_hari_max": lead_max,
            "dapat_dihitung": jumlah is not None,
        })
    return hasil


def hitung_rekomendasi_stok_jadam(rencana: dict, batch_rows: list[dict]) -> list[dict]:
    """Bandingkan kebutuhan konsentrat terjadwal dengan stok batch yang layak dipakai."""
    hasil = []
    for item in rencana.get("input", []):
        kode = item["kode"]
        tersedia = round(sum(
            float(x.get("volume_tersedia_liter") or 0)
            for x in batch_rows
            if x.get("jenis") == kode and x.get("status") == "siap_digunakan"
        ), 3)
        target_stok = (rencana.get("persiapan_input") or {}).get("target_stok", {}).get(kode)
        rekomendasi_awal = next(
            (x.get("jumlah_rekomendasi_liter") for x in hitung_rekomendasi_persiapan_input_jadam(rencana) if x.get("kode") == kode),
            None,
        )
        kebutuhan_terjadwal = item.get("total_konsentrat_terjadwal_liter")
        kandidat = [float(x) for x in (kebutuhan_terjadwal, target_stok, rekomendasi_awal) if x is not None]
        kebutuhan = max(kandidat) if kandidat else None
        acuan = item.get("batch_acuan_liter")
        if kebutuhan is None:
            status, kurang, batch_tambahan, volume_produksi, bahan = "belum_dapat_dihitung", None, None, None, None
        else:
            kurang = round(max(0.0, float(kebutuhan) - tersedia), 3)
            batch_tambahan = (
                math.ceil(kurang / float(acuan))
                if kurang > 0 and acuan is not None and float(acuan) > 0 else 0
            )
            volume_produksi = (
                round(batch_tambahan * float(acuan), 3)
                if batch_tambahan is not None and acuan is not None and float(acuan) > 0 else None
            )
            bahan = (
                [
                    {"bahan": b["bahan"], "jumlah": round(float(b["jumlah"]) * batch_tambahan, 3), "satuan": b["satuan"]}
                    for b in item.get("bahan_resep", [])
                ] if batch_tambahan and item.get("bahan_resep") else []
            )
            status = "stok_mencukupi" if kurang <= 0 else "perlu_produksi" if batch_tambahan is not None else "resep_batch_belum_tersedia"
        hasil.append({
            "kode": kode,
            "nama": item.get("nama"),
            "kebutuhan_konsentrat_liter": kebutuhan,
            "kebutuhan_terjadwal_liter": kebutuhan_terjadwal,
            "target_stok_persiapan_liter": target_stok,
            "stok_layak_tersedia_liter": tersedia,
            "kekurangan_liter": kurang,
            "jumlah_batch_tambahan": batch_tambahan,
            "volume_produksi_disarankan_liter": volume_produksi,
            "bahan_produksi_disarankan": bahan,
            "status": status,
            "detail_fase": item.get("detail_fase", []),
            "catatan": "Stok hanya menjumlahkan batch berstatus siap digunakan. Rekomendasi produksi tidak menggantikan pemeriksaan mutu dan SOP.",
        })
    return hasil


def jadam_batch_out(x: JadamBatch) -> dict:
    hari_ini = date.today()
    if x.status_mutu == "tidak_layak":
        status = "tidak_layak"
    elif x.tanggal_siap is None or x.tanggal_siap > hari_ini or x.status_mutu != "layak":
        status = "menunggu_pemeriksaan"
    elif x.batas_pakai and x.batas_pakai < hari_ini:
        status = "melewati_batas_pakai"
    else:
        status = "siap_digunakan"
    return {**x.model_dump(), "status": status}


@app.get("/proyek/{proyek_id}/jadam/kebutuhan")
def kalkulator_kebutuhan_jadam(
    proyek_id: int,
    liter_per_1000m2: float,
    jumlah_aplikasi: int,
    user: User = Depends(user_aktif),
    session: Session = Depends(get_session),
):
    """Hitung volume larutan berdasarkan luas aktual; bukan rekomendasi dosis biologis."""
    p = proyek_milik(session, user, proyek_id)
    if liter_per_1000m2 <= 0 or jumlah_aplikasi < 1 or jumlah_aplikasi > 100:
        raise HTTPException(400, "Volume harus > 0 dan jumlah aplikasi 1-100")
    per_aplikasi = p.luas_m2 / 1000 * liter_per_1000m2
    total = per_aplikasi * jumlah_aplikasi
    return {
        "proyek": p.nama,
        "luas_m2": p.luas_m2,
        "liter_per_1000m2": liter_per_1000m2,
        "jumlah_aplikasi": jumlah_aplikasi,
        "volume_per_aplikasi_liter": round(per_aplikasi, 2),
        "total_volume_liter": round(total, 2),
        "catatan": "Masukkan volume larutan hasil kalibrasi alat semprot/aplikasi pada kondisi lahan aktual. Angka ini menghitung volume kerja, bukan dosis konsentrat atau jaminan efektivitas.",
    }


@app.get("/proyek/{proyek_id}/jadam/batch")
def daftar_batch_jadam(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    rows = session.exec(select(JadamBatch).where(JadamBatch.proyek_id == proyek_id).order_by(JadamBatch.tanggal_produksi.desc(), JadamBatch.id.desc())).all()
    return [{**jadam_batch_out(x), "volume_tersedia_liter": sisa_stok_batch(session, x)} for x in rows]


@app.get("/proyek/{proyek_id}/jadam/ringkasan-stok")
def ringkasan_stok_jadam(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tanaman = session.get(Tanaman, p.nama_tanaman)
    if not tanaman:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    rencana = pastikan_rencana_jadam(session, p, crop_dict(tanaman))
    rows = session.exec(select(JadamBatch).where(JadamBatch.proyek_id == proyek_id)).all()
    batch_out = [
        {**jadam_batch_out(x), "volume_tersedia_liter": sisa_stok_batch(session, x)}
        for x in rows
    ]
    persiapan = (rencana.get("persiapan_input") or {})
    rekomendasi = hitung_rekomendasi_persiapan_input_jadam(rencana)
    rekomendasi_by_code = {x["kode"]: x for x in rekomendasi}
    stok_per_input = hitung_rekomendasi_stok_jadam(rencana, batch_out)
    for item in stok_per_input:
        code = item["kode"]
        item["rekomendasi_awal_liter"] = rekomendasi_by_code.get(code, {}).get("jumlah_rekomendasi_liter")
        override = persiapan.get("jumlah_rencana_liter", {}).get(code)
        if override is not None:
            item["volume_produksi_disarankan_liter"] = round(float(override), 3)
            item["status"] = "rencana_diedit"
        item["tanggal_mulai_produksi_rencana"] = persiapan.get("tanggal_mulai_produksi", {}).get(code) or rekomendasi_by_code.get(code, {}).get("tanggal_mulai_produksi")
    return {
        "proyek_id": proyek_id,
        "tanaman": rencana["proyek"]["tanaman"],
        "luas_m2": rencana["proyek"]["luas_m2"],
        "per_input": stok_per_input,
        "rekomendasi_persiapan": rekomendasi,
        "catatan": "Rekomendasi awal untuk persediaan; bukan dosis aplikasi. Nilai JS/JHS/JWA adalah cadangan 1 aplikasi referensi, bukan prediksi jumlah aplikasi sampai panen.",
    }


@app.post("/proyek/{proyek_id}/jadam/batch", status_code=201)
def tambah_batch_jadam(proyek_id: int, data: JadamBatchIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    if data.jenis in ("JS", "JWA"):
        kebijakan = session.exec(
            select(JadamProductionPolicy).where(
                JadamProductionPolicy.user_id == user.id,
                JadamProductionPolicy.jenis == data.jenis,
                JadamProductionPolicy.aktif == True,
            )
        ).all()
        aman = any(
            x.operator_terlatih and x.sop_kimia_terverifikasi and x.sds_tersedia
            for x in kebijakan
        )
        if not aman:
            raise HTTPException(
                403,
                f"Produksi {data.jenis} diblokir: aktifkan kebijakan dengan operator terlatih, SOP kimia terverifikasi, dan SDS tersedia terlebih dahulu."
            )
    produksi = data.tanggal_produksi or date.today()
    if data.perkiraan_siap and data.perkiraan_siap < produksi:
        raise HTTPException(400, "Perkiraan tanggal siap tidak boleh sebelum tanggal produksi")
    if data.tanggal_siap and data.tanggal_siap < produksi:
        raise HTTPException(400, "Tanggal siap tidak boleh sebelum tanggal produksi")
    if data.batas_pakai and data.tanggal_siap and data.batas_pakai < data.tanggal_siap:
        raise HTTPException(400, "Batas pakai tidak boleh sebelum tanggal siap")
    x = JadamBatch(proyek_id=proyek_id, **data.model_dump(exclude={"tanggal_produksi"}), tanggal_produksi=produksi)
    session.add(x)
    session.commit()
    session.refresh(x)
    return jadam_batch_out(x)


@app.patch("/proyek/{proyek_id}/jadam/batch/{batch_id}")
def periksa_batch_jadam(proyek_id: int, batch_id: int, data: JadamBatchIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    x = session.get(JadamBatch, batch_id)
    if not x or x.proyek_id != proyek_id:
        raise HTTPException(404, "Batch JADAM tidak ditemukan")
    if data.jenis != x.jenis or data.volume_liter != x.volume_liter or (data.tanggal_produksi or x.tanggal_produksi) != x.tanggal_produksi:
        raise HTTPException(400, "Jenis, volume, dan tanggal produksi batch tidak dapat diubah melalui pemeriksaan")
    if data.tanggal_siap and data.tanggal_siap < x.tanggal_produksi:
        raise HTTPException(400, "Tanggal siap tidak boleh sebelum tanggal produksi")
    if data.batas_pakai and data.tanggal_siap and data.batas_pakai < data.tanggal_siap:
        raise HTTPException(400, "Batas pakai tidak boleh sebelum tanggal siap")
    x.nama_batch, x.perkiraan_siap = data.nama_batch, data.perkiraan_siap
    x.tanggal_siap, x.batas_pakai = data.tanggal_siap, data.batas_pakai
    x.status_mutu, x.kondisi_simpan, x.catatan = data.status_mutu, data.kondisi_simpan, data.catatan
    session.add(x)
    session.commit()
    session.refresh(x)
    return jadam_batch_out(x)


@app.delete("/proyek/{proyek_id}/jadam/batch/{batch_id}")
def hapus_batch_jadam(proyek_id: int, batch_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    x = session.get(JadamBatch, batch_id)
    if not x or x.proyek_id != proyek_id:
        raise HTTPException(404, "Batch JADAM tidak ditemukan")
    if session.exec(select(JadamAplikasi).where(JadamAplikasi.batch_id == batch_id)).first():
        raise HTTPException(409, "Batch sudah tercatat dalam aplikasi; hapus/ubah catatan aplikasi terlebih dahulu")
    session.delete(x)
    session.commit()
    return {"ok": True}


@app.get("/proyek/{proyek_id}/jadam/aplikasi")
def daftar_aplikasi_jadam(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    rows = session.exec(select(JadamAplikasi).where(JadamAplikasi.proyek_id == proyek_id).order_by(JadamAplikasi.tanggal.desc(), JadamAplikasi.id.desc())).all()
    hasil = []
    for row in rows:
        mutasi = session.exec(select(JadamMutasiStok).where(JadamMutasiStok.aplikasi_id == row.id)).first()
        batch = session.get(JadamBatch, mutasi.batch_id) if mutasi else None
        hasil.append({
            **row.model_dump(),
            "batch_id": batch.id if batch else None,
            "nama_batch": batch.nama_batch if batch else None,
            "volume_batch_liter": mutasi.volume_keluar_liter if mutasi else None,
        })
    return hasil


@app.post("/proyek/{proyek_id}/jadam/aplikasi", status_code=201)
def catat_aplikasi_jadam(proyek_id: int, data: JadamAplikasiIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    batch = None
    if data.batch_id:
        batch = session.get(JadamBatch, data.batch_id)
        if not batch or batch.proyek_id != proyek_id:
            raise HTTPException(404, "Batch JADAM tidak ditemukan pada projek ini")
        if batch.jenis != data.jenis:
            raise HTTPException(400, "Jenis input tidak sama dengan batch yang dipilih")
        if jadam_batch_out(batch)["status"] != "siap_digunakan":
            raise HTTPException(400, "Batch belum dinyatakan layak dan siap digunakan")
        if data.volume_batch_liter is None:
            raise HTTPException(400, "Isi volume konsentrat yang diambil dari batch")
        tersedia = sisa_stok_batch(session, batch)
        if data.volume_batch_liter > tersedia + 1e-9:
            raise HTTPException(400, f"Stok batch tidak cukup. Tersedia {tersedia} liter.")
    elif data.volume_batch_liter is not None:
        raise HTTPException(400, "Pilih batch sumber sebelum mengisi volume konsentrat batch")

    x = JadamAplikasi(
        proyek_id=proyek_id,
        **data.model_dump(exclude={"tanggal", "volume_batch_liter"}),
        tanggal=data.tanggal or date.today()
    )
    session.add(x)
    session.flush()
    if batch is not None:
        session.add(JadamMutasiStok(
            proyek_id=proyek_id,
            batch_id=batch.id,
            aplikasi_id=x.id,
            volume_keluar_liter=data.volume_batch_liter,
            tanggal=x.tanggal,
        ))
    session.commit()
    session.refresh(x)
    return {**x.model_dump(), "volume_batch_liter": data.volume_batch_liter}


@app.get("/proyek/{proyek_id}/jadam/evaluasi")
def evaluasi_jadam_proyek(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    """Ringkasan realisasi dan pengamatan per input; bukan penilaian efektivitas otomatis."""
    proyek_milik(session, user, proyek_id)
    rows = session.exec(
        select(JadamAplikasi)
        .where(JadamAplikasi.proyek_id == proyek_id)
        .order_by(JadamAplikasi.tanggal, JadamAplikasi.id)
    ).all()
    ringkasan = {}
    plan_row = session.get(RencanaJadam, proyek_id)
    planned = {
        item["kode"]: item
        for item in (plan_row.data.get("input", []) if plan_row else [])
    }
    # Sertakan semua input yang direncanakan, termasuk yang belum pernah diaplikasikan.
    for kode, target in planned.items():
        ringkasan[kode] = {
            "jenis": kode,
            "jumlah_aplikasi": 0,
            "total_larutan_kerja_liter": 0.0,
            "total_konsentrat_keluar_liter": 0.0,
            "tanggal_aplikasi_terakhir": None,
            "pengamatan": [],
        }
    for row in rows:
        item = ringkasan.setdefault(row.jenis, {
            "jenis": row.jenis,
            "jumlah_aplikasi": 0,
            "total_larutan_kerja_liter": 0.0,
            "total_konsentrat_keluar_liter": 0.0,
            "tanggal_aplikasi_terakhir": None,
            "pengamatan": [],
        })
        item["jumlah_aplikasi"] += 1
        item["total_larutan_kerja_liter"] += float(row.volume_liter)
        item["tanggal_aplikasi_terakhir"] = row.tanggal.isoformat()
        if row.hasil_pengamatan.strip():
            item["pengamatan"].append({
                "tanggal": row.tanggal.isoformat(),
                "hasil": row.hasil_pengamatan,
                "sasaran": row.sasaran,
                "dasar_aplikasi": row.dasar_aplikasi,
            })
        mutasi = session.exec(
            select(JadamMutasiStok).where(JadamMutasiStok.aplikasi_id == row.id)
        ).first()
        if mutasi:
            item["total_konsentrat_keluar_liter"] += float(mutasi.volume_keluar_liter)
    hasil = []
    for item in ringkasan.values():
        item["total_larutan_kerja_liter"] = round(item["total_larutan_kerja_liter"], 3)
        item["total_konsentrat_keluar_liter"] = round(item["total_konsentrat_keluar_liter"], 3)
        target = planned.get(item["jenis"], {})
        target_larutan = target.get("estimasi_total_larutan_liter")
        target_konsentrat = target.get("total_konsentrat_terjadwal_liter")
        item["rencana_larutan_kerja_liter"] = target_larutan
        item["rencana_konsentrat_liter"] = target_konsentrat
        item["selisih_larutan_kerja_liter"] = (
            round(item["total_larutan_kerja_liter"] - float(target_larutan), 3)
            if target_larutan is not None else None
        )
        item["selisih_konsentrat_liter"] = (
            round(item["total_konsentrat_keluar_liter"] - float(target_konsentrat), 3)
            if target_konsentrat is not None else None
        )
        item["persentase_realisasi_larutan"] = (
            round(item["total_larutan_kerja_liter"] / float(target_larutan) * 100, 1)
            if target_larutan is not None and float(target_larutan) > 0 else None
        )
        hasil.append(item)
    return {
        "proyek_id": proyek_id,
        "jumlah_catatan_aplikasi": len(rows),
        "per_input": hasil,
        "catatan": "Ringkasan ini merekap volume dan pengamatan yang dicatat operator. Efektivitas agronomis harus dinilai dari kondisi tanaman, petak pembanding, cuaca, dan hasil panen; bukan dari volume aplikasi saja.",
    }


@app.delete("/proyek/{proyek_id}/jadam/aplikasi/{aplikasi_id}")
def hapus_aplikasi_jadam(proyek_id: int, aplikasi_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    x = session.get(JadamAplikasi, aplikasi_id)
    if not x or x.proyek_id != proyek_id:
        raise HTTPException(404, "Catatan aplikasi tidak ditemukan")
    mutasi = session.exec(select(JadamMutasiStok).where(JadamMutasiStok.aplikasi_id == aplikasi_id)).all()
    for item in mutasi:
        session.delete(item)
    session.delete(x)
    session.commit()
    return {"ok": True}


KATEGORI_BIAYA = ["benih", "input_jadam", "tenaga_kerja", "air", "alat", "lahan", "pascapanen", "lainnya"]
PETA_ESTIMASI = {"Benih": "benih", "Input JADAM": "input_jadam", "Tenaga kerja": "tenaga_kerja", "Air": "air"}


class Panen(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    proyek_id: int = Field(foreign_key="proyek.id", index=True)
    tanggal: date
    jenis: str = "utama"  # utama = hasil tanaman, limbah = olahan limbah (kompos, pakan, dll.)
    jumlah_kg: float
    terjual_kg: float
    harga_per_kg: float
    catatan: str = ""


class PanenIn(SQLModel):
    tanggal: Optional[date] = None
    jenis: Literal["utama", "limbah"] = "utama"
    jumlah_kg: float = Field(gt=0)
    terjual_kg: float = Field(ge=0)
    harga_per_kg: float = Field(ge=0)
    catatan: str = ""


@app.get("/proyek/{proyek_id}/panen")
def daftar_panen(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    return session.exec(select(Panen).where(Panen.proyek_id == proyek_id).order_by(Panen.tanggal.desc(), Panen.id.desc())).all()


@app.post("/proyek/{proyek_id}/panen", status_code=201)
def tambah_panen(proyek_id: int, data: PanenIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    proyek_milik(session, user, proyek_id)
    if data.terjual_kg > data.jumlah_kg:
        raise HTTPException(400, "Jumlah terjual tidak boleh melebihi jumlah yang dihasilkan")
    x = Panen(proyek_id=proyek_id, tanggal=data.tanggal or date.today(), jenis=data.jenis, jumlah_kg=data.jumlah_kg,
              terjual_kg=data.terjual_kg, harga_per_kg=data.harga_per_kg, catatan=data.catatan.strip())
    session.add(x)
    session.commit()
    session.refresh(x)
    return x


@app.delete("/panen/{item_id}")
def hapus_panen(item_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    return hapus_item(session, user, Panen, item_id)


@app.get("/proyek/{proyek_id}/laporan")
def laporan(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tn = session.get(Tanaman, p.nama_tanaman)
    if not tn:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    a = hitung_estimasi(session, p, tn)
    est = a["keuntungan"]["normal"]
    est_biaya = a["biaya"]["total"]

    est_kat = {k: 0 for k in KATEGORI_BIAYA}
    for label, v in a["biaya"]["rincian"].items():
        for awal, kat in PETA_ESTIMASI.items():
            if label.startswith(awal):
                est_kat[kat] = v
    est_kat["pascapanen"] = a["biaya"].get("pascapanen", 0)
    est_kat["lainnya"] = a["biaya"]["tak_terduga"]

    akt_kat = {k: 0.0 for k in KATEGORI_BIAYA}
    for b in session.exec(select(BiayaAktual).where(BiayaAktual.proyek_id == p.id)).all():
        akt_kat[b.kategori] = akt_kat.get(b.kategori, 0) + b.jumlah

    panen = session.exec(select(Panen).where(Panen.proyek_id == p.id)).all()
    utama = [x for x in panen if x.jenis == "utama"]
    limbah = [x for x in panen if x.jenis == "limbah"]
    kg_panen = sum(x.jumlah_kg for x in utama)
    kg_jual = sum(x.terjual_kg for x in utama)
    pend_utama = sum(x.terjual_kg * x.harga_per_kg for x in utama)
    pend_limbah = sum(x.terjual_kg * x.harga_per_kg for x in limbah)
    biaya = sum(akt_kat.values())
    pendapatan = pend_utama + pend_limbah
    laba = pendapatan - biaya
    susut = round((kg_panen - kg_jual) / kg_panen * 100, 1) if kg_panen else None

    temuan = []
    if not utama:
        temuan.append("Belum ada catatan panen hasil utama, laporan ini masih sementara.")
    else:
        if kg_panen < 0.8 * est["panen_kg"]:
            temuan.append(f"Hasil panen {round((1 - kg_panen / est['panen_kg']) * 100)}% di bawah estimasi. Periksa jadwal JLF/JS, hama, dan ketersediaan air pada jurnal.")
        if susut is not None and susut > 15:
            temuan.append(f"Susut/afkir {susut}%. Pertimbangkan mengolah hasil afkir menjadi produk bernilai tambah atau pakan.")
        if not limbah:
            temuan.append("Belum ada pendapatan dari olahan limbah. Lihat rekomendasi pengolahan limbah pada hasil analisis.")
    for k in KATEGORI_BIAYA:
        if est_kat[k] > 0 and akt_kat[k] > est_kat[k] * 1.2:
            temuan.append(f"Biaya {k.replace('_', ' ')} {round((akt_kat[k] / est_kat[k] - 1) * 100)}% di atas estimasi.")
    if utama and laba < 0:
        temuan.append("Projek rugi. Tinjau biaya terbesar dan harga jual realisasi.")

    anggaran_rows = session.exec(
        select(AnggaranProyek).where(AnggaranProyek.proyek_id == p.id)
        .order_by(AnggaranProyek.kategori, AnggaranProyek.fase, AnggaranProyek.id)
    ).all()
    biaya_tertaut = session.exec(
        select(BiayaAktual).where(BiayaAktual.proyek_id == p.id, BiayaAktual.anggaran_id.is_not(None))
    ).all()
    aktual_per_anggaran: dict[int, float] = {}
    for biaya_item in biaya_tertaut:
        aktual_per_anggaran[biaya_item.anggaran_id] = aktual_per_anggaran.get(biaya_item.anggaran_id, 0.0) + biaya_item.jumlah

    return {
        "proyek": p,
        "tanaman": a["tanaman"]["nama"],
        "jadwal": a["jadwal"],
        "estimasi": {"panen_kg": est["panen_kg"], "pendapatan": est["pendapatan"], "biaya": est_biaya, "laba": est["laba"]},
        "aktual": {
            "panen_kg": round(kg_panen, 1), "terjual_kg": round(kg_jual, 1),
            "pendapatan_utama": round(pend_utama), "pendapatan_limbah": round(pend_limbah),
            "pendapatan": round(pendapatan), "biaya": round(biaya), "laba": round(laba),
            "roi_persen": round(laba / biaya * 100, 1) if biaya else None,
            "harga_rata_rata": round(pend_utama / kg_jual) if kg_jual else None,
            "biaya_per_kg": round(biaya / kg_panen) if kg_panen else None,
            "susut_persen": susut,
        },
        "biaya_kategori": [{"kategori": k, "estimasi": est_kat[k], "aktual": round(akt_kat[k]),
                            "selisih": round(akt_kat[k] - est_kat[k])} for k in KATEGORI_BIAYA],
        "anggaran_rinci": {
            "items": [
                {
                    **x.model_dump(),
                    "total_estimasi": hitung_total_anggaran(x.jumlah, x.harga_satuan),
                    "aktual_tertaut": round(aktual_per_anggaran.get(x.id, 0.0), 2),
                    "selisih": round(hitung_total_anggaran(x.jumlah, x.harga_satuan) - aktual_per_anggaran.get(x.id, 0.0), 2),
                }
                for x in anggaran_rows
            ],
            "total_estimasi": round(sum(hitung_total_anggaran(x.jumlah, x.harga_satuan) for x in anggaran_rows), 2),
            "total_aktual_tertaut": round(sum(aktual_per_anggaran.values()), 2),
        },
        "temuan": temuan,
    }


# ---------- Tahap 6a: Bot Telegram ----------
TELEGRAM_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
BOT_USERNAME = os.getenv("TELEGRAM_BOT_USERNAME", "").lstrip("@")
APP_URL = os.getenv("APP_URL", "http://localhost:3000")
TG_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
ZONA_OK = ("Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura")  # WIB, WITA, WIT


class PengaturanNotif(SQLModel, table=True):
    user_id: int = Field(foreign_key="user.id", primary_key=True)
    chat_id: Optional[int] = Field(default=None, sa_column=Column(BigInteger, index=True, nullable=True))
    kode_tautan: Optional[str] = Field(default=None, index=True)
    kode_dibuat: Optional[datetime] = None  # UTC (aware)
    aktif: bool = True
    jam: str = "06:00"
    zona: str = "Asia/Jakarta"
    sertakan_besok: bool = True
    hanya_jika_ada_tugas: bool = True
    terakhir_kirim: Optional[date] = None


class NotifIn(SQLModel):
    aktif: bool
    jam: str
    zona: Literal["Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura"]
    sertakan_besok: bool
    hanya_jika_ada_tugas: bool


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt: datetime) -> datetime:
    """SQLite bisa mengembalikan datetime tanpa tzinfo; anggap UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def ambil_pengaturan(s: Session, user_id: int) -> PengaturanNotif:
    ps = s.get(PengaturanNotif, user_id)
    if not ps:
        try:
            s.add(PengaturanNotif(user_id=user_id))
            s.commit()
        except IntegrityError:  # request paralel sudah membuatnya
            s.rollback()
        ps = s.get(PengaturanNotif, user_id)
    return ps


def pengaturan_out(ps: PengaturanNotif) -> dict:
    valid = bool(ps.kode_tautan and ps.kode_dibuat and _utc_now() - _aware(ps.kode_dibuat) <= timedelta(minutes=15))
    return {
        "bot_aktif": bool(TELEGRAM_TOKEN), "bot_username": BOT_USERNAME, "terhubung": ps.chat_id is not None,
        "aktif": ps.aktif, "jam": ps.jam, "zona": ps.zona, "sertakan_besok": ps.sertakan_besok,
        "hanya_jika_ada_tugas": ps.hanya_jika_ada_tugas,
        "kode": ps.kode_tautan if valid else None,
        "link_tautan": f"https://t.me/{BOT_USERNAME}?start={ps.kode_tautan}" if valid and BOT_USERNAME else None,
    }


def kirim_telegram(chat_id: int, teks: str) -> bool:
    if not TELEGRAM_TOKEN:
        return False
    try:
        r = httpx.post(f"{TG_API}/sendMessage", json={"chat_id": chat_id, "text": teks, "disable_web_page_preview": True}, timeout=15)
        if r.status_code != 200:
            print("Telegram gagal kirim:", r.status_code, r.text[:200])
            return False
        return True
    except httpx.HTTPError as e:  # jangan cetak e: bisa memuat URL berisi token
        print("Telegram error jaringan:", type(e).__name__)
        return False


def susun_pesan(s: Session, ps: PengaturanNotif) -> Optional[str]:
    """Pesan agenda sesuai pengaturan pengguna; None jika tidak ada tugas."""
    hari = datetime.now(ZoneInfo(ps.zona)).date()
    batas = hari + timedelta(days=1 if ps.sertakan_besok else 0)
    grup: dict = {"terlambat": [], "hari_ini": [], "besok": []}
    for p in s.exec(select(Proyek).where(Proyek.user_id == ps.user_id)).all():
        for t in pastikan_tugas(s, p):
            if t.selesai or t.tanggal > batas:
                continue
            k = "terlambat" if t.tanggal < hari else "hari_ini" if t.tanggal == hari else "besok"
            grup[k].append(f"• {t.fase} — {p.nama}" + (f" ({t.tanggal.strftime('%d/%m')})" if k == "terlambat" else ""))
    if not any(grup.values()):
        return None
    out = [f"🌾 Platform Rojokoyo — {hari.strftime('%d/%m/%Y')}"]
    for k, judul in (("terlambat", "⚠ Terlambat"), ("hari_ini", "📌 Hari ini"), ("besok", "📅 Besok")):
        if grup[k]:
            out.append(f"
{judul} ({len(grup[k])})")
            out += grup[k][:10]
            if len(grup[k]) > 10:
                out.append(f"…dan {len(grup[k]) - 10} lainnya")
    out.append(f"
Buka: {APP_URL}/agenda")
    return "
".join(out)


BANTUAN = "Perintah:
/hariini - kirim agenda sekarang
/stop - putuskan Telegram dari akun

Pengaturan jam kirim ada di aplikasi (menu Notifikasi)."


def tangani_pesan(chat_id: int, teks: str):
    perintah, _, arg = teks.strip().partition(" ")
    perintah = perintah.split("@")[0].lower()
    with Session(engine) as s:
        if perintah == "/start":
            arg = arg.strip()
            if not arg:
                kirim_telegram(chat_id, "Halo! Untuk menghubungkan, buka aplikasi Platform Rojokoyo → Notifikasi → Hubungkan Telegram.")
                return
            ps = s.exec(select(PengaturanNotif).where(PengaturanNotif.kode_tautan == arg)).first()
            if not ps or not ps.kode_dibuat or _utc_now() - _aware(ps.kode_dibuat) > timedelta(minutes=15):
                kirim_telegram(chat_id, "Kode tidak valid atau sudah kedaluwarsa. Buat kode baru di aplikasi.")
                return
            for lain in s.exec(select(PengaturanNotif).where(PengaturanNotif.chat_id == chat_id)).all():
                lain.chat_id = None  # satu chat hanya untuk satu akun
                s.add(lain)
            ps.chat_id, ps.kode_tautan, ps.kode_dibuat = chat_id, None, None
            s.add(ps)
            s.commit()
            kirim_telegram(chat_id, "✅ Terhubung! Atur jam dan isi pengingat di aplikasi.

" + BANTUAN)
            return
        ps = s.exec(select(PengaturanNotif).where(PengaturanNotif.chat_id == chat_id)).first()
        if not ps:
            kirim_telegram(chat_id, "Chat ini belum terhubung. Buka aplikasi → Notifikasi → Hubungkan Telegram.")
        elif perintah == "/hariini":
            kirim_telegram(chat_id, susun_pesan(s, ps) or "✅ Tidak ada tugas yang menunggu.")
        elif perintah == "/stop":
            ps.chat_id = None
            s.add(ps)
            s.commit()
            kirim_telegram(chat_id, "Telegram diputuskan dari akun Anda.")
        else:
            kirim_telegram(chat_id, BANTUAN)


async def telegram_poll():
    """Long polling: tidak butuh URL publik. Semua masalah dicetak ke terminal backend."""
    global BOT_USERNAME
    offset = None
    async with httpx.AsyncClient(timeout=40) as c:
        try:
            me = (await c.get(f"{TG_API}/getMe")).json()
            if me.get("ok"):
                nama = me["result"]["username"]
                if BOT_USERNAME and BOT_USERNAME.lower() != nama.lower():
                    print(f"Telegram: PERINGATAN TELEGRAM_BOT_USERNAME ({BOT_USERNAME}) berbeda dengan bot dari token (@{nama}). Memakai @{nama}.")
                BOT_USERNAME = nama  # link tautan selalu cocok dengan token
                print(f"Telegram: bot @{nama} siap menerima pesan (polling)")
            else:
                print("Telegram: TOKEN DITOLAK:", me.get("description"), "- periksa TELEGRAM_BOT_TOKEN")
            await c.post(f"{TG_API}/deleteWebhook")
        except httpx.HTTPError as e:
            print("Telegram: tidak bisa menghubungi api.telegram.org:", type(e).__name__, "- cek internet/firewall/VPN")
        while True:
            try:
                data = (await c.get(f"{TG_API}/getUpdates", params={"timeout": 25, "offset": offset})).json()
                if not data.get("ok"):
                    kode = data.get("error_code")
                    print("Telegram getUpdates ditolak:", kode, data.get("description"))
                    if kode == 409:
                        print("  -> ada proses backend lain memakai token yang sama; tutup terminal uvicorn yang lama.")
                    await asyncio.sleep(10)
                    continue
                for u in data.get("result", []):
                    offset = u["update_id"] + 1
                    m = u.get("message")
                    if m and m.get("text"):
                        print("Telegram: menerima", m["text"].split(" ")[0], "dari chat", m["chat"]["id"])
                        await asyncio.to_thread(tangani_pesan, m["chat"]["id"], m["text"])
            except asyncio.CancelledError:
                raise
            except Exception as e:
                print("Telegram polling error:", type(e).__name__)
                await asyncio.sleep(5)


def kirim_terjadwal():
    with Session(engine) as s:
        daftar = s.exec(select(PengaturanNotif).where(PengaturanNotif.aktif == True, PengaturanNotif.chat_id.is_not(None))).all()  # noqa: E712
        for ps in daftar:
            now = datetime.now(ZoneInfo(ps.zona))
            jam, menit = map(int, ps.jam.split(":"))
            selisih = now.hour * 60 + now.minute - (jam * 60 + menit)
            if ps.terakhir_kirim == now.date() or not (0 <= selisih < 180):  # jendela susulan 3 jam
                continue
            teks = susun_pesan(s, ps)
            if teks is None and not ps.hanya_jika_ada_tugas:
                teks = "✅ Tidak ada tugas yang menunggu hari ini."
            if teks is not None and not kirim_telegram(ps.chat_id, teks):
                continue  # gagal: coba lagi pada putaran berikutnya
            ps.terakhir_kirim = now.date()
            s.add(ps)
            s.commit()


async def penjadwal():
    while True:
        try:
            await asyncio.to_thread(kirim_terjadwal)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            print("Penjadwal error:", type(e).__name__, e)
        await asyncio.sleep(60)


@app.get("/notifikasi")
def get_notifikasi(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    return pengaturan_out(ambil_pengaturan(session, user.id))


@app.put("/notifikasi")
def ubah_notifikasi(data: NotifIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", data.jam):
        raise HTTPException(400, "Format jam harus HH:MM")
    ps = ambil_pengaturan(session, user.id)
    ps.aktif, ps.jam, ps.zona = data.aktif, data.jam, data.zona
    ps.sertakan_besok, ps.hanya_jika_ada_tugas = data.sertakan_besok, data.hanya_jika_ada_tugas
    now = datetime.now(ZoneInfo(data.zona))
    h, m = map(int, data.jam.split(":"))
    ps.terakhir_kirim = now.date() if h * 60 + m <= now.hour * 60 + now.minute else None  # jam baru sudah lewat: mulai besok
    session.add(ps)
    session.commit()
    return pengaturan_out(ps)


@app.post("/notifikasi/kode")
def buat_kode_tautan(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    if not TELEGRAM_TOKEN:
        raise HTTPException(400, "Bot belum dikonfigurasi di server (TELEGRAM_BOT_TOKEN)")
    ps = ambil_pengaturan(session, user.id)
    ps.kode_tautan, ps.kode_dibuat = secrets.token_urlsafe(8), _utc_now()
    session.add(ps)
    session.commit()
    return pengaturan_out(ps)


@app.post("/notifikasi/tes")
def tes_notifikasi(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    ps = ambil_pengaturan(session, user.id)
    if not TELEGRAM_TOKEN or ps.chat_id is None:
        raise HTTPException(400, "Telegram belum terhubung")
    teks = susun_pesan(session, ps) or "✅ Tes berhasil. Saat ini tidak ada tugas yang menunggu."
    if not kirim_telegram(ps.chat_id, teks):
        raise HTTPException(502, "Gagal mengirim ke Telegram, cek log backend")
    return {"ok": True}


@app.delete("/notifikasi/tautan")
def putus_telegram(user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    ps = ambil_pengaturan(session, user.id)
    ps.chat_id = None
    session.add(ps)
    session.commit()
    return pengaturan_out(ps)


# ---------- Kalkulator bibit ----------
class BibitIn(SQLModel):
    panjang_m: Optional[float] = Field(default=None, gt=0)
    lebar_m: Optional[float] = Field(default=None, gt=0)
    lebar_bedeng_cm: Optional[float] = Field(default=None, gt=0)
    lebar_parit_cm: Optional[float] = Field(default=None, ge=0)
    jarak_dalam_baris_cm: Optional[float] = Field(default=None, gt=0)
    jarak_antar_baris_cm: Optional[float] = Field(default=None, gt=0)
    cadangan_persen: Optional[float] = Field(default=None, ge=0)
    daya_kecambah_persen: Optional[float] = Field(default=None, gt=0, le=100)
    persen_hidup_semai: Optional[float] = Field(default=None, gt=0, le=100)


BIBIT_KUNCI = ("panjang_m", "lebar_m", "lebar_bedeng_cm", "lebar_parit_cm", "jarak_dalam_baris_cm",
               "jarak_antar_baris_cm", "cadangan_persen", "daya_kecambah_persen", "persen_hidup_semai")


class TanamProyek(SQLModel, table=True):
    """Pengaturan tanam yang disimpan per projek (menimpa bawaan tanaman)."""
    proyek_id: int = Field(foreign_key="proyek.id", primary_key=True)
    data: dict = Field(default_factory=dict, sa_column=Column(JSON))


def konfigurasi_tanam(session: Session, p: Proyek, crop: dict):
    param = dict(crop.get("tanam") or TANAM_DEFAULT)
    row = session.get(TanamProyek, p.id)
    simpan = row.data if row else {}
    param.update({k: v for k, v in simpan.items() if k not in ("panjang_m", "lebar_m")})
    return param, simpan.get("panjang_m"), simpan.get("lebar_m")


def bibit_proyek(session: Session, p: Proyek, crop: dict):
    param, pj, lb = konfigurasi_tanam(session, p, crop)
    try:
        return hitung_bibit(p.luas_m2, param, pj, lb)
    except ValueError:
        return None


def hitung_estimasi(session: Session, p: Proyek, tn: Tanaman) -> dict:
    """Satu pintu estimasi: dipakai halaman analisis, ringkasan, dan laporan."""
    crop = crop_dict(tn)
    bibit = bibit_proyek(session, p, crop)
    ket = "tersimpan di projek" if session.get(TanamProyek, p.id) else "bawaan tanaman"
    hasil = analisis(p.luas_m2, p.sumber_air, p.tanggal_mulai, crop, params_dict(session), bibit, ket)
    hasil["bibit"] = bibit
    return hasil


@app.post("/proyek/{proyek_id}/bibit")
def kebutuhan_bibit(proyek_id: int, data: BibitIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tn = session.get(Tanaman, p.nama_tanaman)
    if not tn:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    param, pj, lb = konfigurasi_tanam(session, p, crop_dict(tn))
    for k in BIBIT_KUNCI[2:]:
        v = getattr(data, k)
        if v is not None:
            param[k] = v
    if "panjang_m" in data.model_fields_set or "lebar_m" in data.model_fields_set:
        pj, lb = data.panjang_m, data.lebar_m  # dikirim eksplisit (null = kembali ke mode luas)
    try:
        hasil = hitung_bibit(p.luas_m2, param, pj, lb)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"proyek": {"nama": p.nama, "luas_m2": p.luas_m2}, "tanaman": tn.nama, "jenis": tn.jenis,
            "bawaan": {**param, "panjang_m": pj, "lebar_m": lb},
            "tersimpan": session.get(TanamProyek, p.id) is not None, "hasil": hasil}


@app.put("/proyek/{proyek_id}/tanam")
def simpan_tanam(proyek_id: int, data: BibitIn, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    tn = session.get(Tanaman, p.nama_tanaman)
    if not tn:
        raise HTTPException(404, "Data tanaman tidak ditemukan")
    simpan = {k: getattr(data, k) for k in BIBIT_KUNCI if getattr(data, k) is not None}
    param = dict(crop_dict(tn).get("tanam") or TANAM_DEFAULT)
    param.update({k: v for k, v in simpan.items() if k not in ("panjang_m", "lebar_m")})
    try:
        hitung_bibit(p.luas_m2, param, simpan.get("panjang_m"), simpan.get("lebar_m"))  # validasi
    except ValueError as e:
        raise HTTPException(400, str(e))
    row = session.get(TanamProyek, p.id) or TanamProyek(proyek_id=p.id)
    row.data = simpan
    session.add(row)
    session.commit()
    return {"ok": True}


@app.delete("/proyek/{proyek_id}/tanam")
def reset_tanam(proyek_id: int, user: User = Depends(user_aktif), session: Session = Depends(get_session)):
    p = proyek_milik(session, user, proyek_id)
    row = session.get(TanamProyek, p.id)
    if row:
        session.delete(row)
        session.commit()
    return {"ok": True}
