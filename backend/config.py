"""Konfigurasi teras TUAH AI.

Semua laluan fail dan pemalar identiti dikumpul di sini supaya modul lain
tidak mengandaikan lokasi cakera atau zon waktu.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"


def _muat_env(laluan: Path) -> None:
    """Baca .env projek tanpa kebergantungan luar. Pemboleh ubah sedia ada menang."""
    if not laluan.exists():
        return
    for baris in laluan.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        kunci = kunci.strip()
        nilai = nilai.strip().strip('"').strip("'")
        if kunci and kunci not in os.environ:
            os.environ[kunci] = nilai


_muat_env(ROOT / ".env")

# Vercel: sistem fail fungsi adalah BACA-SAHaja kecuali /tmp, dan setiap
# contoh fungsi mempunyai /tmp tersendiri (tidak dikongsi, hilang selepas
# contoh dimatikan). Tanpa ini, `store.py` gagal mencipta direktori data semasa
# import dan fungsi tidak dapat bermula. Tetapan tempatan tidak berubah kerana
# VERCEL hanya wujud dalam persekitaran Vercel.
_LALUAN_DATA_LALAI = Path(tempfile.gettempdir()) / "tuah" if os.environ.get("VERCEL") else ROOT / "data"

DATA_DIR = Path(os.environ.get("TUAH_DATA_DIR", _LALUAN_DATA_LALAI))
DB_PATH = Path(os.environ.get("TUAH_DB", DATA_DIR / "tuah.db"))

# CORS lalai KOSONG: TIADA asal rentas disenangi. TUAH menyajikan kotak hadapan
# dari asal yang sama, jadi CORS tidak perlu. Ganti hanya jika Tuan benar-benar
# menyajikan klien dari asal lain (TUAH_CORS_ORIGINS=...). CORS bukan kawalan
# rangkaian: jika pelayan didedahkan, gunakan Tailscale (disulitkan) atau
# proksi TLS yang disahkan — bukan 0.0.0.0 kosong pada LAN.
CORS_ORIGINS: list[str] = [
    asal.strip()
    for asal in os.environ.get("TUAH_CORS_ORIGINS", "").split(",")
    if asal.strip()
]


ZON_WAKTU = "Asia/Kuala_Lumpur"
LOKASI = {"nama": "Kuala Lumpur", "lat": 3.1390, "lon": 101.6869}

VERSI = "1.0.0"
NAMA_PRODUK = "TUAH AI"
NAMA_SISTEM = "TUAH Intelligence System"
IDENTITI_BUDAYA = "Pendamping Digital Berjiwa Melayu"
MOTO = "Berakal dalam tindakan, beradab dalam bicara, beramanah dalam khidmat."
SLOGAN = "Warisan bangsa, kecerdasan masa hadapan."

TUAH_AKRONIM = [
    {"huruf": "T", "kata": "Taat", "maksud": "Setia pada amanah dan peraturan yang sah."},
    {"huruf": "U", "kata": "Unggul", "maksud": "Cemerlang dalam mutu kerja dan ilmu."},
    {"huruf": "A", "kata": "Amanah", "maksud": "Jujur, telus dan boleh dipercayai."},
    {"huruf": "H", "kata": "Hikmah", "maksud": "Bijaksana menimbang sebelum bertindak."},
]

PALET = {
    "warrior_black": "#080B09",
    "royal_gold": "#C9A34E",
    "emerald": "#064E3B",
    "technology_green": "#10B981",
    "ivory_white": "#F3E8CE",
    "royal_crimson": "#800020",
}

# Modul navigasi: (id, nama Melayu, label Inggeris, status)
MODUL = [
    ("balai-utama", "Balai Utama", "Command Center", "aktif"),
    ("warkah", "Warkah", "Conversation", "aktif"),
    ("amanah", "Amanah", "Task Management", "aktif"),
    ("waktu", "Waktu", "Calendar", "aktif"),
    ("khazanah", "Khazanah", "Memory Center", "aktif"),
    ("gerak", "Gerak", "Automation Hub", "aktif"),
    ("benteng", "Benteng", "Security", "aktif"),
    ("perbendaharaan", "Perbendaharaan", "Finance", "separa"),
    ("pustaka", "Pustaka", "Academic Assistant", "fasa2"),
    ("musafir", "Musafir", "Travel Assistant", "fasa2"),
    ("bengkel", "Bengkel", "Developer Tools", "fasa2"),
    ("utusan", "Utusan", "Communication", "fasa2"),
    ("wawasan", "Wawasan", "Career Assistant", "fasa2"),
    ("balai-bicara", "Balai Bicara", "Voice Assistant", "aktif"),
    ("siaga", "Siaga", "System Monitor", "aktif"),
    ("istiadat", "Istiadat", "Settings", "aktif"),
    # Ibadah — waktu solat JAKIM, kiblat dan perpustakaan doa.
    ("waktu-solat", "Waktu Solat", "Prayer Times", "aktif"),
    ("kiblat", "Kiblat", "Qibla Compass", "aktif"),
    ("doa-doa", "Doa-Doa", "Supplications Library", "aktif"),
]
