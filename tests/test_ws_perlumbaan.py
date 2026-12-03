"""Ujian perlumbaan tiket WebSocket — sambungan serentak (syarat S4 + B2).

Dua belas sambungan serentak pada pelayan uvicorn sebenar membuktikan bahawa
penebusan tiket adalah atomik: tiket yang sama hanya membenarkan SATU
sambungan, manakala lapan tiket berbeza semuanya diterima. Ujian thread
berasingan pula menguji kunci ``threading.Lock`` dalam ``auth.guna_tiket``
tanpa bergantung pada penjadual event loop.

B2 (audit JEBAT): ujian ``ThreadPoolExecutor`` lama tidak mengesan pembuangan
``with _kunci`` kerana keratan kritikalnya terlalu pendek untuk GIL. Ujian di
sini memperlahankan ``hmac.compare_digest`` untuk membuka tetingkap perlumbaan
yang boleh diperhatikan, dan menyertakan kawalan mutasi: dengan kunci no-op,
DUA thread menang — jadi mutasi yang membuang kunci pasti menggagalkan ujian.
"""
from __future__ import annotations

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
import websockets
from websockets.exceptions import ConnectionClosed

from backend import auth

BILANGAN = 8
LENGAH_LUMBA = 0.25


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


# ------------------------------------------------------------------- B2
@pytest.fixture
def compare_perlahan(monkeypatch):
    """Perlahankan ``hmac.compare_digest`` supaya tetingkap perlumbaan nampak.

    Tanpa ini, keratan kritikal dalam ``guna_tiket`` tamat dalam beberapa
    mikrosaat dan GIL menyembunyikan perlumbaan walaupun kunci dibuang.
    """
    asli = auth.hmac.compare_digest

    def perlahan(a, b):
        time.sleep(LENGAH_LUMBA)
        return asli(a, b)

    monkeypatch.setattr(auth.hmac, "compare_digest", perlahan)
    return perlahan


def _dua_thread_berehat_satu_tiket(tiket: str) -> list[bool]:
    """Dua thread mula serentak (barrier) dan berebut SATU tiket."""
    mula = threading.Barrier(2)

    def calon() -> bool:
        mula.wait(timeout=15)
        return auth.guna_tiket(tiket)

    with ThreadPoolExecutor(max_workers=2) as kolam:
        return list(kolam.map(lambda _: calon(), range(2)))


def test_kunci_guna_tiket_berkesan_bila_compare_diperlahankan(compare_perlahan):
    """B2: hanya SATU thread boleh menang walaupun tetingkap dibuka luas.

    Mutasi: buang ``with _kunci`` dalam ``guna_tiket`` -> dua thread membaca
    snapshot yang sama dan kedua-duanya menang -> ujian ini GAGAL.
    """
    tiket = auth.cipta_tiket()["tiket"]
    hasil = _dua_thread_berehat_satu_tiket(tiket)
    assert sum(hasil) == 1, f"kunci tidak berkesan — {hasil.count(True)} pemenang: {hasil}"


def test_kawalan_mutasi_kunci_noop_menghasilkan_dua_pemenang(compare_perlahan, monkeypatch):
    """Kawalan mutasi: dengan kunci no-op, DUA thread menang.

    Ujian ini membuktikan bahawa ujian di atas benar-benar bergantung pada
    ``with _kunci``: apabila kunci dibuang, corak inilah yang berlaku (dua
    penebusan untuk satu tiket), jadi ujian berkenaan pasti gagal.
    """
    class KunciNoOp:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    tiket = auth.cipta_tiket()["tiket"]
    monkeypatch.setattr(auth, "_kunci", KunciNoOp())
    hasil = _dua_thread_berehat_satu_tiket(tiket)
    assert sum(hasil) == 2, (
        "kawalan mutasi gagal — kunci no-op sepatutnya membenarkan dua pemenang "
        f"(bukti ujian di atas menguji kunci), dapat: {hasil}"
    )
