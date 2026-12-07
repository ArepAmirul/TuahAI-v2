"""Ujian pengesahan TUAH — token, header, 401/200, dan tiket WebSocket sekali guna.

Setiap ujian dijalankan dengan TUAH_DATA_DIR sementara (lihat conftest.py), jadi
tiada token atau tiket sebenar disentuh.
"""
from __future__ import annotations

import json
import os

import pytest
from fastapi.testclient import TestClient

from backend import auth, config, store
from backend.main import app
from tests.conftest import TOKEN_UJIAN, kod_tutup_ws


# ------------------------------------------------------------ unit fungsi
def test_jana_token_panjang_dan_unik():
    a = auth.jana_token()
    b = auth.jana_token()
    assert len(a) >= auth.PANJANG_MIN_TOKEN
    assert a != b
    assert " " not in a and "\n" not in a


def test_sahkan_token_fail_closed():
    """Sahkan hanya token yang panjang DAN pelbagai DAN bercampur kelas."""
    kuat = auth.jana_token()
    assert auth.sahkan_token(kuat) == kuat
    assert auth.sahkan_token(f"  {kuat}  ") == kuat
    for lemah in ("", "   ", "pendek", "x" * (auth.PANJANG_MIN_TOKEN - 1), None):
        with pytest.raises(RuntimeError):
            auth.sahkan_token(lemah)


def test_sahkan_token_menolak_entropi_rendah():
    """Panjang sahaja bukan jaminan: token berulang dan kata biasa ditolak."""
    for lemah in (
        "a" * 40,                                  # aksara berulang
        "abababababababababababababababababababab",  # dua aksara berulang
        "kata-laluan-yang-sangat-biasa-untuk-semua",  # hanya huruf kecil + simbol
        "PASSWORDPASSWORDPASSWORDPASSWORD1234",    # dua kelas sahaja
    ):
        with pytest.raises(RuntimeError):
            auth.sahkan_token(lemah)


def test_sahkan_token_menerima_heksadesimal_panjang():
    """Keluaran `openssl rand -hex 32` hanya dua kelas tetapi masih kuat."""
    heks = "0123456789abcdef" * 4
    assert auth.sahkan_token(heks) == heks


def test_sama_pemalar_masa_dan_kosong():
    assert auth.sama(TOKEN_UJIAN, TOKEN_UJIAN) is True
    assert auth.sama(TOKEN_UJIAN[:-1] + "Z", TOKEN_UJIAN) is False
    assert auth.sama("", TOKEN_UJIAN) is False
    assert auth.sama(None, TOKEN_UJIAN) is False
    assert auth.sama(TOKEN_UJIAN, "") is False


def test_dari_header_bearer_sahaja():
    assert auth.dari_header(f"Bearer {TOKEN_UJIAN}") == TOKEN_UJIAN
    assert auth.dari_header(f"bearer   {TOKEN_UJIAN} ") == TOKEN_UJIAN
    assert auth.dari_header(f"Basic {TOKEN_UJIAN}") == ""
    assert auth.dari_header(TOKEN_UJIAN) == ""
    assert auth.dari_header(None) == ""
    assert auth.dari_header("") == ""


# ------------------------------------------------- sumber token & fail
def test_token_dari_persekitaran(monkeypatch):
    monkeypatch.setenv("TUAH_AUTH_TOKEN", TOKEN_UJIAN)
    auth.reset_untuk_ujian()
    assert auth.token_semasa() == TOKEN_UJIAN
    assert auth.sumber() == "persekitaran"


def test_token_dijana_dan_kekal_merentas_restart(monkeypatch, tmp_path):
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    auth.reset_untuk_ujian()

    dijana = auth.token_semasa()
    assert len(dijana) >= auth.PANJANG_MIN_TOKEN
    assert auth.sumber() == "dijana"
    fail = tmp_path / "sesi.token"
    assert fail.exists()
    assert fail.read_text(encoding="utf-8").strip() == dijana
    # icacls mesti berjaya dikunci (tiada amaran).
    assert auth.sumber_ralat_kunci() == ""

    # Simulasi restart: keadaan dalam-proses dikosongkan, fail kekal.
    auth.reset_untuk_ujian()
    semula = auth.token_semasa()
    assert semula == dijana
    assert auth.sumber() == "fail"

    auth.reset_untuk_ujian()
    monkeypatch.setattr(config, "DATA_DIR", config.DATA_DIR)


def test_token_lemah_persekitaran_menghentikan_pelayan(monkeypatch):
    monkeypatch.setenv("TUAH_AUTH_TOKEN", "pendek")
    auth.reset_untuk_ujian()
    with pytest.raises(RuntimeError):
        auth.token_semasa()


