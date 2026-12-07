"""Lapisan penyimpanan SQLite untuk TUAH AI.

Satu sambungan global dikongsi oleh gelung async DAN benang pekerja
(``asyncio.to_thread`` untuk Warkah), jadi setiap akses disirikan dengan
``threading.RLock``. Tanpa kunci itu, dua benang berkongsi keadaan transaksi
yang sama: commit saling berselang, ``database table is locked`` muncul, dan
tulisan hilang secara senyap (audit 2026-12-04, P1-1).

Skema dicipta secara idempotent ketika modul dimuatkan.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterable

from .config import DB_PATH, DATA_DIR

DATA_DIR.mkdir(parents=True, exist_ok=True)

_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row
_conn.execute("PRAGMA journal_mode=WAL")
_conn.execute("PRAGMA foreign_keys=ON")
#: Tunggu (bukan gagal serta-merta) jika proses lain memegang kunci tulis.
_conn.execute("PRAGMA busy_timeout=5000")

#: Semua akses kepada sambungan dikongsi mesti melalui kunci ini.
_kunci_db = threading.RLock()

SKEMA = """
CREATE TABLE IF NOT EXISTS tugasan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tajuk TEXT NOT NULL,
    nota TEXT NOT NULL DEFAULT '',
    keutamaan TEXT NOT NULL DEFAULT 'sederhana',
    tarikh_akhir TEXT,
    status TEXT NOT NULL DEFAULT 'terbuka',
    dicipta REAL NOT NULL,
    dikemas_kini REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS khazanah (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tajuk TEXT NOT NULL,
    isi TEXT NOT NULL DEFAULT '',
    tag TEXT NOT NULL DEFAULT '',
    dicipta REAL NOT NULL,
    dikemas_kini REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS waktu (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tajuk TEXT NOT NULL,
    mula TEXT NOT NULL,
    tamat TEXT,
    lokasi TEXT NOT NULL DEFAULT '',
    nota TEXT NOT NULL DEFAULT '',
    dicipta REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS warkah (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    peranan TEXT NOT NULL,
    isi TEXT NOT NULL,
    dicipta REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS perkenan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tindakan TEXT NOT NULL,
    muatan TEXT NOT NULL DEFAULT '{}',
    sebab TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'menunggu',
    diminta REAL NOT NULL,
    diputus REAL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    masa REAL NOT NULL,
    tindakan TEXT NOT NULL,
    butiran TEXT NOT NULL DEFAULT '',
    hasil TEXT NOT NULL DEFAULT 'ok'
);
-- Audit tidak dipadam: "kosongkan" memindahkan baris ke sini supaya bukti kekal.
CREATE TABLE IF NOT EXISTS audit_arkib (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    asal_id INTEGER,
    masa REAL NOT NULL,
    tindakan TEXT NOT NULL,
    butiran TEXT NOT NULL DEFAULT '',
    hasil TEXT NOT NULL DEFAULT 'ok',
    diarkib REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS tetapan (
    kunci TEXT PRIMARY KEY,
    nilai TEXT NOT NULL
);
"""

_conn.executescript(SKEMA)
_conn.commit()

TETAPAN_LALAI: dict[str, Any] = {
    "panggilan": "Tuan",
    "bahasa": "ms",
    "peribahasa_harian": "true",
    "waktu_taklimat": "08:00",
    "zon_waktu": "Asia/Kuala_Lumpur",
    "kadar_suara": "1.0",
    "frasa_jaga": "Hey TUAH",
    "mikrofon_berterusan": "false",
}

import json


@contextmanager
def _cursor():
    """Kursor dengan transaksi berkomit, disirikan merentas benang.

    RLock (bukan Lock): ``policy.audit.kosongkan`` memanggil ``_cursor`` dari
    dalam operasi yang mungkin sudah memegang kunci, dan ``checkpoint`` boleh
    dipanggil semasa operasi lain.
    """
    with _kunci_db:
        cur = _conn.cursor()
        try:
            yield cur
            _conn.commit()
        except Exception:
            _conn.rollback()
            raise
        finally:
            cur.close()


def now() -> float:
    return time.time()


_MOD_CHECKPOINT = frozenset({"PASSIVE", "FULL", "RESTART", "TRUNCATE"})


def checkpoint(mod: str = "PASSIVE") -> tuple:
    """Tulis isi WAL ke dalam fail .db.

    Tanpa ini, data yang baru ditulis hanya berada dalam `tuah.db-wal`, dan alat
    luar (DB Browser, sambungan SQLite VS Code, salinan fail .db sahaja) nampak
    jadual kosong walaupun aplikasi memaparkan rekod.

    JANGAN panggil ini pada setiap permintaan: ia melakukan fsync dan memegang
    kunci DB, jadi ia melebarkan tetingkap pertindihan untuk benang lain.
    Panggil pada penutupan pelayan atau dari tugas berkala.
    """
    if mod not in _MOD_CHECKPOINT:
        raise ValueError(f"Mod checkpoint tidak sah: {mod}")
    with _cursor() as cur:
        return tuple(cur.execute(f"PRAGMA wal_checkpoint({mod})").fetchone() or ())


# ---------------------------------------------------------------- tugasan
def senarai_tugasan(status: str | None = None) -> list[dict]:
    with _cursor() as cur:
        if status:
            cur.execute(
                "SELECT * FROM tugasan WHERE status=? ORDER BY (tarikh_akhir IS NULL), tarikh_akhir, id",
                (status,),
            )
        else:
            cur.execute(
                "SELECT * FROM tugasan ORDER BY (status='selesai'), (tarikh_akhir IS NULL), tarikh_akhir, id"
            )
        return [dict(r) for r in cur.fetchall()]


def cipta_tugasan(tajuk: str, nota: str = "", keutamaan: str = "sederhana", tarikh_akhir: str | None = None) -> dict:
    t = now()
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO tugasan (tajuk, nota, keutamaan, tarikh_akhir, status, dicipta, dikemas_kini)"
            " VALUES (?,?,?,?,'terbuka',?,?)",
            (tajuk, nota, keutamaan, tarikh_akhir, t, t),
        )
        new_id = cur.lastrowid
    return ambil_tugasan(new_id)  # type: ignore[arg-type]


def ambil_tugasan(tid: int) -> dict | None:
    with _cursor() as cur:
        cur.execute("SELECT * FROM tugasan WHERE id=?", (tid,))
        row = cur.fetchone()
    return dict(row) if row else None


def kemas_kini_tugasan(tid: int, **medan: Any) -> dict | None:
    dibenar = {"tajuk", "nota", "keutamaan", "tarikh_akhir", "status"}
    kemas = {k: v for k, v in medan.items() if k in dibenar and v is not None}
    if not kemas:
        return ambil_tugasan(tid)
    kemas["dikemas_kini"] = now()
    sql = "UPDATE tugasan SET " + ", ".join(f"{k}=?" for k in kemas) + " WHERE id=?"
    with _cursor() as cur:
        cur.execute(sql, (*kemas.values(), tid))
    return ambil_tugasan(tid)


def hapus_tugasan(tid: int) -> bool:
    with _cursor() as cur:
        cur.execute("DELETE FROM tugasan WHERE id=?", (tid,))
        return cur.rowcount > 0


# --------------------------------------------------------------- khazanah
def senarai_nota() -> list[dict]:
    with _cursor() as cur:
        cur.execute("SELECT * FROM khazanah ORDER BY dikemas_kini DESC")
        return [dict(r) for r in cur.fetchall()]


def cipta_nota(tajuk: str, isi: str = "", tag: str = "") -> dict:
    t = now()
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO khazanah (tajuk, isi, tag, dicipta, dikemas_kini) VALUES (?,?,?,?,?)",
            (tajuk, isi, tag, t, t),
        )
        nid = cur.lastrowid
        cur.execute("SELECT * FROM khazanah WHERE id=?", (nid,))
        return dict(cur.fetchone())


def hapus_nota(nid: int) -> bool:
    with _cursor() as cur:
        cur.execute("DELETE FROM khazanah WHERE id=?", (nid,))
        return cur.rowcount > 0


# ------------------------------------------------------------------ waktu
def senarai_acara(mula_dari: str | None = None, mula_sehingga: str | None = None) -> list[dict]:
    with _cursor() as cur:
        if mula_dari and mula_sehingga:
            cur.execute(
                "SELECT * FROM waktu WHERE mula >= ? AND mula < ? ORDER BY mula", (mula_dari, mula_sehingga)
            )
        else:
            cur.execute("SELECT * FROM waktu ORDER BY mula")
        return [dict(r) for r in cur.fetchall()]


def cipta_acara(tajuk: str, mula: str, tamat: str | None, lokasi: str = "", nota: str = "") -> dict:
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO waktu (tajuk, mula, tamat, lokasi, nota, dicipta) VALUES (?,?,?,?,?,?)",
            (tajuk, mula, tamat, lokasi, nota, now()),
        )
        aid = cur.lastrowid
        cur.execute("SELECT * FROM waktu WHERE id=?", (aid,))
        return dict(cur.fetchone())


# --------------------------------------------------------------- perkenan
def cipta_perkenan(tindakan: str, muatan: dict, sebab: str = "") -> dict:
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO perkenan (tindakan, muatan, sebab, status, diminta) VALUES (?,?,?,'menunggu',?)",
            (tindakan, json.dumps(muatan, ensure_ascii=False), sebab, now()),
        )
        pid = cur.lastrowid
    return ambil_perkenan(pid)  # type: ignore[arg-type]


def ambil_perkenan(pid: int) -> dict | None:
    with _cursor() as cur:
        cur.execute("SELECT * FROM perkenan WHERE id=?", (pid,))
        row = cur.fetchone()
    if not row:
        return None
    d = dict(row)
    d["muatan"] = json.loads(d["muatan"] or "{}")
    return d


def senarai_perkenan(status: str | None = None) -> list[dict]:
    with _cursor() as cur:
        if status:
            cur.execute("SELECT * FROM perkenan WHERE status=? ORDER BY diminta DESC", (status,))
        else:
            cur.execute("SELECT * FROM perkenan ORDER BY diminta DESC LIMIT 100")
        rows = [dict(r) for r in cur.fetchall()]
    for d in rows:
        d["muatan"] = json.loads(d["muatan"] or "{}")
    return rows


def putus_perkenan(pid: int, status: str) -> dict | None:
    with _cursor() as cur:
        cur.execute("UPDATE perkenan SET status=?, diputus=? WHERE id=? AND status='menunggu'", (status, now(), pid))
    return ambil_perkenan(pid)


# ------------------------------------------------------------------ audit
def catat(tindakan: str, butiran: str = "", hasil: str = "ok") -> None:
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO audit (masa, tindakan, butiran, hasil) VALUES (?,?,?,?)",
            (now(), tindakan, butiran, hasil),
        )


def senarai_audit(had: int = 200) -> list[dict]:
    """Rekod audit terkini.

    ``had`` dikepung di sini juga (bukan hanya di laluan API): ``LIMIT -1``
    dalam SQLite bermaksud *tiada had*, jadi nilai negatif akan memulangkan
    seluruh jadual.
    """
    had = max(0, min(int(had), 500))
    with _cursor() as cur:
        cur.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (had,))
        return [dict(r) for r in cur.fetchall()]


def arkib_audit() -> int:
    """Pindahkan semua rekod audit ke ``audit_arkib`` dan kosongkan jadual aktif.

    Bukti tidak dimusnahkan: penghapusan kekal menyimpan salinan yang boleh
    diaudit, dan operasi itu sendiri dicatat oleh pemanggil.
    """
    with _cursor() as cur:
        cur.execute(
            "INSERT INTO audit_arkib (asal_id, masa, tindakan, butiran, hasil, diarkib)"
            " SELECT id, masa, tindakan, butiran, hasil, ? FROM audit ORDER BY id",
            (now(),),
        )
        cur.execute("DELETE FROM audit")
        return cur.rowcount


# ---------------------------------------------------------------- tetapan
def semua_tetapan() -> dict[str, str]:
    with _cursor() as cur:
        cur.execute("SELECT kunci, nilai FROM tetapan")
        simpan = {r["kunci"]: r["nilai"] for r in cur.fetchall()}
    return {**TETAPAN_LALAI, **simpan}


def simpan_tetapan(kemas: dict[str, Any]) -> dict[str, str]:
    with _cursor() as cur:
        for k, v in kemas.items():
            cur.execute(
                "INSERT INTO tetapan (kunci, nilai) VALUES (?,?) ON CONFLICT(kunci) DO UPDATE SET nilai=excluded.nilai",
                (k, "true" if v is True else "false" if v is False else str(v)),
            )
    return semua_tetapan()


def kira_statistik() -> dict:
    with _cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM tugasan WHERE status!='selesai'")
        terbuka = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM tugasan WHERE status='selesai'")
        selesai = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM perkenan WHERE status='menunggu'")
        menunggu = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM khazanah")
        nota = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM audit")
        audit = cur.fetchone()[0]
    return {
        "tugasan_terbuka": terbuka,
        "tugasan_selesai": selesai,
        "perkenan_menunggu": menunggu,
        "nota": nota,
        "rekod_audit": audit,
    }


# ----------------------------------------------------------------- warkah
def simpan_mesej(peranan: str, isi: str) -> dict:
    with _cursor() as cur:
        cur.execute("INSERT INTO warkah (peranan, isi, dicipta) VALUES (?,?,?)", (peranan, isi, now()))
        mid = cur.lastrowid
        cur.execute("SELECT * FROM warkah WHERE id=?", (mid,))
        return dict(cur.fetchone())


def sejarah_warkah(had: int = 20) -> list[dict]:
    had = max(0, min(int(had), 200))
    with _cursor() as cur:
        cur.execute("SELECT * FROM warkah ORDER BY id DESC LIMIT ?", (had,))
        rows = [dict(r) for r in cur.fetchall()]
    return list(reversed(rows))


def pangkas_warkah(simpan: int = 5000) -> int:
    """Kekalkan hanya ``simpan`` mesej terkini. Pulangkan bilangan dipadam."""
    simpan = max(100, int(simpan))
    with _cursor() as cur:
        cur.execute(
            "DELETE FROM warkah WHERE id <= (SELECT MAX(id) - ? FROM warkah)",
            (simpan,),
        )
        return cur.rowcount


def kosongkan_warkah() -> int:
    with _cursor() as cur:
        cur.execute("DELETE FROM warkah")
        return cur.rowcount


def reset_untuk_ujian(path: Iterable[Any] | None = None) -> None:  # pragma: no cover - utiliti ujian
    with _cursor() as cur:
        for jadual in ("tugasan", "khazanah", "waktu", "perkenan", "audit", "tetapan", "warkah"):
            cur.execute(f"DELETE FROM {jadual}")
