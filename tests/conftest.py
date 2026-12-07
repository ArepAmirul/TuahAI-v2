"""Persediaan ujian: pangkalan data berasingan supaya data sebenar tidak tersentuh.

Token sambungan disuntik di sini — ujian sedia ada tidak perlu diubah. Setiap
permintaan melalui ``klien`` membawa ``Authorization: Bearer <token ujian>``
seperti klien sebenar. Ujian yang menguji penolakan 401 mencipta ``TestClient``
tanpa header secara eksplisit.
"""
from __future__ import annotations

import logging
import os
import sys
import tempfile
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

_tmp = Path(tempfile.mkdtemp(prefix="tuah-ujian-"))
os.environ["TUAH_DATA_DIR"] = str(_tmp)
os.environ["TUAH_DB"] = str(_tmp / "ujian.db")
os.environ.pop("TUAH_LLM_API_KEY", None)
os.environ.pop("DEEPSEEK_API_KEY", None)

#: Token ujian yang sah (>= 32 aksara, bercampur). Bukan rahsia: hanya dalam proses ujian.
TOKEN_UJIAN = "token-ujian-tuah-0123456789-abcdef"
os.environ["TUAH_AUTH_TOKEN"] = TOKEN_UJIAN
os.environ.pop("TUAH_CETAK_TOKEN", None)
# Ujian mesti deterministik: CORS kosong bermaksud tiada CORSMiddleware dipasang.
os.environ["TUAH_CORS_ORIGINS"] = ""
# Ujian mesti deterministik dan TIDAK bergantung pada .env Tuan: gerbang token
# HIDUP secara lalai. Tanpa baris ini, TUAH_AUTH=mati dalam .env akan bocor ke
# seluruh suite (config._muat_env membaca .env semasa import) dan berpuluh ujian
# 401/4401 akan gagal. Ujian mod demo menetapkan TUAH_AUTH=mati sendiri.
os.environ["TUAH_AUTH"] = "hidup"

# GERAK diuji tanpa .env sebenar: token n8n palsu membolehkan laluan webhook
# diuji dengan urlopen tiruan. Ujian "belum dikonfigurasi" memadamnya sendiri.
os.environ.setdefault("TUAH_N8N_TOKEN", "token-n8n-ujian")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from backend import auth, kadar, store
from backend.main import app


@pytest.fixture(autouse=True)
def _tiada_kunci_lalai(monkeypatch):
    """Ujian tidak boleh menyentuh penyedia sebenar secara tidak sengaja."""
    monkeypatch.setenv("TUAH_LLM_API_KEY", "")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("TUAH_CETAK_TOKEN", raising=False)
    # Tiket WS dan token cache tidak boleh bocor antara ujian.
    auth.reset_untuk_ujian()


@pytest.fixture(autouse=True)
def _reset_had_kadar():
    """Baldi had kadar ialah keadaan global; setiap ujian mesti bermula kosong.

    Tanpa ini, ujian yang menghantar banyak 401 (contoh: semakan setiap laluan)
    akan melepasi had dan menerima 429 pada ujian seterusnya.
    """
    kadar.reset_semua()
    yield
    kadar.reset_semua()


@pytest.fixture()
def klien():
    store.reset_untuk_ujian()
    with TestClient(app, headers={"Authorization": f"Bearer {TOKEN_UJIAN}"}) as c:
        yield c


@pytest.fixture()
def klien_tanpa_token():
    store.reset_untuk_ujian()
    with TestClient(app) as c:
        yield c


# ------------------------------------------------------- bantuan WebSocket
def kod_tutup_ws(klien, alamat: str, subprotokol: list[str] | None = None) -> int:
    """Buka WS melalui TestClient, tunggu penutupan pelayan, pulangkan kod tutup.

    Menggunakan ``receive_json`` (bukan hanya ``pytest.raises`` di sekeliling
    ``websocket_connect``) supaya kod tutup yang diuji ialah kod yang BENAR-BENAR
    dihantar pelayan selepas ``accept()``. Ujian peringkat wayar dalam
    ``tests/test_ws_wayar.py`` ialah bukti utama; helper ini untuk TestClient.
    """
    with klien.websocket_connect(alamat, subprotocols=subprotokol) as ws:
        try:
            ws.receive_json()
        except WebSocketDisconnect as exc:
            return exc.code
    raise AssertionError("pelayan tidak menutup sambungan dalam ujian")


class _RekodLog(logging.Handler):
    """Penangkap baris log uvicorn (akses + ralat) untuk ujian peringkat wayar."""

    def __init__(self) -> None:
        super().__init__()
        self.baris: list[str] = []

    def emit(self, rekod: logging.LogRecord) -> None:
        self.baris.append(f"{rekod.name}|{rekod.levelname}|{rekod.getMessage()}")

    def kosongkan(self) -> None:
        self.baris.clear()

    def teks(self) -> str:
        return "\n".join(self.baris)


@pytest.fixture(scope="session")
def pelayan_hidup():
    """Uvicorn sebenar pada port sementara, dengan penangkap log.

    TestClient tidak dapat membezakan ``close(4401)`` SEBELUM ``accept()``
    (ditukar uvicorn kepada HTTP 403, pelayar nampak 1006) daripada
    ``close(4401)`` SELEPAS ``accept()``. Fixture ini memberi ujian akses
    kepada kod tutup sebenar di wayar dan kepada log yang ditulis uvicorn.
    """
    import threading
    import time

    import uvicorn

    rekod = _RekodLog()
    loggers = [logging.getLogger("uvicorn.access"), logging.getLogger("uvicorn.error")]
    for logger in loggers:
        logger.addHandler(rekod)
        logger.setLevel(logging.INFO)

    konfig = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=0,
        log_level="info",
        log_config=None,
        access_log=True,
        lifespan="on",
    )
    pelayan = uvicorn.Server(konfig)
    benang = threading.Thread(target=pelayan.run, daemon=True, name="uvicorn-ujian")
    benang.start()
    had = time.time() + 20
    while not pelayan.started and time.time() < had:
        time.sleep(0.02)
    if not pelayan.started:
        pytest.fail("pelayan ujian (uvicorn) gagal bermula dalam 20 saat")
    port = pelayan.servers[0].sockets[0].getsockname()[1]
    try:
        yield {
            "uri": f"ws://127.0.0.1:{port}/ws/keadaan",
            "log": rekod,
            "port": port,
        }
    finally:
        pelayan.should_exit = True
        benang.join(timeout=15)
        for logger in loggers:
            logger.removeHandler(rekod)
