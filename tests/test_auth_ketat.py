"""Ujian ketat Fasa 3D-b — bukti sebenar untuk syarat audit JEBAT S1–S4.

Fokus fail ini ialah tingkah laku yang sebelum ini hanya diandaikan:

* (a) SETIAP laluan ``/api/*`` sebenar memulangkan 401 tanpa token (disenaraikan
  daripada ``app.routes``, bukan senarai manual yang boleh ketinggalan).
* (b) WebSocket menutup dengan kod 4401 yang betul, bukan sekadar melempar
  ``WebSocketDisconnect``.
* (c) Tiada ``CORSMiddleware`` dipasang apabila ``TUAH_CORS_ORIGINS`` kosong.
* (d) Tiket WS benar-benar sekali guna dan TTL-nya berkuat kuasa.
* (e) Tiket luput tidak diterima (HTTP/WS) dan TTL tidak boleh melebihi 60 saat.
* (f) ``/openapi.json`` dilindungi, ``/redoc`` dimatikan.
* (g) Pelancar LAN tidak mencetak token dan tidak mengikat 0.0.0.0.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from starlette.middleware.cors import CORSMiddleware

from backend import auth, config
from backend.main import TokenTengah, app
from tests.conftest import TOKEN_UJIAN, kod_tutup_ws

AKAR = Path(__file__).resolve().parent.parent

#: Nilai konkrit untuk parameter laluan ({pid}, {koleksi}, ...).
_NILAI_LALUAN = {"pid": "1", "koleksi": "quran", "kategori": "taubat", "entri": "1"}


def _laluan_api() -> list[tuple[str, str]]:
    """Senaraikan (kaedah, laluan konkrit) bagi SEMUA laluan /api sebenar."""
    senarai: list[tuple[str, str]] = []
    for laluan in app.routes:
        corak = getattr(laluan, "path", "")
        if not corak.startswith("/api") or corak in TokenTengah.LALUAN_AWAM:
            continue
        for kaedah in sorted(getattr(laluan, "methods", None) or ()):
            if kaedah in ("HEAD", "OPTIONS"):
                continue
            konkrit = re.sub(
                r"\{(\w+)\}", lambda m: _NILAI_LALUAN.get(m.group(1), "1"), corak
            )
            senarai.append((kaedah, konkrit))
    return senarai


LALUAN_API = _laluan_api()


# ------------------------------------------------------------------ (a) 401
def test_senarai_laluan_api_mencakupi_laluan_kritikal():
    """Pastikan penjanaan senarai tidak senyap-senyap kosong atau tertinggal."""
    assert len(LALUAN_API) >= 32
    pasangan = set(LALUAN_API)
    for dijangka in (
        ("GET", "/api/kesihatan"),
        ("GET", "/api/identiti"),
        ("GET", "/api/ws-tiket"),
        ("GET", "/api/audit"),
        ("POST", "/api/warkah"),
        ("POST", "/api/warkah/aliran"),
        ("POST", "/api/tindakan"),
        ("POST", "/api/perkenan/1/putus"),
        ("GET", "/api/ibadah/doa/entri/1"),
        ("GET", "/api/ibadah/waktu-solat/bulanan"),
    ):
        assert dijangka in pasangan, f"{dijangka} tidak diuji"


@pytest.mark.parametrize(
    "kaedah,laluan", LALUAN_API, ids=[f"{k} {l}" for k, l in LALUAN_API]
)
def test_setiap_laluan_api_401_tanpa_token(klien_tanpa_token, kaedah, laluan):
    respons = klien_tanpa_token.request(kaedah, laluan)
    assert respons.status_code == 401, (
        f"{kaedah} {laluan} memulangkan {respons.status_code}, bukan 401"
    )
    assert respons.json()["jenis"] == "tiada_token"
    assert respons.headers["www-authenticate"].startswith("Bearer")


@pytest.mark.parametrize(
    "laluan",
    [
        "/api/kesihatan",
        "/api/identiti",
        "/api/tetapan",
        "/api/ws-tiket",
        "/api/ibadah/lokasi",
    ],
)
def test_laluan_perwakilan_401_dengan_token_salah(laluan):
    from fastapi.testclient import TestClient

    salah = "z" * len(TOKEN_UJIAN)
    with TestClient(app, headers={"Authorization": f"Bearer {salah}"}) as c:
        assert c.get(laluan).status_code == 401


# ------------------------------------------------------- (b) kod tutup WS
def test_ws_tanpa_tiket_ditutup_dengan_kod_4401(klien):
    """Kod 4401 mesti sampai selepas accept(), bukan 403 handshake."""
    assert kod_tutup_ws(klien, "/ws/keadaan") == 4401


def test_ws_subprotokol_tanpa_tiket_ditutup_dengan_kod_4401(klien):
    assert kod_tutup_ws(klien, "/ws/keadaan", subprotokol=["tuah.v1"]) == 4401


def test_ws_tiket_hangus_ditutup_dengan_kod_4401(klien):
    tiket = klien.get("/api/ws-tiket").json()["tiket"]
    with klien.websocket_connect(
        "/ws/keadaan", subprotocols=["tuah.v1", f"tuah.tiket.{tiket}"]
    ) as ws:
        assert ws.receive_json()["jenis"] == "keadaan"
    assert kod_tutup_ws(
        klien, "/ws/keadaan", subprotokol=["tuah.v1", f"tuah.tiket.{tiket}"]
    ) == 4401


def test_ws_subprotokol_dipilih_semula(klien):
    """Pelayar menggagalkan sambungan jika pelayan tidak echo subprotokol."""
    tiket = klien.get("/api/ws-tiket").json()["tiket"]
    with klien.websocket_connect(
        "/ws/keadaan", subprotocols=["tuah.v1", f"tuah.tiket.{tiket}"]
    ) as ws:
        assert ws.accepted_subprotocol == "tuah.v1"
        assert ws.receive_json()["jenis"] == "keadaan"


def test_ws_tiket_palsu_melalui_subprotokol_ditutup_4401(klien):
    assert kod_tutup_ws(
        klien, "/ws/keadaan", subprotokol=["tuah.v1", "tuah.tiket.palsu"]
    ) == 4401


# ------------------------------------------------------------- (c) CORS
def test_cors_tidak_dipasang_apabila_asal_kosong():
    assert config.CORS_ORIGINS == []
    assert not any(m.cls is CORSMiddleware for m in app.user_middleware), (
        "CORSMiddleware sepatutnya tidak dipasang apabila CORS_ORIGINS kosong"
    )


def test_respons_200_tiada_header_cors(klien):
    r = klien.get("/api/kesihatan", headers={"Origin": "https://jahat.example"})
    assert r.status_code == 200
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_respons_401_tiada_header_cors(klien_tanpa_token):
    r = klien_tanpa_token.get("/api/kesihatan", headers={"Origin": "https://jahat.example"})
    assert r.status_code == 401
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


def test_preflight_origin_tidak_dibenarkan(klien_tanpa_token):
    r = klien_tanpa_token.options(
        "/api/kesihatan",
        headers={
            "Origin": "https://jahat.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in {k.lower() for k in r.headers}


# ------------------------------------------------ (d) sekali guna + TTL
def test_tiket_sekali_guna_pada_websocket_dan_tiada_token_dalam_respons(klien):
    data = klien.get("/api/ws-tiket").json()
    assert set(data) == {"tiket", "ttl"}
    assert 0 < data["ttl"] <= auth.TTL_TIKET_MAKS
    assert TOKEN_UJIAN not in json.dumps(data)
    assert TOKEN_UJIAN not in data["tiket"]

    with klien.websocket_connect(
        "/ws/keadaan", subprotocols=["tuah.v1", f"tuah.tiket.{data['tiket']}"]
    ) as ws:
        assert ws.receive_json()["jenis"] == "keadaan"
    assert kod_tutup_ws(
        klien, "/ws/keadaan", subprotokol=["tuah.v1", f"tuah.tiket.{data['tiket']}"]
    ) == 4401


def test_ttl_tiket_tidak_melebihi_60_saat(monkeypatch):
    monkeypatch.setenv("TUAH_TIKET_TTL", "9999")
    data = auth.cipta_tiket()
    assert data["ttl"] == auth.TTL_TIKET_MAKS
    assert data["ttl"] <= 60.0


def test_guna_tiket_menolak_selepas_ttl(monkeypatch):
    jam = {"t": 100.0}
    monkeypatch.setattr(auth, "_sekarang", lambda: jam["t"])
    tiket = auth.cipta_tiket(ttl=5)["tiket"]
    jam["t"] += 4.9
    assert auth.guna_tiket(tiket) is True
    assert auth.guna_tiket(tiket) is False

    tiket_luput = auth.cipta_tiket(ttl=5)["tiket"]
    jam["t"] += 5.1
    assert auth.guna_tiket(tiket_luput) is False


# ------------------------------------ (e) tiket luput tidak diterima WS
def test_tiket_luput_ditolak_oleh_websocket(klien, monkeypatch):
    jam = {"t": 500.0}
    monkeypatch.setattr(auth, "_sekarang", lambda: jam["t"])
    data = klien.get("/api/ws-tiket").json()
    jam["t"] += float(data["ttl"]) + 1.0
    assert kod_tutup_ws(
        klien, "/ws/keadaan", subprotokol=["tuah.v1", f"tuah.tiket.{data['tiket']}"]
    ) == 4401
    # Tiket luput mesti dibuang, bukan disimpan untuk cubaan berulang.
    assert auth.guna_tiket(data["tiket"]) is False


# ----------------------------------- (f) OpenAPI dilindungi, ReDoc mati
def test_openapi_json_401_tanpa_token(klien_tanpa_token):
    respons = klien_tanpa_token.get("/openapi.json")
    assert respons.status_code == 401
    assert respons.json()["jenis"] == "tiada_token"


def test_openapi_json_200_dengan_token(klien):
    respons = klien.get("/openapi.json")
    assert respons.status_code == 200
    skema = respons.json()
    assert "/api/kesihatan" in skema["paths"]
    assert "/api/ws-tiket" in skema["paths"]


def test_redoc_dimatikan(klien_tanpa_token):
    assert all(getattr(r, "path", "") != "/redoc" for r in app.routes)
    respons = klien_tanpa_token.get("/redoc")
    assert "redoc" not in respons.text.lower()


def test_dokumen_masih_cangkerang_awam_tanpa_skema(klien_tanpa_token):
    respons = klien_tanpa_token.get("/api/dokumen")
    assert respons.status_code == 200
    assert "swagger" in respons.text.lower()
    # Skema tidak boleh disuntik tanpa token; halaman hanya cangkerang.
    assert "/api/kesihatan" not in respons.text


# ------------------------------- (g) pelancar LAN & CLI token (statik)
def test_pelancar_lan_tidak_mencetak_token_atau_mengikat_semua_antara_muka():
    teks = (AKAR / "start_tuah_lan.bat").read_text(encoding="utf-8", errors="replace")
    assert "echo   Token:" not in teks
    assert "%TOKEN%" not in teks
    assert "#token=" not in teks
    # Sebarang sebutan 0.0.0.0 yang tinggal hanya dibenarkan dalam mesej echo
    # amaran, bukan dalam baris arahan uvicorn.
    for baris in teks.splitlines():
        if "--host 0.0.0.0" in baris:
            assert baris.strip().lower().startswith("echo"), (
                f"arahan sebenar mengikat 0.0.0.0: {baris}"
            )
    assert "tailscale ip -4" in teks
    assert "--host %HOST%" in teks
    assert "--host 127.0.0.1" not in teks  # host mesti melalui %HOST%, bukan hardcode
    assert "backend.auth --tunjuk" in teks
    assert "127.0.0.1" in teks  # fallback tanpa Tailscale


def test_cli_semak_tidak_mencetak_token(capsys, monkeypatch):
    monkeypatch.setenv("TUAH_AUTH_TOKEN", TOKEN_UJIAN)
    auth.reset_untuk_ujian()
    assert auth._cli(["--semak"]) == 0
    keluaran = capsys.readouterr()
    assert TOKEN_UJIAN not in keluaran.out
    assert TOKEN_UJIAN not in keluaran.err
    assert "Token sah" in keluaran.out


def test_cli_tunjuk_mencetak_token_hanya_apabila_diminta(capsys, monkeypatch):
    monkeypatch.setenv("TUAH_AUTH_TOKEN", TOKEN_UJIAN)
    auth.reset_untuk_ujian()
    assert auth._cli(["--tunjuk"]) == 0
    assert capsys.readouterr().out.strip() == TOKEN_UJIAN
