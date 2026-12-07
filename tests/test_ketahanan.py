"""Ujian ketahanan dan had — penutup audit 2026-12-04.

Setiap ujian di sini mengunci satu penemuan P1/P2 supaya ia tidak boleh
berulang secara senyap:

* P1-1 lapisan simpanan selamat berbilang benang (tiada tulisan hilang)
* P1-2 had saiz medan dan muatan (tajuk raksasa tidak memutuskan Warkah)
* P1-3 kegagalan auth diaudit dan dihadkan kadar
* P1-4 token lemah ditolak (entropi, bukan panjang sahaja)
* P2-5 ``had`` dikepung (``?had=-1`` bukan dump penuh)
* P2-9 audit diarkib, bukan dimusnahkan
* P2-7 CSP dihantar dan hash skrip inline sepadan dengan index.html
"""
from __future__ import annotations

import base64
import hashlib
import re
import threading

import pytest

from backend import kadar, policy, store
from backend.config import FRONTEND_DIR


# --------------------------------------------------------------- P1-1 simpanan
def test_simpanan_selamat_berbilang_benang():
    """6 benang × 100 tulisan: tiada ralat, tiada tulisan hilang."""
    store.reset_untuk_ujian()
    ralat: list[str] = []

    def kerja(n: int) -> None:
        for i in range(100):
            try:
                store.simpan_mesej("pengguna" if n % 2 else "tuah", f"m{n}-{i}")
                if i % 25 == 0:
                    store.checkpoint()
                store.senarai_audit(5)
            except Exception as exc:  # noqa: BLE001 - kegagalan direkod untuk penegasan
                ralat.append(f"{type(exc).__name__}: {exc}")
                return

    benang = [threading.Thread(target=kerja, args=(n,)) for n in range(6)]
    for b in benang:
        b.start()
    for b in benang:
        b.join()

    assert ralat == [], f"ralat DB di bawah konkurensi: {ralat}"
    with store._cursor() as cur:  # noqa: SLF001 - ujian menyemak kiraan sebenar
        jumlah = cur.execute("SELECT COUNT(*) FROM warkah").fetchone()[0]
    assert jumlah == 600, f"tulisan hilang: {jumlah}/600 tersimpan"


# ------------------------------------------------------------ P1-2 had input
def test_tajuk_terlalu_panjang_ditolak(klien):
    pendek = klien.post("/api/tindakan", json={"tindakan": "tugasan.cipta", "muatan": {"tajuk": "x" * 200}})
    assert pendek.status_code == 200, pendek.text
    panjang = klien.post("/api/tindakan", json={"tindakan": "tugasan.cipta", "muatan": {"tajuk": "x" * 201}})
    assert panjang.status_code == 400
    assert "melebihi" in panjang.json()["detail"]


def test_muatan_raksasa_ditolak_sebelum_disimpan(klien):
    """200 KB bukan sekadar bloat: ia dimasukkan ke konteks model."""
    raksasa = klien.post(
        "/api/tindakan",
        json={"tindakan": "tugasan.cipta", "muatan": {"tajuk": "x" * 200_000}},
    )
    assert raksasa.status_code in (400, 413), raksasa.text
    # Tiada apa-apa yang tersimpan.
    assert klien.get("/api/tugasan").json() == []


def test_badan_permintaan_terlalu_besar_ditolak(klien):
    besar = klien.post(
        "/api/warkah",
        content=b"x" * 300_000,
        headers={"Content-Type": "application/json"},
    )
    assert besar.status_code == 413
    assert "melebihi" in besar.json()["detail"]


def test_tetapan_tidak_dikenal_ditolak():
    with pytest.raises(ValueError) as salah:
        policy.laksanakan("tetapan.kemas", {"tetapan": {"kunci_palsu": "x"}})
    assert "tidak dikenali" in str(salah.value)

    with pytest.raises(ValueError):
        policy.laksanakan("tetapan.kemas", {"tetapan": {"waktu_taklimat": "25:99"}})

    hasil = policy.laksanakan("tetapan.kemas", {"tetapan": {"panggilan": "Tuan", "kadar_suara": "1.1"}})
    assert hasil["panggilan"] == "Tuan"
    assert hasil["kadar_suara"] == "1.1"


