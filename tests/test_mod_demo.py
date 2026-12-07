"""Mod demo (``TUAH_AUTH=mati``) — gerbang token dimatikan, penjaga loopback hidup.

Mod demo wujud kerana Tuan mahu TUAH berfungsi tanpa token semasa fasa
pembangunan. Ia BUKAN pengesahan. Oleh itu ujian di sini bukan sahaja
membuktikan "tiada token = 200", tetapi juga bahawa:

* klien dari luar mesin ini DITOLAK (403) — penjaga yang menghalang
  ``start_tuah_lan.bat`` daripada membuka API kepada rangkaian Tailscale;
* WebSocket juga ditolak untuk klien jauh (4403), bukan hanya HTTP;
* Vercel tidak boleh berjalan dalam mod demo (pelayan enggan bermula);
* gerbang lalai kekal ``hidup`` — mod demo tidak boleh terpasang secara tidak
  sengaja.
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend import auth, store
from backend.main import app

AKAR = Path(__file__).resolve().parent.parent

#: Hos klien palsu untuk "jauh dari mesin ini" (contoh: alamat Tailscale/LAN).
JAUH = ("100.101.102.103", 51234)


@pytest.fixture()
def mod_demo(monkeypatch):
    """Hidupkan mod demo untuk satu ujian sahaja."""
    monkeypatch.setenv("TUAH_AUTH", "mati")
    yield


@pytest.fixture()
def klien_demo(mod_demo):
    """TestClient tanpa header Authorization, dengan mod demo aktif."""
    store.reset_untuk_ujian()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def klien_demo_jauh(mod_demo):
    """TestClient mod demo yang berpura-pura datang dari hos jauh."""
    store.reset_untuk_ujian()
    with TestClient(app, client=JAUH) as c:
        yield c


def _kod_tutup(klien, alamat: str) -> int:
    """Buka WS, tunggu penutupan pelayan, pulangkan kod tutup sebenar."""
    with klien.websocket_connect(alamat) as ws:
        try:
            ws.receive_json()
        except WebSocketDisconnect as exc:
            return exc.code
    raise AssertionError("pelayan tidak menutup sambungan dalam ujian")


# ------------------------------------------------------------------ mod lalai
def test_mod_lalai_hidup(monkeypatch):
    monkeypatch.delenv("TUAH_AUTH", raising=False)
    assert auth.mod() == "hidup"
    assert auth.terbuka() is False


def test_nilai_mod_dikenali(monkeypatch):
    for nilai in ("mati", "MATI", "off", "0", "false", "tidak", "no", " off "):
        monkeypatch.setenv("TUAH_AUTH", nilai)
        assert auth.terbuka() is True, nilai
    for nilai in ("hidup", "on", "1", "true", "", "apa-apa"):
        monkeypatch.setenv("TUAH_AUTH", nilai)
        assert auth.terbuka() is False, nilai


def test_hos_loopback():
    assert auth.hos_loopback("127.0.0.1") is True
    assert auth.hos_loopback("127.0.0.53") is True
    assert auth.hos_loopback("::1") is True
    assert auth.hos_loopback("::ffff:127.0.0.1") is True
    assert auth.hos_loopback("localhost") is True
    # Sentinela TestClient: bukan alamat sebenar, hanya untuk suite ujian.
    assert auth.hos_loopback("testclient") is True
    assert auth.hos_loopback("100.101.102.103") is False
    assert auth.hos_loopback("192.168.1.10") is False
    assert auth.hos_loopback("10.0.0.1") is False
    assert auth.hos_loopback("127.0.0") is False
    assert auth.hos_loopback("127.0.0.999") is False
    assert auth.hos_loopback("127.0.0.1.evil.example") is False
    assert auth.hos_loopback("") is False
    assert auth.hos_loopback(None) is False


# ------------------------------------------------------------- gerbang awam
def test_gerbang_awam_tanpa_token(klien_tanpa_token):
    """Laluan probe mesti boleh dicapai SEBELUM klien mempunyai token."""
    respons = klien_tanpa_token.get("/api/gerbang")
    assert respons.status_code == 200
    data = respons.json()
    assert data["auth"] == "hidup"
    assert data["versi"]
    # Tiada rahsia dalam jawapan.
    assert "token" not in respons.text.lower()


def test_gerbang_melaporkan_mod_mati(klien_demo):
    assert klien_demo.get("/api/gerbang").json()["auth"] == "mati"


def test_laluan_lain_masih_401_walau_gerbang_awam(klien_tanpa_token):
    """Mengecualikan /api/gerbang tidak boleh membuka laluan lain."""
    assert klien_tanpa_token.get("/api/identiti").status_code == 401
    assert klien_tanpa_token.get("/api/tugasan").status_code == 401
    assert klien_tanpa_token.get("/openapi.json").status_code == 401


# ------------------------------------------------------------------ mod demo
def test_mod_demo_tanpa_token_dibenarkan(klien_demo):
    respons = klien_demo.get("/api/identiti")
    assert respons.status_code == 200
    assert respons.json()["versi"]


def test_mod_demo_laluan_tulis_dibenarkan(klien_demo):
    """Mod demo bukan sekadar baca: Warkah dan tindakan juga mesti berfungsi."""
    respons = klien_demo.get("/api/tugasan")
    assert respons.status_code == 200
    assert isinstance(respons.json(), list)


def test_mod_demo_menolak_klien_jauh(klien_demo_jauh):
    respons = klien_demo_jauh.get("/api/identiti")
    assert respons.status_code == 403
    assert respons.json()["jenis"] == "mod_demo_jauh"


def test_mod_demo_klien_jauh_masih_boleh_baca_gerbang(klien_demo_jauh):
    """Klien jauh boleh tahu mod, tetapi tidak boleh masuk."""
    assert klien_demo_jauh.get("/api/gerbang").status_code == 200
    assert klien_demo_jauh.get("/api/kesihatan").status_code == 403


def test_mod_hidup_masih_401(klien_tanpa_token, monkeypatch):
    """Mod demo tidak boleh terpasang secara tidak sengaja."""
    monkeypatch.setenv("TUAH_AUTH", "hidup")
    assert klien_tanpa_token.get("/api/identiti").status_code == 401


# --------------------------------------------------------------- WebSocket
def test_mod_demo_ws_tanpa_tiket(klien_demo):
    with klien_demo.websocket_connect("/ws/keadaan") as ws:
        mesej = ws.receive_json()
    assert mesej["jenis"] == "keadaan"


def test_mod_demo_ws_klien_jauh_ditolak(klien_demo_jauh):
    assert _kod_tutup(klien_demo_jauh, "/ws/keadaan") == 4403


def test_mod_hidup_ws_tanpa_tiket_masih_4401(klien, monkeypatch):
    monkeypatch.setenv("TUAH_AUTH", "hidup")
    assert _kod_tutup(klien, "/ws/keadaan") == 4401


# ------------------------------------------------------------------ Vercel
def test_mod_demo_ditolak_pada_vercel(monkeypatch):
    """Mod demo pada Vercel = API terbuka kepada internet: enggan bermula."""
    monkeypatch.setenv("TUAH_AUTH", "mati")
    monkeypatch.setenv("VERCEL", "1")
    with pytest.raises(RuntimeError, match="Vercel"):
        with TestClient(app):
            pass


# ------------------------------------------------------------------ CLI --mod
def test_cli_mod_mencetak_mati(monkeypatch, capsys):
    monkeypatch.setenv("TUAH_AUTH", "mati")
    assert auth._cli(["--mod"]) == 0
    assert capsys.readouterr().out.strip() == "mati"


def test_cli_mod_lalai_hidup(monkeypatch, capsys):
    monkeypatch.delenv("TUAH_AUTH", raising=False)
    assert auth._cli(["--mod"]) == 0
    assert capsys.readouterr().out.strip() == "hidup"


def test_cli_mod_berfungsi_walau_token_rosak(monkeypatch, capsys):
    """Inti perubahan ini: pelancar mesti tahu mod walaupun token tidak sah.

    Tanpa ini, ``start_tuah.bat`` akan enggan bermula dalam mod demo apabila
    fail token rosak — sedangkan mod demo tidak memerlukan token langsung.
    """
    monkeypatch.setenv("TUAH_AUTH", "mati")

    def meletup() -> str:
        raise RuntimeError("token rosak")

    monkeypatch.setattr(auth, "token_semasa", meletup)
    assert auth._cli(["--mod"]) == 0
    assert capsys.readouterr().out.strip() == "mati"


def test_cli_semak_masih_gagal_bila_token_rosak(monkeypatch, capsys):
    """Mod demo tidak boleh melonggarkan laluan token yang lain."""
    monkeypatch.delenv("TUAH_AUTH", raising=False)

    def meletup() -> str:
        raise RuntimeError("token rosak")

    monkeypatch.setattr(auth, "token_semasa", meletup)
    assert auth._cli(["--semak"]) == 1
    assert "token rosak" in capsys.readouterr().err


# ------------------------------------------------------- pelancar & pelayan
def test_pelancar_meminta_mod_daripada_auth():
    """Satu sumber kebenaran: .bat tidak mentafsir .env sendiri.

    Juga memastikan semakan token berada DALAM cabang gerbang hidup — jika ia
    kembali tanpa syarat, pelancar akan gagal dalam mod demo.
    """
    teks = (AKAR / "start_tuah.bat").read_text(encoding="utf-8", errors="replace")
    assert "backend.auth --mod" in teks
    assert "AUTH_MOD" in teks
    assert teks.index("backend.auth --mod") < teks.index("backend.auth --semak")


def test_pelancar_lan_memaksa_gerbang_hidup():
    """Pelancar LAN mesti menetapkan mod sebelum uvicorn bermula."""
    teks = (AKAR / "start_tuah_lan.bat").read_text(encoding="utf-8", errors="replace")
    assert 'set "TUAH_AUTH=hidup"' in teks
    assert teks.index('set "TUAH_AUTH=hidup"') < teks.index("uvicorn backend.main:app")
