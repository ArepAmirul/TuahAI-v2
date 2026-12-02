"""Ujian peringkat wayar — uvicorn sebenar + klien ``websockets`` sebenar.

TestClient tidak dapat membezakan ``close(4401)`` SEBELUM ``accept()``
(ditukar uvicorn menjadi penolakan handshake HTTP 403; pelayar nampak 1006)
daripada ``close(4401)`` SELEPAS ``accept()`` (4401 sebenar sampai ke klien).
Ujian di sini menyambung melalui TCP/WebSocket, jadi ia menguji kod tutup dan
log yang BENAR-BENAR dihasilkan pelayan (syarat S1 & S2 audit JEBAT a326792).
"""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import websockets
from websockets import exceptions as ralat_ws
from websockets.exceptions import ConnectionClosed

from backend import auth

AKAR = Path(__file__).resolve().parent.parent


def _jalankan(coro, had: float = 30.0):
    """Jalankan coroutine dengan had masa (pytest tidak perlu pytest-asyncio)."""
    return asyncio.run(asyncio.wait_for(coro, timeout=had))


def _kod_tutup_exc(exc: ConnectionClosed) -> int:
    """Kod tutup daripada bingkai yang diterima (API websockets >= 13)."""
    bingkai = exc.rcvd or exc.sent
    return bingkai.code if bingkai is not None else 1006


async def _kod_tutup(uri: str, subprotokol=None, laluan: str = ""):
    """Sambung, tunggu pelayan menutup, pulangkan kod tutup yang diterima."""
    try:
        async with websockets.connect(
            uri + laluan, subprotocols=subprotokol, open_timeout=10
        ) as ws:
            await asyncio.wait_for(ws.recv(), 5)
    except ConnectionClosed as exc:
        return _kod_tutup_exc(exc)
    return None


async def _terima(uri: str, subprotokol=None, laluan: str = ""):
    """Sambung dan pulangkan (subprotokol dipilih, mesej pertama)."""
    async with websockets.connect(
        uri + laluan, subprotocols=subprotokol, open_timeout=10
    ) as ws:
        mesej = await asyncio.wait_for(ws.recv(), 5)
        return ws.subprotocol, mesej


# ------------------------------------------------------------------ S1: 4401
def test_ws_tanpa_tiket_ditutup_4401_di_wayar(pelayan_hidup):
    assert _jalankan(_kod_tutup(pelayan_hidup["uri"])) == 4401


def test_ws_subprotokol_tanpa_tiket_ditutup_4401_di_wayar(pelayan_hidup):
    assert _jalankan(_kod_tutup(pelayan_hidup["uri"], ["tuah.v1"])) == 4401


def test_ws_tiket_palsu_ditutup_4401_di_wayar(pelayan_hidup):
    assert _jalankan(
        _kod_tutup(pelayan_hidup["uri"], ["tuah.v1", "tuah.tiket.palsu"])
    ) == 4401


def test_ws_penolakan_bukan_403_handshake(pelayan_hidup):
    """Bukti langsung S1: penolakan berlaku SELEPAS accept().

    Jika kod kembali kepada ``close(4401)`` sebelum ``accept()``, klien
    menerima ``InvalidStatus`` (HTTP 403) dan ujian ini gagal.
    """

    async def cuba():
        try:
            async with websockets.connect(pelayan_hidup["uri"], open_timeout=10) as ws:
                await asyncio.wait_for(ws.recv(), 5)
                return "diterima"
        except ralat_ws.InvalidStatus as exc:
            return f"HTTP {exc.response.status_code}"
        except ConnectionClosed as exc:
            return _kod_tutup_exc(exc)

    assert _jalankan(cuba()) == 4401


# -------------------------------------------------------------- laluan sah
def test_ws_tiket_sah_diterima_dan_subprotokol_dipilih(pelayan_hidup):
    tiket = auth.cipta_tiket()["tiket"]
    protokol, mesej = _jalankan(
        _terima(pelayan_hidup["uri"], ["tuah.v1", f"tuah.tiket.{tiket}"])
    )
    assert protokol == "tuah.v1", "pelayan mesti echo subprotokol yang ditawarkan"
    assert '"jenis": "keadaan"' in mesej


def test_ws_fallback_query_masih_berfungsi(pelayan_hidup):
    """Fallback ``?tiket=`` kekal untuk curl/ujian."""
    tiket = auth.cipta_tiket()["tiket"]
    protokol, mesej = _jalankan(_terima(pelayan_hidup["uri"], None, "?tiket=" + tiket))
    assert protokol is None
    assert '"jenis": "keadaan"' in mesej


# ------------------------------------------------------- S2: tiket vs log
def test_tiket_subprotokol_tidak_muncul_dalam_log(pelayan_hidup):
    log = pelayan_hidup["log"]
    tiket = auth.cipta_tiket()["tiket"]
    log.kosongkan()
    _jalankan(_terima(pelayan_hidup["uri"], ["tuah.v1", f"tuah.tiket.{tiket}"]))
    time.sleep(0.2)
    teks = log.teks()
    assert "WebSocket" in teks, "kawalan: baris log WS sepatutnya ditangkap"
    assert tiket not in teks, "tiket subprotokol tidak boleh muncul dalam log"
    assert "tuah.tiket." not in teks, "header subprotokol tidak sepatutnya dilog"


def test_fallback_query_disunting_dalam_log(pelayan_hidup):
    """Fallback ?tiket= tidak lagi bocor nilai tiket ke log."""
    log = pelayan_hidup["log"]
    tiket = auth.cipta_tiket()["tiket"]
    log.kosongkan()
    _jalankan(_terima(pelayan_hidup["uri"], None, "?tiket=" + tiket))
    time.sleep(0.2)
    teks = log.teks()
    assert "WebSocket" in teks
    assert tiket not in teks, f"tiket bocor ke log:\n{teks}"
    assert "<disunting>" in teks


# ------------------------------------------------- ujian statik pelancar/UI
def test_app_js_tidak_meletakkan_tiket_dalam_url():
    teks = (AKAR / "frontend" / "js" / "app.js").read_text(encoding="utf-8")
    assert "tuah.tiket." in teks
    assert "?tiket=" not in teks
    assert "new WebSocket(alamat, protokol)" in teks


def test_arahan_mula_disyorkan_menggunakan_no_access_log():
    for nama in ("start_tuah_lan.bat", "start_tuah.bat", "README.md"):
        teks = (AKAR / nama).read_text(encoding="utf-8", errors="replace")
        assert "--no-access-log" in teks, f"{nama} tiada --no-access-log"


def test_dokumen_menerangkan_had_log_tiket():
    teks = (AKAR / "docs" / "limitations.md").read_text(encoding="utf-8")
    assert "Sec-WebSocket-Protocol" in teks
    assert "--no-access-log" in teks
    assert "tuah.tiket." in teks