def test_fail_token_lemah_menghentikan_pelayan(monkeypatch, tmp_path):
    monkeypatch.delenv("TUAH_AUTH_TOKEN", raising=False)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    (tmp_path / "sesi.token").write_text("pendek\n", encoding="utf-8")
    auth.reset_untuk_ujian()
    with pytest.raises(RuntimeError):
        auth.token_semasa()


# ------------------------------------------------------- HTTP 401 / 200
def test_401_tanpa_token(klien_tanpa_token):
    r = klien_tanpa_token.get("/api/kesihatan")
    assert r.status_code == 401
    assert r.json()["jenis"] == "tiada_token"


def test_401_token_salah():
    store.reset_untuk_ujian()
    salah = "z" * len(TOKEN_UJIAN)
    with TestClient(app, headers={"Authorization": f"Bearer {salah}"}) as c:
        assert c.get("/api/kesihatan").status_code == 401


def test_200_dengan_token(klien):
    r = klien.get("/api/kesihatan")
    assert r.status_code == 200
    assert r.json()["status"] == "sihat"


def test_dokumen_selamat_dikecualikan(klien_tanpa_token):
    """Halaman Swagger UI mesti boleh dibuka tanpa token; ia tiada data aplikasi."""
    r = klien_tanpa_token.get("/api/dokumen")
    assert r.status_code == 200
    assert "swagger" in r.text.lower()


def test_respons_tidak_mengandungi_token(klien):
    for laluan in ("/api/kesihatan", "/api/identiti", "/api/tetapan"):
        assert TOKEN_UJIAN not in json.dumps(klien.get(laluan).json())


def test_lifespan_tidak_mencetak_token(monkeypatch, capsys):
    monkeypatch.delenv("TUAH_CETAK_TOKEN", raising=False)
    store.reset_untuk_ujian()
    with TestClient(app):
        pass
    tangkap = capsys.readouterr()
    assert TOKEN_UJIAN not in tangkap.out
    assert TOKEN_UJIAN not in tangkap.err


# -------------------------------------------------------- tiket WebSocket
def test_ws_tiket_perlu_token(klien_tanpa_token):
    assert klien_tanpa_token.get("/api/ws-tiket").status_code == 401


def test_ws_tiket_ttl_pendek(klien):
    data = klien.get("/api/ws-tiket").json()
    assert data["tiket"] and len(data["tiket"]) >= 16
    assert 0 < data["ttl"] <= auth.TTL_TIKET_MAKS


def test_ws_tanpa_tiket_ditolak(klien):
    assert kod_tutup_ws(klien, "/ws/keadaan") == 4401


def test_ws_token_jangka_panjang_dalam_url_ditolak(klien):
    """URL tidak boleh menjadi saluran token jangka panjang."""
    assert kod_tutup_ws(klien, f"/ws/keadaan?token={TOKEN_UJIAN}") == 4401


def test_ws_tiket_sah_diterima(klien):
    tiket = klien.get("/api/ws-tiket").json()["tiket"]
    with klien.websocket_connect(
        "/ws/keadaan", subprotocols=["tuah.v1", f"tuah.tiket.{tiket}"]
    ) as ws:
        mesej = ws.receive_json()
    assert mesej["jenis"] == "keadaan"
    assert mesej["keadaan"]


def test_ws_fallback_query_tiket_sah_diterima(klien):
    """Fallback ?tiket= kekal untuk curl/ujian, walaupun bukan jalur utama."""
    tiket = klien.get("/api/ws-tiket").json()["tiket"]
    with klien.websocket_connect(f"/ws/keadaan?tiket={tiket}") as ws:
        assert ws.receive_json()["jenis"] == "keadaan"


def test_ws_tiket_sekali_guna_ditolak_penggunaan_kedua(klien):
    tiket = klien.get("/api/ws-tiket").json()["tiket"]
    with klien.websocket_connect(f"/ws/keadaan?tiket={tiket}") as ws:
        assert ws.receive_json()["jenis"] == "keadaan"
    assert kod_tutup_ws(klien, f"/ws/keadaan?tiket={tiket}") == 4401


def test_ws_tiket_luput_ditolak(klien, monkeypatch):
    jam = {"t": 1000.0}
    monkeypatch.setattr(auth, "_sekarang", lambda: jam["t"])
    tiket = auth.cipta_tiket(ttl=10)["tiket"]
    jam["t"] += 11
    assert auth.guna_tiket(tiket) is False
    assert kod_tutup_ws(klien, f"/ws/keadaan?tiket={tiket}") == 4401


def test_tiket_tidak_boleh_ditebus_dua_kali_dalam_proses():
    tiket = auth.cipta_tiket(ttl=30)["tiket"]
    assert auth.guna_tiket(tiket) is True
    assert auth.guna_tiket(tiket) is False
