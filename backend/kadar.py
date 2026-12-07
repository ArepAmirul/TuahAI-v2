"""Had kadar dalam-proses — baldi token per kunci (IP, pengguna, laluan).

Satu implementasi untuk seluruh aplikasi supaya auth, Warkah dan penyedia luar
berkongsi kelakuan yang sama. Keadaan disimpan dalam memori proses: TUAH
berjalan sebagai satu proses (uvicorn satu pekerja), jadi ini mencukupi dan
tidak menambah kebergantungan (Redis/Memcached) untuk pemasangan peribadi.

Had ini **bukan** pengganti auth. Ia mengurangkan:
  * tekaan token tanpa had (auth),
  * bil model tanpa siling apabila token bocor (Warkah),
  * pukulan berulang ke penyedia luar yang mempunyai had sendiri.

Kelas ini bukan async: pemanggilnya (middleware, laluan) hanya perlu bool.
Operasi di bawah kunci singkat dan tidak menyentuh I/O.
"""
from __future__ import annotations

import threading
import time

#: Buang kunci yang tidak aktif selepas ini apabila jadual membesar.
_IDLE_SAAT = 600.0

#: Saiz maksimum jadual kunci sebelum pembersihan dijalankan.
_HAD_KUNCI = 1024


class Baldi:
    """Baldi token: ``kapasiti`` permintaan serta-merta, diisi semula mengikut masa."""

    def __init__(self, kapasiti: float, isi_semula_saat: float) -> None:
        if kapasiti <= 0:
            raise ValueError("kapasiti mesti > 0")
        if isi_semula_saat < 0:
            raise ValueError("isi_semula_saat tidak boleh negatif")
        self.kapasiti = float(kapasiti)
        self.isi_semula = float(isi_semula_saat)
        self._tinggal: dict[str, tuple[float, float]] = {}
        self._kunci = threading.Lock()

    # ------------------------------------------------------------------ baca
    def ambil(self, kunci: str = "") -> bool:
        """Cuba ambil satu token untuk ``kunci``. False = had dicapai."""
        kunci = str(kunci or "")
        with self._kunci:
            kini = time.monotonic()
            token, kali = self._tinggal.get(kunci, (self.kapasiti, kini))
            token = min(self.kapasiti, token + (kini - kali) * self.isi_semula)
            if len(self._tinggal) > _HAD_KUNCI:
                self._bersih(kini)
            if token < 1:
                self._tinggal[kunci] = (token, kini)
                return False
            self._tinggal[kunci] = (token - 1, kini)
            return True

    def baki(self, kunci: str = "") -> float:
        """Baki token untuk ``kunci`` (untuk ujian dan diagnostik)."""
        with self._kunci:
            token, kali = self._tinggal.get(kunci, (self.kapasiti, time.monotonic()))
            return min(self.kapasiti, token + (time.monotonic() - kali) * self.isi_semula)

    def reset(self) -> None:
        """Kosongkan semua kunci (ujian dan perubahan konfigurasi)."""
        with self._kunci:
            self._tinggal.clear()

    # -------------------------------------------------------------- dalaman
    def _bersih(self, kini: float) -> None:
        mati = [k for k, (_, kali) in self._tinggal.items() if kini - kali > _IDLE_SAAT]
        for k in mati:
            self._tinggal.pop(k, None)
        # Masih terlalu besar: buang yang paling lama tidak aktif.
        if len(self._tinggal) > _HAD_KUNCI:
            for k, _ in sorted(self._tinggal.items(), key=lambda i: i[1][1])[: len(self._tinggal) - _HAD_KUNCI]:
                self._tinggal.pop(k, None)


#: Had kegagalan auth per alamat: 10 cubaan seminit, kemudian 429.
AUTH_GAGAL = Baldi(kapasiti=10, isi_semula_saat=10 / 60)

#: Had panggilan Warkah per alamat: 12 seminit (kos model).
WARKAH = Baldi(kapasiti=12, isi_semula_saat=12 / 60)

#: Semua baldi didaftarkan supaya satu panggilan boleh reset kesemuanya (ujian).
SEMUA: tuple[Baldi, ...] = (AUTH_GAGAL, WARKAH)


def reset_semua() -> None:
    for baldi in SEMUA:
        baldi.reset()
