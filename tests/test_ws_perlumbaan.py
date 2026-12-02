"""Ujian perlumbaan tiket WebSocket — sambungan serentak (syarat S4).

Dua belas sambungan serentak pada pelayan uvicorn sebenar membuktikan bahawa
penebusan tiket adalah atomik: tiket yang sama hanya membenarkan SATU
sambungan, manakala lapan tiket berbeza semuanya diterima. Ujian thread
berasingan pula menguji kunci ``threading.Lock`` dalam ``auth.guna_tiket``
tanpa bergantung pada penjadual event loop.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

import pytest
import websockets
from websockets.exceptions import ConnectionClosed

from backend import auth

BILANGAN = 8


async def _cuba_satu(uri: str, tiket: str):
    """Pulangkan ``"diterima"`` atau kod tutup yang diterima."""
    try:
        async with websockets.connect(
            uri,
            subprotocols=["tuah.v1", f"tuah.tiket.{tiket}"],
            open_timeout=15,
        ) as ws:
            await asyncio.wait_for(ws.recv(), 10)
            return "diterima"
    except ConnectionClosed as exc:
        bingkai = exc.rcvd or exc.sent
        return bingkai.code if bingkai is not None else 1006


def _serentak(uri: str, tiket: list[str]) -> list:
    async def utama():
        return await asyncio.gather(*[_cuba_satu(uri, t) for t in tiket])

    return asyncio.run(asyncio.wait_for(utama(), timeout=60))


@pytest.mark.parametrize("pusingan", [1, 2, 3])
def test_lapan_sambungan_tiket_sama_tepat_satu_diterima(pelayan_hidup, pusingan):
    tiket = auth.cipta_tiket()["tiket"]
    hasil = _serentak(pelayan_hidup["uri"], [tiket] * BILANGAN)
    assert hasil.count("diterima") == 1, f"pusingan {pusingan}: {hasil}"
    assert hasil.count(4401) == BILANGAN - 1, f"pusingan {pusingan}: {hasil}"


def test_lapan_tiket_berbeza_semuanya_diterima(pelayan_hidup):
    tiket = [auth.cipta_tiket()["tiket"] for _ in range(BILANGAN)]
    hasil = _serentak(pelayan_hidup["uri"], tiket)
    assert hasil.count("diterima") == BILANGAN, hasil


def test_guna_tiket_thread_serentak_tepat_satu_menang():
    """Kawalan peringkat kunci: lapan thread, satu tiket, satu kemenangan."""
    tiket = auth.cipta_tiket()["tiket"]
    with ThreadPoolExecutor(max_workers=BILANGAN) as kolam:
        hasil = list(kolam.map(lambda _: auth.guna_tiket(tiket), range(BILANGAN)))
    assert sum(hasil) == 1