# --------------------------------------------------------------- P1-3 auth
def test_kegagalan_auth_diaudit_dan_dihadkan(klien_tanpa_token):
    kod = []
    for _ in range(14):
        kod.append(klien_tanpa_token.get("/api/tugasan").status_code)
    assert kod[:10] == [401] * 10, kod
    assert 429 in kod[10:], kod

    with store._cursor() as cur:  # noqa: SLF001
        diaudit = cur.execute("SELECT COUNT(*) FROM audit WHERE tindakan='auth.gagal'").fetchone()[0]
    assert diaudit >= 10, f"kegagalan auth tidak direkod: {diaudit}"


def test_had_kadar_warkah(klien):
    kod = [klien.post("/api/warkah", json={"mesej": "salam"}).status_code for _ in range(13)]
    assert kod[:12] == [200] * 12, kod
    assert kod[12] == 429, kod
    assert kadar.WARKAH.baki("testclient") < 1


# --------------------------------------------------------------- P2-5 had had
def test_had_audit_dikepung(klien):
    for i in range(600):
        store.catat(f"ujian.{i}", "")
    # Nilai tidak sah dikepung ke nilai sah terkecil — bukan LIMIT -1 (= semua).
    assert len(klien.get("/api/audit?had=-1").json()) == 1
    assert len(klien.get("/api/audit?had=100000").json()) == 500
    assert len(klien.get("/api/audit?had=3").json()) == 3


# ------------------------------------------------------------ P2-9 arkib audit
def test_audit_kosongkan_mengarkib_bukan_memusnahkan():
    store.reset_untuk_ujian()
    for i in range(5):
        store.catat(f"sebelum.{i}", "")
    hasil = policy.laksanakan("audit.kosongkan", {})
    assert hasil["dipindah"] == 5
    assert store.senarai_audit(10) == []
    with store._cursor() as cur:  # noqa: SLF001
        diarkib = cur.execute("SELECT COUNT(*) FROM audit_arkib").fetchone()[0]
    assert diarkib == 5


# --------------------------------------------------------- P2-7 CSP & header
def _hash_skrip_inline() -> str:
    teks = (FRONTEND_DIR / "index.html").read_text(encoding="utf-8")
    skrip = re.findall(r"<script>(.*?)</script>", teks, re.S)
    assert len(skrip) == 1, "jangkaan satu skrip inline (pendaftaran service worker)"
    return "sha256-" + base64.b64encode(hashlib.sha256(skrip[0].encode("utf-8")).digest()).decode()


def test_csp_dihantar_dan_hash_sepadan(klien):
    from backend.main import _CSP  # noqa: PLC0415 - ujian menyemak pemalar sebenar

    respons = klien.get("/api/identiti")
    csp = respons.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "'unsafe-inline'" not in csp.split("style-src")[0], "script-src tidak boleh membenarkan inline"
    assert _hash_skrip_inline() in csp, "hash skrip inline dalam index.html telah berubah — kemas kini _CSP"
    assert respons.headers.get("x-content-type-options") == "nosniff"
    assert respons.headers.get("x-frame-options") == "DENY"


# --------------------------------------------------------------- penyelenggaraan
def test_checkpoint_menolak_mod_tidak_sah():
    with pytest.raises(ValueError):
        store.checkpoint("PASSIVE; DROP TABLE audit")


def test_pangkas_warkah_mengekalkan_had():
    store.reset_untuk_ujian()
    for i in range(150):
        store.simpan_mesej("pengguna", f"m{i}")
    assert store.pangkas_warkah(100) == 50
    with store._cursor() as cur:  # noqa: SLF001
        jumlah = cur.execute("SELECT COUNT(*) FROM warkah").fetchone()[0]
    assert jumlah == 100
