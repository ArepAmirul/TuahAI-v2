"""Polisi tindakan dan pelaksana sebenar.

Setiap tindakan yang mengubah keadaan sistem mesti melalui sini. Tindakan
berisiko tidak dilaksanakan secara langsung: ia menjadi permintaan perkenan
yang perlu diluluskan oleh pengguna.

Setiap medan teks mempunyai had panjang di sini (bukan di laluan API) supaya
semua panggilan — web, Telegram, ujian — tertakluk kepada peraturan yang sama.
Had ini penting kerana sebahagian medan (tajuk tugasan, nota) dibaca semula
dan dimasukkan ke dalam konteks model pada setiap panggilan Warkah: satu nilai
200 KB akan memutuskan Warkah secara kekal (audit 2026-12-04, P1-2).
"""
from __future__ import annotations

import json
import re

from . import gerak, store

# ------------------------------------------------ tahap risiko setiap tindakan
POLISI: dict[str, str] = {
    "tugasan.cipta": "auto",
    "tugasan.kemas": "auto",
    "tugasan.selesai": "auto",
    "tugasan.hapus": "perlu_perkenan",
    "nota.cipta": "auto",
    "nota.hapus": "perlu_perkenan",
    "acara.cipta": "auto",
    "acara.hapus": "perlu_perkenan",
    "tetapan.kemas": "perlu_perkenan",
    "audit.kosongkan": "perlu_perkenan",
    "gerak.arahan": "perlu_perkenan",
}

SEBAB = {
    "tugasan.hapus": "Penghapusan tugasan tidak boleh dibatalkan.",
    "nota.hapus": "Penghapusan nota Khazanah tidak boleh dibatalkan.",
    "acara.hapus": "Penghapusan acara Waktu tidak boleh dibatalkan.",
    "tetapan.kemas": "Perubahan tetapan mengubah tingkah laku TUAH untuk semua permukaan.",
    "gerak.arahan": "Arahan GERAK boleh mengubah rekod luar atau menghantar mesej kepada pihak ketiga.",
    "audit.kosongkan": "Rekod audit Benteng akan dipindahkan ke arkib (bukan dimusnahkan).",
}

# ------------------------------------------------------------- had medan teks
HAD: dict[str, int] = {
    "tajuk": 200,
    "nota": 4000,
    "isi": 20000,
    "tag": 40,
    "keutamaan": 20,
    "status": 20,
    "tarikh_akhir": 40,
    "mula": 40,
    "tamat": 40,
    "lokasi": 120,
    "command": 60,
}

#: Saiz maksimum satu muatan tindakan selepas dijelaskan (bukan hanya teks).
HAD_MUATAN_BAIT = 64 * 1024

#: Kunci tetapan yang boleh diubah melalui API. Kunci lain ditolak.
TETAPAN_DIBENAR: dict[str, tuple[int, re.Pattern[str] | None]] = {
    "panggilan": (30, None),
    "bahasa": (10, re.compile(r"^(ms|en)$")),
    "peribahasa_harian": (5, re.compile(r"^(true|false)$")),
    "cuaca_aktif": (5, re.compile(r"^(true|false)$")),
    "mikrofon_berterusan": (5, re.compile(r"^(true|false)$")),
    "waktu_taklimat": (5, re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")),
    "kadar_suara": (4, re.compile(r"^(0\.[5-9]|1(\.[0-5])?|2(\.[0-2])?)$")),
    "frasa_jaga": (40, None),
    "zon_waktu": (40, re.compile(r"^[A-Za-z_/+-]{3,40}$")),
}


def polisi_untuk(tindakan: str) -> str:
    return POLISI.get(tindakan, "ditolak")


# ------------------------------------------------------------- pengesahan
def _teks(muatan: dict, kunci: str, wajib: bool = False) -> str:
    """Baca medan teks dengan had panjang. Baling ValueError jika tidak sah."""
    mentah = muatan.get(kunci, "")
    if mentah is None:
        mentah = ""
    nilai = str(mentah).strip()
    had = HAD.get(kunci, 500)
    if len(nilai) > had:
        raise ValueError(f"Medan '{kunci}' melebihi {had} aksara ({len(nilai)} diterima).")
    if wajib and not nilai:
        raise ValueError(f"Medan wajib tidak lengkap: {kunci}")
    return nilai


def _nombor(muatan: dict, kunci: str) -> int:
    """Baca id integer positif. Baling ValueError jika bukan integer."""
    mentah = muatan.get(kunci)
    try:
        nilai = int(str(mentah).strip())
    except (TypeError, ValueError):
        raise ValueError(f"Medan '{kunci}' mesti nombor bulat.") from None
    if nilai <= 0:
        raise ValueError(f"Medan '{kunci}' mesti nombor bulat positif.")
    return nilai


def _sahkan_muatan(muatan: dict) -> None:
    """Tolak muatan yang terlalu besar sebelum ia disimpan ke DB/audit/perkenan."""
    saiz = len(json.dumps(muatan, ensure_ascii=False).encode("utf-8"))
    if saiz > HAD_MUATAN_BAIT:
        raise ValueError(
            f"Muatan tindakan terlalu besar ({saiz} bait, maksimum {HAD_MUATAN_BAIT})."
        )


def _sahkan_tetapan(kemas: dict) -> dict[str, str]:
    """Terima hanya kunci tetapan yang dikenali, dengan had dan corak."""
    tidak_dikenal = sorted(k for k in kemas if k not in TETAPAN_DIBENAR)
    if tidak_dikenal:
        raise ValueError(
            "Tetapan tidak dikenali: " + ", ".join(tidak_dikenal)
            + ". Dibenarkan: " + ", ".join(sorted(TETAPAN_DIBENAR))
        )
    bersih: dict[str, str] = {}
    for kunci, nilai in kemas.items():
        had, corak = TETAPAN_DIBENAR[kunci]
        if isinstance(nilai, bool):
            teks = "true" if nilai else "false"
        else:
            teks = str(nilai if nilai is not None else "").strip()
        if len(teks) > had:
            raise ValueError(f"Tetapan '{kunci}' melebihi {had} aksara.")
        if corak is not None and not corak.match(teks):
            raise ValueError(f"Nilai tetapan '{kunci}' tidak sah: {teks!r}.")
        bersih[kunci] = teks
    if not bersih:
        raise ValueError("Tiada tetapan untuk dikemas kini.")
    return bersih


# ------------------------------------------------------------- pelaksanaan
def laksanakan(tindakan: str, muatan: dict) -> dict:
    """Jalankan tindakan yang telah diluluskan. Melempar ValueError jika input tidak sah."""
    if polisi_untuk(tindakan) == "ditolak":
        raise PermissionError(f"Tindakan tidak dikenali atau tidak dibenarkan: {tindakan}")
    if not isinstance(muatan, dict):
        raise ValueError("Muatan tindakan mesti objek JSON.")
    _sahkan_muatan(muatan)

    match tindakan:
        case "tugasan.cipta":
            return store.cipta_tugasan(
                _teks(muatan, "tajuk", wajib=True),
                _teks(muatan, "nota"),
                _teks(muatan, "keutamaan") or "sederhana",
                _teks(muatan, "tarikh_akhir") or None,
            )
        case "tugasan.kemas":
            tid = _nombor(muatan, "id")
            hasil = store.kemas_kini_tugasan(
                tid,
                tajuk=_teks(muatan, "tajuk") or None,
                nota=_teks(muatan, "nota") or None,
                keutamaan=_teks(muatan, "keutamaan") or None,
                tarikh_akhir=_teks(muatan, "tarikh_akhir") or None,
                status=_teks(muatan, "status") or None,
            )
            if not hasil:
                raise ValueError("Tugasan tidak dijumpai.")
            return hasil
        case "tugasan.selesai":
            tid = _nombor(muatan, "id")
            hasil = store.kemas_kini_tugasan(tid, status="selesai")
            if not hasil:
                raise ValueError("Tugasan tidak dijumpai.")
            return hasil
        case "tugasan.hapus":
            tid = _nombor(muatan, "id")
            if not store.hapus_tugasan(tid):
                raise ValueError("Tugasan tidak dijumpai.")
            return {"dipadam": tid}
        case "nota.cipta":
            return store.cipta_nota(
                _teks(muatan, "tajuk", wajib=True), _teks(muatan, "isi"), _teks(muatan, "tag")
            )
        case "nota.hapus":
            nid = _nombor(muatan, "id")
            if not store.hapus_nota(nid):
                raise ValueError("Nota tidak dijumpai.")
            return {"dipadam": nid}
        case "acara.cipta":
            return store.cipta_acara(
                _teks(muatan, "tajuk", wajib=True),
                _teks(muatan, "mula", wajib=True),
                _teks(muatan, "tamat") or None,
                _teks(muatan, "lokasi"),
                _teks(muatan, "nota"),
            )
        case "tetapan.kemas":
            kemas = muatan.get("tetapan") or {}
            if not isinstance(kemas, dict):
                raise ValueError("Medan 'tetapan' mesti objek JSON.")
            return store.simpan_tetapan(_sahkan_tetapan(kemas))
        case "gerak.arahan":
            params = muatan.get("params") or {}
            if not isinstance(params, dict):
                raise ValueError("Medan 'params' mesti objek JSON.")
            return gerak.hantar(_teks(muatan, "command", wajib=True), params)
        case "audit.kosongkan":
            return {"audit": "diarkibkan", "dipindah": store.arkib_audit()}
        case _:  # pragma: no cover - dilindungi oleh polisi_untuk
            raise PermissionError(tindakan)


def butiran_tindakan(tindakan: str, muatan: dict) -> str:
    return f"{tindakan} {json.dumps(muatan, ensure_ascii=False)[:300]}"
